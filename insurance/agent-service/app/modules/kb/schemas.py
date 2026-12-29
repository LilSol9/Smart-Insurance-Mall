from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KbReindexRequest(BaseModel):
    """手动重建知识库请求。"""

    product_id: int | None = Field(
        default=None,
        description="指定保险产品主键；为空表示全量上架产品",
    )
    force: bool = Field(
        default=False,
        description="默认按 hash 增量判断，只有新增/变更才入队；True 时忽略 hash 强制重建",
    )


class KbIngestJobResponse(BaseModel):
    """知识库入库任务。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    clause_name: str
    content_hash: str
    target_version: int
    trigger_type: str
    status: str
    stage: str | None = None
    attempt: int
    max_attempts: int
    error: str | None = None
    queued_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    dead_lettered_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class KbReindexResponse(BaseModel):
    """手动重建结果：jobs 为本次新建或复用的进行中任务。"""

    jobs: list[KbIngestJobResponse] = Field(default_factory=list)
    created: int = 0
    existing: int = 0
    skipped: int = 0
    baselined: int = 0
    missing_files: list[str] = Field(default_factory=list)
    dispatch_failed: int = 0


class KbDocumentResponse(BaseModel):
    """知识库文档（当前生效版本）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    clause_name: str
    source_path: str
    content_hash: str
    active_version: int
    parent_chunk_count: int
    activated_at: datetime
    updated_at: datetime
