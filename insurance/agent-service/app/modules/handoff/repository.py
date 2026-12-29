from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.handoff.models import HandoffTicket


class HandoffRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_pending_by_thread(self, thread_id: UUID) -> HandoffTicket | None:
        stmt = select(HandoffTicket).where(
            HandoffTicket.thread_id == thread_id,
            HandoffTicket.status == "pending",
        )
        return await self.session.scalar(stmt)

    async def create_pending(
        self,
        *,
        user_id: int,
        thread_id: UUID,
        source: str,
        reason: str | None = None,
    ) -> tuple[HandoffTicket, bool]:
        """原子创建 pending 工单。

        依赖部分唯一索引做去重：并发请求下只有一条能插入成功，
        未插入成功的请求返回已存在的 pending 工单。
        返回值第二个元素表示本次是否新建。
        """
        ticket_id = uuid4()
        stmt = (
            pg_insert(HandoffTicket)
            .values(
                id=ticket_id,
                user_id=user_id,
                thread_id=thread_id,
                source=source,
                reason=reason,
                status="pending",
            )
            .on_conflict_do_nothing(
                index_elements=[HandoffTicket.thread_id],
                index_where=text("status = 'pending'"),
            )
            .returning(HandoffTicket.id)
        )
        inserted_id = await self.session.scalar(stmt)
        if inserted_id is None:
            existing = await self.find_pending_by_thread(thread_id)
            if existing is None:
                raise RuntimeError("创建转人工工单失败：冲突后未找到已存在的 pending 工单")
            return existing, False

        ticket = await self.session.get(HandoffTicket, inserted_id)
        if ticket is None:
            raise RuntimeError("创建转人工工单失败：未读取到新插入的工单")
        return ticket, True
