from uuid import UUID

from sqlalchemy import ARRAY, BigInteger, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin


class ParentChunk(Base, CreateAtMixin):
    """父知识块"""

    __tablename__ = "parent_chunks"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
    )
    product_id: Mapped[int] = mapped_column(BigInteger)
    clause_name: Mapped[str] = mapped_column(String(300))
    section_path: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        default=list,
    )
    content: Mapped[str] = mapped_column(Text)
    # 知识库版本号：与 Milvus 子块的 kb_version、kb_documents.active_version 对齐；
    # 存量数据（未带版本的切块）统一为 1
    kb_version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default="1",
        nullable=False,
    )
