from uuid import UUID, uuid4

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class HandoffTicket(Base, CreateAtMixin, UpdateAtMixin):
    """转人工工单。

    同一会话同时只允许存在一张 pending 工单，由部分唯一索引
    uq_handoff_tickets_pending_thread 保证，重复请求会复用已有工单。
    """

    __tablename__ = "handoff_tickets"
    __table_args__ = (
        Index(
            "uq_handoff_tickets_pending_thread",
            "thread_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("idx_handoff_tickets_user_status", "user_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id"),
    )
    thread_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("chat_threads.id", ondelete="CASCADE"),
    )
    source: Mapped[str] = mapped_column(
        String(30),
        default="user_request",
        server_default="user_request",
    )
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
    )

    @property
    def ticket_no(self) -> str:
        """对外展示的工单号"""
        return f"HT-{self.id.hex[:8].upper()}"
