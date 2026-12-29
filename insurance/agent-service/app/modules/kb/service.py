from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ApiError
from app.modules.kb.models import KbDocument, KbIngestJob
from app.modules.kb.repository import KbDocumentRepository, KbIngestJobRepository
from app.modules.kb.sync import ScanOutcome, scan_and_enqueue


class KbService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.document_repository = KbDocumentRepository(session)
        self.job_repository = KbIngestJobRepository(session)

    async def reindex(
        self,
        *,
        product_id: int | None = None,
        force: bool = False,
    ) -> ScanOutcome:
        """手动触发重建：创建任务并投递 RabbitMQ（与定时轮询共用同一套去重/投递逻辑）。"""
        return await scan_and_enqueue(
            trigger_type="manual",
            product_id=product_id,
            force=force,
        )

    async def list_jobs(
        self,
        *,
        status: str | None = None,
        product_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[KbIngestJob]:
        return await self.job_repository.list_jobs(
            status=status,
            product_id=product_id,
            limit=limit,
            offset=offset,
        )

    async def get_job(self, job_id: int) -> KbIngestJob:
        job = await self.job_repository.get(job_id)
        if job is None:
            raise ApiError(404, "KB_JOB_NOT_FOUND", f"知识库任务不存在: {job_id}")
        return job

    async def list_documents(self) -> list[KbDocument]:
        return await self.document_repository.list_all()
