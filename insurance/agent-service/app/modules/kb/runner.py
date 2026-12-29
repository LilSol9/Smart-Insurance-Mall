"""入库任务执行器（在 Celery worker 的 prefork 子进程里运行）。

一次任务的完整流程：
1. 原子认领：UPDATE ... WHERE status='pending'，置为 running 并 attempt+1（重复消息直接跳过）
2. 执行 ingest：MinerU 解析 → LLM 规整 → 切块 → 新版本子块写 Milvus、父块写 PG
3. 原子切换：同一事务里更新 kb_documents.active_version 并把任务置为 success
4. 清理旧版本：删除 PG 旧版本父块 + Milvus 旧版本子块（失败不影响已生效的新版本）
5. 失败处理：未超上限则回 pending 并按指数退避延迟重投；超上限则标记 failed 并投递死信队列
"""

import asyncio

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.kb.models import KbIngestJob
from app.modules.kb.queue import dispatch_dead_letter, enqueue_ingest_job
from app.modules.kb.repository import KbDocumentRepository, KbIngestJobRepository
from app.modules.kb.sync import kb_source_path, kb_source_relpath, sha256_file
from app.modules.product.models import Product
from app.rag.pipeline import RAGPipeline
from app.rag.store import create_vector_store

logger = get_logger(__name__)


async def process_ingest_job(job_id: int) -> str:
    """处理一条入库任务，返回结果标记：success / retry / failed / skipped。"""
    # 1. 原子认领（幂等：同一条消息重复投递时只有第一个消费者能认领成功）
    async with AsyncSessionFactory() as session:
        async with session.begin():
            job = await KbIngestJobRepository(session).claim(job_id)

    if job is None:
        logger.info("知识库任务已被认领或已结束，跳过重复消息", job_id=job_id)
        return "skipped"

    if job.attempt > job.max_attempts:
        await _finalize_failure(
            job,
            f"重试次数已用尽（attempt={job.attempt}, max_attempts={job.max_attempts}）",
        )
        return "failed"

    logger.info(
        "开始执行知识库入库任务",
        job_id=job.id,
        product_id=job.product_id,
        target_version=job.target_version,
        attempt=job.attempt,
        max_attempts=job.max_attempts,
    )

    try:
        await _execute_ingest(job)
    except Exception as exc:  # noqa: BLE001 - 任何失败都要落状态并决定重试/死信
        error = f"{type(exc).__name__}: {exc}"[:2000]
        logger.error(
            "知识库入库任务执行失败",
            job_id=job.id,
            product_id=job.product_id,
            attempt=job.attempt,
            error=error,
        )
        if job.attempt < job.max_attempts:
            await _finalize_retry(job, error)
            return "retry"
        await _finalize_failure(job, error)
        return "failed"

    logger.info(
        "知识库入库任务完成，新版本已生效",
        job_id=job.id,
        product_id=job.product_id,
        kb_version=job.target_version,
    )
    return "success"


async def _execute_ingest(job: KbIngestJob) -> None:
    # 1. 读取产品与当前源文件（以执行时刻的文件为准）
    async with AsyncSessionFactory() as session:
        product = await session.get(Product, job.product_id)
    if product is None:
        raise ValueError(f"保险产品不存在: {job.product_id}")
    if product.status != "active":
        raise ValueError(f"保险产品已下架: {job.product_id}")

    path = kb_source_path(product.clause_name)
    if not path.is_file():
        raise FileNotFoundError(f"条款源文件不存在: {path}")
    content_hash = await asyncio.to_thread(sha256_file, path)
    source_path = kb_source_relpath(product.clause_name)

    async def report_stage(stage: str) -> None:
        async with AsyncSessionFactory() as session:
            async with session.begin():
                await KbIngestJobRepository(session).update_stage(job.id, stage)

    # 2. 构建新版本知识块：旧 active 版本保持不变，检索不中断
    vector_store = create_vector_store()
    pipeline = RAGPipeline(vector_store)
    try:
        parent_count, child_count = await pipeline.ingest(
            product,
            job.target_version,
            on_stage=report_stage,
        )

        # 3. 原子切换：同一事务里切换 kb_documents.active_version + 任务置为 success
        await report_stage("activating")
        async with AsyncSessionFactory() as session:
            async with session.begin():
                await KbDocumentRepository(session).activate(
                    product_id=product.id,
                    kb_version=job.target_version,
                    content_hash=content_hash,
                    clause_name=product.clause_name,
                    source_path=source_path,
                    parent_chunk_count=parent_count,
                )
                await KbIngestJobRepository(session).mark_success(
                    job.id,
                    content_hash=content_hash,
                    clause_name=product.clause_name,
                )

        logger.info(
            "知识库新版本已切换为 active",
            job_id=job.id,
            product_id=product.id,
            kb_version=job.target_version,
            parent_chunks=parent_count,
            child_chunks=child_count,
        )

        # 4. 清理旧版本；失败只告警，新建版本已经生效且检索带 kb_version 过滤，
        #    残留的旧版本会在下次成功切换时顺带清理
        await report_stage("cleaning")
        try:
            await pipeline.cleanup_old_versions(product.id, job.target_version)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "清理旧版本知识块失败",
                job_id=job.id,
                product_id=product.id,
                error=f"{type(exc).__name__}: {exc}",
            )
    finally:
        try:
            pipeline.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            vector_store.client.close()
        except Exception:  # noqa: BLE001
            pass


async def _finalize_retry(job: KbIngestJob, error: str) -> None:
    """失败但还有重试次数：回到 pending，按指数退避延迟重投。"""
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await KbIngestJobRepository(session).reschedule(job.id, error=error)

    delay = settings.kb.retry_backoff_seconds * (2 ** max(job.attempt - 1, 0))
    if enqueue_ingest_job(job.id, job.product_id, countdown=delay):
        logger.info(
            "知识库入库任务将在退避后重试",
            job_id=job.id,
            attempt=job.attempt,
            max_attempts=job.max_attempts,
            delay_seconds=delay,
        )
    else:
        logger.warning(
            "知识库任务重试消息投递失败，将由补偿任务重新投递",
            job_id=job.id,
            delay_seconds=delay,
        )


async def _finalize_failure(job: KbIngestJob, error: str) -> None:
    """重试耗尽：标记 failed 并把消息投递到死信队列。"""
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await KbIngestJobRepository(session).mark_failed(job.id, error=error)

    if dispatch_dead_letter(job.id, error):
        logger.error(
            "知识库入库任务进入死信队列",
            job_id=job.id,
            product_id=job.product_id,
            error=error,
        )
    else:
        logger.warning(
            "知识库死信消息投递失败，失败任务已记录在 kb_ingest_jobs",
            job_id=job.id,
            error=error,
        )
