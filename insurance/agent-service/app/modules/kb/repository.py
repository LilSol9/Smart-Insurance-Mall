from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.kb.models import KbDocument, KbIngestJob

# 占用唯一部分索引的“进行中”状态：同一产品同时只允许一条任务处于这两个状态之一
ACTIVE_JOB_STATUSES = ("pending", "running")
# 允许入队/重投的状态
DISPATCHABLE_JOB_STATUSES = ("pending",)


class KbDocumentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_product_id(self, product_id: int) -> KbDocument | None:
        return await self.session.scalar(
            select(KbDocument).where(KbDocument.product_id == product_id)
        )

    async def list_all(self) -> list[KbDocument]:
        result = await self.session.scalars(
            select(KbDocument).order_by(KbDocument.product_id.asc())
        )
        return list(result.all())

    async def activate(
        self,
        *,
        product_id: int,
        kb_version: int,
        content_hash: str,
        clause_name: str,
        source_path: str,
        parent_chunk_count: int,
    ) -> None:
        """把版本切换为当前生效版本（单条 UPSERT，事务提交即原子生效）。"""
        now = func.now()
        stmt = (
            pg_insert(KbDocument)
            .values(
                product_id=product_id,
                clause_name=clause_name,
                source_path=source_path,
                content_hash=content_hash,
                active_version=kb_version,
                parent_chunk_count=parent_chunk_count,
                activated_at=now,
            )
            .on_conflict_do_update(
                index_elements=[KbDocument.product_id],
                set_={
                    "clause_name": clause_name,
                    "source_path": source_path,
                    "content_hash": content_hash,
                    "active_version": kb_version,
                    "parent_chunk_count": parent_chunk_count,
                    "activated_at": now,
                    "updated_at": now,
                },
            )
        )
        await self.session.execute(stmt)

    async def register_baseline(
        self,
        *,
        product_id: int,
        kb_version: int,
        content_hash: str,
        clause_name: str,
        source_path: str,
        parent_chunk_count: int,
    ) -> bool:
        """存量数据基线登记：仅当该产品还没有 kb_documents 记录时插入。"""
        stmt = (
            pg_insert(KbDocument)
            .values(
                product_id=product_id,
                clause_name=clause_name,
                source_path=source_path,
                content_hash=content_hash,
                active_version=kb_version,
                parent_chunk_count=parent_chunk_count,
            )
            .on_conflict_do_nothing(index_elements=[KbDocument.product_id])
        )
        result = await self.session.execute(stmt)
        return bool(result.rowcount)


class KbIngestJobRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, job_id: int) -> KbIngestJob | None:
        return await self.session.get(KbIngestJob, job_id)

    async def get_active_by_product_id(self, product_id: int) -> KbIngestJob | None:
        return await self.session.scalar(
            select(KbIngestJob)
            .where(
                KbIngestJob.product_id == product_id,
                KbIngestJob.status.in_(ACTIVE_JOB_STATUSES),
            )
            .order_by(KbIngestJob.id.desc())
            .limit(1)
        )

    async def list_jobs(
        self,
        *,
        status: str | None = None,
        product_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[KbIngestJob]:
        conditions = []
        if status:
            conditions.append(KbIngestJob.status == status)
        if product_id is not None:
            conditions.append(KbIngestJob.product_id == product_id)
        result = await self.session.scalars(
            select(KbIngestJob)
            .where(*conditions)
            .order_by(KbIngestJob.created_at.desc(), KbIngestJob.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.all())

    async def claim(self, job_id: int) -> KbIngestJob | None:
        """原子认领：只有 status=pending 的任务才会被置为 running 并累加 attempt。

        同一条消息被重复投递时，只有第一个消费者能认领成功，其余直接跳过。
        """
        stmt = (
            update(KbIngestJob)
            .where(KbIngestJob.id == job_id, KbIngestJob.status == "pending")
            .values(
                status="running",
                stage="claimed",
                attempt=KbIngestJob.attempt + 1,
                started_at=func.now(),
                finished_at=None,
                error=None,
                updated_at=func.now(),
            )
            .returning(KbIngestJob)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_stage(self, job_id: int, stage: str) -> None:
        await self.session.execute(
            update(KbIngestJob)
            .where(KbIngestJob.id == job_id, KbIngestJob.status == "running")
            .values(stage=stage, updated_at=func.now())
        )

    async def mark_success(
        self,
        job_id: int,
        *,
        content_hash: str,
        clause_name: str,
    ) -> None:
        await self.session.execute(
            update(KbIngestJob)
            .where(KbIngestJob.id == job_id, KbIngestJob.status == "running")
            .values(
                status="success",
                stage=None,
                error=None,
                content_hash=content_hash,
                clause_name=clause_name,
                finished_at=func.now(),
                updated_at=func.now(),
            )
        )

    async def reschedule(self, job_id: int, *, error: str) -> None:
        """失败但还有剩余重试次数：回到 pending 等待延迟重投。"""
        await self.session.execute(
            update(KbIngestJob)
            .where(KbIngestJob.id == job_id, KbIngestJob.status == "running")
            .values(
                status="pending",
                error=error,
                queued_at=func.now(),
                updated_at=func.now(),
            )
        )

    async def mark_failed(self, job_id: int, *, error: str) -> None:
        await self.session.execute(
            update(KbIngestJob)
            .where(
                KbIngestJob.id == job_id,
                KbIngestJob.status.in_(("pending", "running")),
            )
            .values(
                status="failed",
                error=error,
                finished_at=func.now(),
                updated_at=func.now(),
            )
        )

    async def touch_queued(self, job_id: int, *, queued_at: datetime | None = None) -> None:
        await self.session.execute(
            update(KbIngestJob)
            .where(KbIngestJob.id == job_id, KbIngestJob.status == "pending")
            .values(
                queued_at=queued_at or func.now(),
                updated_at=func.now(),
            )
        )

    async def mark_dead_lettered(self, job_id: int, *, error: str | None = None) -> None:
        values: dict = {
            "dead_lettered_at": func.coalesce(KbIngestJob.dead_lettered_at, func.now()),
            "updated_at": func.now(),
        }
        if error is not None:
            values["error"] = func.coalesce(KbIngestJob.error, error)
        await self.session.execute(
            update(KbIngestJob).where(KbIngestJob.id == job_id).values(**values)
        )

    async def list_stale_pending(
        self, *, cutoff: datetime, limit: int = 100, for_update: bool = False
    ) -> list[KbIngestJob]:
        stmt = (
            select(KbIngestJob)
            .where(
                KbIngestJob.status == "pending",
                KbIngestJob.queued_at < cutoff,
            )
            .order_by(KbIngestJob.queued_at.asc(), KbIngestJob.id.asc())
            .limit(limit)
        )
        if for_update:
            stmt = stmt.with_for_update(skip_locked=True)
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def list_timed_out_running(
        self, *, cutoff: datetime, limit: int = 100, for_update: bool = False
    ) -> list[KbIngestJob]:
        stmt = (
            select(KbIngestJob)
            .where(
                KbIngestJob.status == "running",
                or_(
                    KbIngestJob.started_at.is_(None),
                    KbIngestJob.started_at < cutoff,
                ),
            )
            .order_by(KbIngestJob.started_at.asc().nullsfirst(), KbIngestJob.id.asc())
            .limit(limit)
        )
        if for_update:
            stmt = stmt.with_for_update(skip_locked=True)
        result = await self.session.scalars(stmt)
        return list(result.all())
