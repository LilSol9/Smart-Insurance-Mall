"""Celery 任务定义：入库、死信记录、定时扫描、补偿回收。

worker 使用 prefork 进程池；每个任务用 `asyncio.run` 跑一个独立事件循环，
任务结束后释放 asyncpg 连接池（连接绑定在已关闭的事件循环上不能跨任务复用）。
MinerU / LLM.invoke / Milvus 都是同步阻塞调用，在 prefork 子进程里直接执行正合适。
"""

import asyncio
from typing import Any, Coroutine

from celery.signals import worker_ready

from app.core.logging import get_logger
from app.worker.celery_app import (
    TASK_DEAD_LETTER,
    TASK_INGEST_JOB,
    TASK_RECONCILE,
    TASK_SCAN,
    celery_app,
)

logger = get_logger(__name__)


def _run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    """在独立事件循环中执行协程，并在退出前释放数据库连接池。"""

    async def _wrapper() -> Any:
        try:
            return await coro
        finally:
            from app.infra.database import engine

            await engine.dispose()

    return asyncio.run(_wrapper())


@celery_app.task(
    bind=True,
    name=TASK_INGEST_JOB,
    acks_late=True,
    reject_on_worker_lost=True,
)
def ingest_job_task(self, job_id: int) -> str:
    """消费一条知识库入库任务（消息体只带 job_id，状态以 PG 为准）。"""
    from app.modules.kb.runner import process_ingest_job

    try:
        outcome = _run_async(process_ingest_job(job_id))
    except Exception as exc:  # noqa: BLE001 - 兜底：DB 不可用等极端情况，消息被 ack，由 reconcile 超时重投
        logger.error(
            "知识库入库任务出现未处理异常",
            job_id=job_id,
            error=f"{type(exc).__name__}: {exc}",
        )
        return "error"
    logger.info("知识库入库任务处理结束", job_id=job_id, outcome=outcome)
    return outcome


@celery_app.task(name=TASK_DEAD_LETTER, acks_late=True)
def dead_letter_task(job_id: int, error: str | None = None) -> str:
    """死信队列 kb.ingest.dead 的消费者：记录 dead_lettered_at 并告警。"""
    from app.modules.kb.sync import mark_dead_letter

    try:
        _run_async(mark_dead_letter(job_id, error))
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "记录死信任务失败",
            job_id=job_id,
            error=f"{type(exc).__name__}: {exc}",
        )
    logger.error("知识库入库任务进入死信队列", job_id=job_id, error=error)
    return "recorded"


@celery_app.task(name=TASK_SCAN)
def scan_kb_task() -> dict[str, int]:
    """beat 定时轮询：扫描条款 PDF hash / products.clause_name 变化并入队。"""
    from app.modules.kb.sync import scan_and_enqueue

    outcome = _run_async(scan_and_enqueue(trigger_type="poll"))
    summary = {
        "created": outcome.created,
        "existing": outcome.existing,
        "skipped": outcome.skipped,
        "baselined": outcome.baselined,
        "dispatch_failed": outcome.dispatch_failed,
    }
    logger.info("知识库定时轮询完成", **summary)
    return summary


@celery_app.task(name=TASK_RECONCILE)
def reconcile_kb_task() -> dict[str, int]:
    """beat 定时补偿：补投丢失的 pending 任务 + 回收超时的 running 任务。"""
    from app.modules.kb.sync import reconcile_jobs

    outcome = _run_async(reconcile_jobs())
    logger.info("知识库任务补偿检查完成", **outcome)
    return outcome


@worker_ready.connect
def _reconcile_on_worker_ready(sender=None, **kwargs) -> None:
    """worker 启动时触发一次补偿检查，重新投递 pending 但没有消息的任务。"""
    try:
        from app.modules.kb.queue import dispatch_reconcile

        if dispatch_reconcile():
            logger.info("worker 启动：已投递一次知识库任务补偿检查")
    except Exception as exc:  # noqa: BLE001
        logger.warning("worker 启动补偿检查投递失败", error=str(exc))
