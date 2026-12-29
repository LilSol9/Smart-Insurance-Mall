"""Celery 应用：知识库增量更新的任务队列（RabbitMQ broker + beat 定时轮询）。

拓扑（RabbitMQ）：
- 主 exchange `kb.ingest`（topic, durable）
  - queue `kb.ingest`        绑定 `kb.ingest.#`，routing key 形如 `kb.ingest.<product_id>`；
                             配置 DLX：被拒绝/过期的消息转入 `kb.ingest.dlx`
  - queue `kb.schedule`      绑定 `kb.schedule`，承载 beat 发出的轮询/补偿任务
- 死信 exchange `kb.ingest.dlx`（direct, durable）
  - queue `kb.ingest.dead`   绑定 `kb.ingest.dead`，重试耗尽后的任务进入这里，由 `kb.dead_letter` 记录

PG 的 `kb_ingest_jobs` 是唯一事实来源，RabbitMQ 只负责投递：
投递失败或消息丢失时，`kb.reconcile` 会把仍处于 pending 的任务重新投递一次。
"""

from celery import Celery
from kombu import Exchange, Queue

from app.core.config import settings
from app.core.logging import configure_logging

configure_logging(settings.logging.level)

EXCHANGE_NAME = "kb.ingest"
EXCHANGE = Exchange(EXCHANGE_NAME, type="topic", durable=True)

DLX_EXCHANGE_NAME = "kb.ingest.dlx"
DLX_EXCHANGE = Exchange(DLX_EXCHANGE_NAME, type="direct", durable=True)

QUEUE_INGEST = settings.mq.ingest_queue  # kb.ingest
QUEUE_DEAD = settings.mq.dead_queue  # kb.ingest.dead
QUEUE_SCHEDULE = settings.mq.schedule_queue  # kb.schedule

TASK_INGEST_JOB = "kb.ingest_job"
TASK_DEAD_LETTER = "kb.dead_letter"
TASK_SCAN = "kb.scan"
TASK_RECONCILE = "kb.reconcile"

celery_app = Celery(
    "insurance_kb",
    broker=settings.mq.broker_url,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    # ---- 序列化与结果 ----
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    # ---- 队列拓扑 ----
    task_default_queue=QUEUE_INGEST,
    task_default_exchange=EXCHANGE_NAME,
    task_default_exchange_type="topic",
    task_default_routing_key="kb.ingest",
    task_queues=(
        Queue(
            QUEUE_INGEST,
            exchange=EXCHANGE,
            routing_key="kb.ingest.#",
            durable=True,
            queue_arguments={
                # 被 reject / 过期 的消息进入死信交换机，再由它路由到 kb.ingest.dead
                "x-dead-letter-exchange": DLX_EXCHANGE_NAME,
                "x-dead-letter-routing-key": QUEUE_DEAD,
            },
        ),
        Queue(
            QUEUE_SCHEDULE,
            exchange=EXCHANGE,
            routing_key=QUEUE_SCHEDULE,
            durable=True,
        ),
        Queue(
            QUEUE_DEAD,
            exchange=DLX_EXCHANGE,
            routing_key=QUEUE_DEAD,
            durable=True,
        ),
    ),
    task_routes={
        TASK_INGEST_JOB: {
            "queue": QUEUE_INGEST,
            "exchange": EXCHANGE_NAME,
            "routing_key": "kb.ingest",
        },
        TASK_SCAN: {
            "queue": QUEUE_SCHEDULE,
            "exchange": EXCHANGE_NAME,
            "routing_key": QUEUE_SCHEDULE,
        },
        TASK_RECONCILE: {
            "queue": QUEUE_SCHEDULE,
            "exchange": EXCHANGE_NAME,
            "routing_key": QUEUE_SCHEDULE,
        },
        TASK_DEAD_LETTER: {
            "queue": QUEUE_DEAD,
            "exchange": DLX_EXCHANGE_NAME,
            "routing_key": QUEUE_DEAD,
        },
    },
    # ---- 可靠性：消费完成才 ack，worker 进程丢失时消息被 reject（走 DLX）----
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # ---- broker 连接 ----
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=2,
    # ---- 定时轮询：celery beat ----
    timezone="Asia/Shanghai",
    enable_utc=True,
    beat_schedule={
        # 定期扫描条款文件 hash / products.clause_name 变化，发现变化则创建入库任务
        "kb-poll-scan": {
            "task": TASK_SCAN,
            "schedule": float(settings.kb.poll_interval_minutes * 60),
        },
        # 定期补偿：补投 pending 任务、回收超时的 running 任务
        "kb-reconcile": {
            "task": TASK_RECONCILE,
            "schedule": float(settings.kb.reconcile_interval_seconds),
        },
    },
)

# 兼容 `celery -A app.worker.celery_app worker` 的默认查找规则（celery 会先找 app 属性）
app = celery_app
