"""知识库任务投递：只负责把消息发到 RabbitMQ，不负责状态。

所有返回值均为 bool：投递失败只记日志不抛异常，任务仍是 pending，
由 `kb.reconcile` 补偿任务重新投递（PG 的 kb_ingest_jobs 是唯一事实来源）。
"""

from app.core.logging import get_logger
from app.worker.celery_app import (
    DLX_EXCHANGE_NAME,
    EXCHANGE_NAME,
    QUEUE_DEAD,
    QUEUE_INGEST,
    QUEUE_SCHEDULE,
    TASK_DEAD_LETTER,
    TASK_INGEST_JOB,
    TASK_RECONCILE,
    celery_app,
)

logger = get_logger(__name__)


def enqueue_ingest_job(job_id: int, product_id: int, countdown: float | None = None) -> bool:
    """投递入库任务，routing key = kb.ingest.<product_id>。"""
    options: dict = {
        "queue": QUEUE_INGEST,
        "exchange": EXCHANGE_NAME,
        "routing_key": f"kb.ingest.{product_id}",
        "retry": False,
    }
    if countdown is not None and countdown > 0:
        options["countdown"] = countdown
    try:
        celery_app.send_task(TASK_INGEST_JOB, args=[job_id], **options)
        return True
    except Exception as exc:  # noqa: BLE001 - broker 不可用时降级为后续补偿投递
        logger.warning(
            "知识库入库任务投递 RabbitMQ 失败，等待补偿任务重投",
            job_id=job_id,
            product_id=product_id,
            error=str(exc),
        )
        return False


def dispatch_dead_letter(job_id: int, error: str | None = None) -> bool:
    """重试耗尽的任务投递到死信队列 kb.ingest.dead。"""
    try:
        celery_app.send_task(
            TASK_DEAD_LETTER,
            args=[job_id, error],
            queue=QUEUE_DEAD,
            exchange=DLX_EXCHANGE_NAME,
            routing_key=QUEUE_DEAD,
            retry=False,
        )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "知识库死信消息投递 RabbitMQ 失败",
            job_id=job_id,
            error=str(exc),
        )
        return False


def dispatch_reconcile() -> bool:
    """投递一次补偿检查任务（worker 启动时调用）。"""
    try:
        celery_app.send_task(
            TASK_RECONCILE,
            queue=QUEUE_SCHEDULE,
            exchange=EXCHANGE_NAME,
            routing_key=QUEUE_SCHEDULE,
            retry=False,
        )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("知识库补偿任务投递 RabbitMQ 失败", error=str(exc))
        return False
