"""知识库增量同步：hash 轮询扫描 + 任务补偿（reconcile）。

- `scan_and_enqueue`：计算 data/raw/kb 下条款 PDF 的 SHA-256，对比 kb_documents，
  发现新增/变更/条款名变化时创建 kb_ingest_jobs（同一产品 pending/running 去重），
  提交事务后投递 RabbitMQ。
- `reconcile_jobs`：beat 每轮调用；补投长时间 pending 的任务，并回收超时的 running 任务。
"""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.exc import IntegrityError

from app.core.config import APP_ROOT, settings
from app.core.exceptions import ApiError
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.kb.models import KbIngestJob
from app.modules.kb.queue import dispatch_dead_letter, enqueue_ingest_job
from app.modules.kb.repository import KbDocumentRepository, KbIngestJobRepository
from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository
from app.rag.repository import ParentChunkRepository

logger = get_logger(__name__)

# 相对 APP_ROOT 的条款 PDF 目录
KB_RAW_RELATIVE_DIR = Path("data") / "raw" / "kb"
# 存量数据（未带版本号的切块）统一视为版本 1
BASELINE_KB_VERSION = 1


def kb_source_path(clause_name: str) -> Path:
    return APP_ROOT / KB_RAW_RELATIVE_DIR / clause_name


def kb_source_relpath(clause_name: str) -> str:
    return (KB_RAW_RELATIVE_DIR / clause_name).as_posix()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class ScanOutcome:
    """一次扫描/重建请求的结果。"""

    jobs: list[KbIngestJob] = field(default_factory=list)  # 新建或复用的进行中任务
    created_job_ids: list[int] = field(default_factory=list)  # 本次新建的任务 id（需投递 MQ）
    created: int = 0
    existing: int = 0  # 已有进行中任务被复用（去重）
    skipped: int = 0  # 无需更新
    baselined: int = 0  # 存量数据登记基线版本
    missing_files: list[str] = field(default_factory=list)
    dispatch_failed: int = 0


async def _load_target_products(session, product_id: int | None) -> list[Product]:
    if product_id is not None:
        product = await session.get(Product, product_id)
        if product is None:
            raise ApiError(404, "PRODUCT_NOT_FOUND", f"保险产品不存在: {product_id}")
        if product.status != "active":
            raise ApiError(400, "PRODUCT_INACTIVE", "保险产品已下架，无法重建知识库")
        return [product]
    # 全量：只处理上架中的产品
    return await ProductRepository(session).find_by_category()


def stale_pending_seconds() -> int:
    """pending 任务多久还没有被消费就认为消息丢失，需要补投。

    必须大于重试退避的最大等待时间，否则会把延迟重试中的任务当成丢失重复投递。
    """
    max_backoff = settings.kb.retry_backoff_seconds * (
        2 ** max(settings.kb.max_attempts - 2, 0)
    )
    return max(settings.kb.reconcile_interval_seconds * 2, max_backoff + settings.kb.reconcile_interval_seconds)


