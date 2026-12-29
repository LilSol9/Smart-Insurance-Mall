from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.kb.schemas import (
    KbDocumentResponse,
    KbIngestJobResponse,
    KbReindexRequest,
    KbReindexResponse,
)
from app.modules.kb.service import KbService

router = APIRouter(prefix="/api/v1/kb", tags=["知识库管理接口"])

JobStatus = Literal["pending", "running", "success", "failed"]


async def get_kb_service(
    session: AsyncSession = Depends(get_session),
) -> KbService:
    return KbService(session)


@router.post("/reindex", response_model=KbReindexResponse, summary="手动触发知识库重建（单产品或全量）")
async def reindex_kb(
    request: KbReindexRequest,
    service: KbService = Depends(get_kb_service),
) -> KbReindexResponse:
    """按产品重建知识库：
    - 不传 product_id 表示全量扫描上架产品；
    - 默认（force=false）按文件 SHA-256 增量判断，只有新增/变更才创建任务；
    - 同一产品已有排队/执行中的任务时直接复用该任务（去重）；
    - force=true 时忽略 hash 强制重建。

    接口只负责创建任务（kb_ingest_jobs）并投递 RabbitMQ，实际解析入库由 worker 异步完成，
    通过 GET /api/v1/kb/jobs 查看进度。
    """
    outcome = await service.reindex(
        product_id=request.product_id,
        force=request.force,
    )
    return KbReindexResponse(
        jobs=[KbIngestJobResponse.model_validate(job) for job in outcome.jobs],
        created=outcome.created,
        existing=outcome.existing,
        skipped=outcome.skipped,
        baselined=outcome.baselined,
        missing_files=outcome.missing_files,
        dispatch_failed=outcome.dispatch_failed,
    )


@router.get("/jobs", response_model=list[KbIngestJobResponse], summary="查询知识库入库任务列表")
async def list_kb_jobs(
    status: JobStatus | None = Query(default=None, description="按任务状态过滤"),
    product_id: int | None = Query(default=None, description="按保险产品过滤"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: KbService = Depends(get_kb_service),
) -> list[KbIngestJobResponse]:
    jobs = await service.list_jobs(
        status=status,
        product_id=product_id,
        limit=limit,
        offset=offset,
    )
    return [KbIngestJobResponse.model_validate(job) for job in jobs]


@router.get("/jobs/{job_id}", response_model=KbIngestJobResponse, summary="查询单个知识库入库任务")
async def get_kb_job(
    job_id: int,
    service: KbService = Depends(get_kb_service),
) -> KbIngestJobResponse:
    job = await service.get_job(job_id)
    return KbIngestJobResponse.model_validate(job)


@router.get("/documents", response_model=list[KbDocumentResponse], summary="查询知识库当前生效版本")
async def list_kb_documents(
    service: KbService = Depends(get_kb_service),
) -> list[KbDocumentResponse]:
    documents = await service.list_documents()
    return [KbDocumentResponse.model_validate(doc) for doc in documents]
