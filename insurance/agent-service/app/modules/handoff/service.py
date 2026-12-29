from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.modules.handoff.models import HandoffTicket
from app.modules.handoff.repository import HandoffRepository
from app.modules.handoff.schemas import HandoffSource

logger = get_logger(__name__)


class HandoffService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = HandoffRepository(session)

    async def create_ticket(
        self,
        *,
        user_id: int,
        thread_id: UUID,
        source: HandoffSource = "user_request",
        reason: str | None = None,
    ) -> tuple[HandoffTicket, bool]:
        """为会话创建转人工工单（幂等）。

        同一会话已有 pending 工单时直接复用，返回 (工单, 是否本次新建)。
        """
        try:
            ticket, created = await self.repository.create_pending(
                user_id=user_id,
                thread_id=thread_id,
                source=source,
                reason=reason,
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise

        logger.info(
            "转人工工单已就绪",
            ticket_id=str(ticket.id),
            ticket_no=ticket.ticket_no,
            user_id=user_id,
            thread_id=str(thread_id),
            source=source,
            created=created,
        )
        return ticket, created

    async def get_pending_ticket(self, thread_id: UUID) -> HandoffTicket | None:
        return await self.repository.find_pending_by_thread(thread_id)


async def create_handoff_ticket(
    *,
    user_id: int,
    thread_id: UUID,
    source: HandoffSource = "user_request",
    reason: str | None = None,
) -> tuple[HandoffTicket, bool]:
    """使用独立会话创建转人工工单，供 Graph 节点与工具调用。"""
    from app.infra.database import AsyncSessionFactory

    async with AsyncSessionFactory() as session:
        service = HandoffService(session)
        return await service.create_ticket(
            user_id=user_id,
            thread_id=thread_id,
            source=source,
            reason=reason,
        )