async def scan_and_enqueue(
    *,
    trigger_type: str = "poll",
    product_id: int | None = None,
    force: bool = False,
    dispatch: bool = True,
) -> ScanOutcome:
    """扫描条款文件变化并按需创建入库任务。

    Args:
        trigger_type: poll(定时轮询) / manual(手动重建) / sweep(补偿)
        product_id: 指定单个产品；None 表示全量上架产品
        force: True 时忽略 hash 是否变化，强制重建
        dispatch: 是否在事务提交后投递 RabbitMQ（脚本同步执行时可传 False）
    """
    outcome = ScanOutcome()

    async with AsyncSessionFactory() as session:
        async with session.begin():
            products = await _load_target_products(session, product_id)
            doc_repo = KbDocumentRepository(session)
            job_repo = KbIngestJobRepository(session)
            parent_repo = ParentChunkRepository(session)

            for product in products:
                path = kb_source_path(product.clause_name)
                if not path.is_file():
                    logger.warning(
                        "知识库条款源文件缺失，跳过",
                        product_id=product.id,
                        clause_name=product.clause_name,
                    )
                    outcome.missing_files.append(product.clause_name)
                    outcome.skipped += 1
                    continue

                file_hash = sha256_file(path)
                doc = await doc_repo.get_by_product_id(product.id)

                if doc is None:
                    # 存量基线：已有切块但还没有 kb_documents 记录（版本化之前入库的历史数据），
                    # 按当前文件登记为版本 1 作为基线，不重复触发解析入库。
                    existing_chunks = await parent_repo.count_by_product_id(product.id)
                    if existing_chunks > 0:
                        inserted = await doc_repo.register_baseline(
                            product_id=product.id,
                            kb_version=await parent_repo.max_kb_version(product.id) or BASELINE_KB_VERSION,
                            content_hash=file_hash,
                            clause_name=product.clause_name,
                            source_path=kb_source_relpath(product.clause_name),
                            parent_chunk_count=existing_chunks,
                        )
                        if inserted:
                            outcome.baselined += 1
                            logger.info(
                                "登记存量知识库基线版本",
                                product_id=product.id,
                                kb_version=BASELINE_KB_VERSION,
                                content_hash=file_hash[:12],
                            )
                        outcome.skipped += 1
                        continue

                needs_ingest = (
                    force
                    or doc is None
                    or doc.content_hash != file_hash
                    or doc.clause_name != product.clause_name
                )
                if not needs_ingest:
                    outcome.skipped += 1
                    continue

                # 去重：同一产品已有排队/执行中的任务时直接复用，不重复创建
                active_job = await job_repo.get_active_by_product_id(product.id)
                if active_job is not None:
                    if active_job.status == "pending" and (
                        active_job.content_hash != file_hash
                        or active_job.clause_name != product.clause_name
                    ):
                        # 文件在排队期间又变了：更新任务记录的目标文件，执行时以实际文件为准
                        active_job.content_hash = file_hash
                        active_job.clause_name = product.clause_name
                    outcome.existing += 1
                    outcome.jobs.append(active_job)
                    continue

                # 目标版本号 = 当前生效版本 + 1；全新产品（无切块无文档）从 1 开始
                base_version = (
                    doc.active_version
                    if doc is not None
                    else await parent_repo.max_kb_version(product.id)
                )
                new_job = KbIngestJob(
                    product_id=product.id,
                    clause_name=product.clause_name,
                    content_hash=file_hash,
                    target_version=base_version + 1,
                    trigger_type=trigger_type,
                    status="pending",
                    attempt=0,
                    max_attempts=settings.kb.max_attempts,
                )
                try:
                    # 嵌套事务（SAVEPOINT）：并发创建撞上唯一部分索引时只回滚这一条
                    async with session.begin_nested():
                        session.add(new_job)
                        await session.flush()
                except IntegrityError:
                    existing_job = await job_repo.get_active_by_product_id(product.id)
                    outcome.existing += 1
                    if existing_job is not None:
                        outcome.jobs.append(existing_job)
                    continue

                outcome.created += 1
                outcome.jobs.append(new_job)
                outcome.created_job_ids.append(new_job.id)

    # 事务提交后再投递 MQ；投递失败的任务仍是 pending，由 reconcile 补投
    if dispatch and outcome.created_job_ids:
        created_ids = set(outcome.created_job_ids)
        for job in outcome.jobs:
            if job.id not in created_ids:
                continue
            if enqueue_ingest_job(job.id, job.product_id):
                logger.info(
                    "知识库入库任务已投递",
                    job_id=job.id,
                    product_id=job.product_id,
                    target_version=job.target_version,
                    trigger_type=trigger_type,
                )
            else:
                outcome.dispatch_failed += 1

    return outcome


async def reconcile_jobs() -> dict[str, int]:
    """补偿：补投丢失的 pending 任务 + 回收超时的 running 任务。"""
    now = datetime.now(timezone.utc)
    pending_cutoff = now - timedelta(seconds=stale_pending_seconds())
    lease_cutoff = now - timedelta(minutes=settings.kb.lease_timeout_minutes)

    redispatch: list[tuple[int, int]] = []
    dead_letters: list[tuple[int, str]] = []
    redelivered_pending = 0
    requeued_timed_out = 0
    failed_timed_out = 0

    async with AsyncSessionFactory() as session:
        async with session.begin():
            job_repo = KbIngestJobRepository(session)

            # 1) pending 太久没有被消费：重新投递一次（SET queued_at=now，下轮再判断）
            stale_pending = await job_repo.list_stale_pending(
                cutoff=pending_cutoff, for_update=True
            )
            for job in stale_pending:
                job.queued_at = now
                job.updated_at = now
                redispatch.append((job.id, job.product_id))
            redelivered_pending = len(stale_pending)

            # 2) running 超时（worker 崩溃/失联）：还有重试次数则重新入队，否则标记失败进死信
            timed_out = await job_repo.list_timed_out_running(
                cutoff=lease_cutoff, for_update=True
            )
            for job in timed_out:
                error = (
                    f"任务执行超时（超过 {settings.kb.lease_timeout_minutes} 分钟），"
                    "由补偿任务收回"
                )
                if job.attempt >= job.max_attempts:
                    job.status = "failed"
                    job.error = error
                    job.finished_at = now
                    job.updated_at = now
                    failed_timed_out += 1
                    dead_letters.append((job.id, error))
                else:
                    job.status = "pending"
                    job.error = error
                    job.queued_at = now
                    job.updated_at = now
                    requeued_timed_out += 1
                    redispatch.append((job.id, job.product_id))

    for job_id, product_id in redispatch:
        enqueue_ingest_job(job_id, product_id)
    for job_id, error in dead_letters:
        dispatch_dead_letter(job_id, error)

    if redelivered_pending or requeued_timed_out or failed_timed_out:
        logger.info(
            "知识库任务补偿完成",
            redelivered_pending=redelivered_pending,
            requeued_timed_out=requeued_timed_out,
            failed_timed_out=failed_timed_out,
        )
    return {
        "redelivered_pending": redelivered_pending,
        "requeued_timed_out": requeued_timed_out,
        "failed_timed_out": failed_timed_out,
    }


async def mark_dead_letter(job_id: int, error: str | None = None) -> None:
    """死信队列消费者：记录 dead_lettered_at，失败任务仍以 kb_ingest_jobs 为准。"""
    async with AsyncSessionFactory() as session:
        async with session.begin():
            await KbIngestJobRepository(session).mark_dead_lettered(
                job_id, error=error
            )
