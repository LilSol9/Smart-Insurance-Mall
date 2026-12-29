from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import ParentChunk


class ParentChunkRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_by_product_id(self, product_id: int) -> None:
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id
            )
        )

    async def delete_by_product_id_and_version(
        self, product_id: int, kb_version: int
    ) -> None:
        """删除某个产品指定版本的父块（写入新版本前清理残留，保证重试幂等）。"""
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id,
                ParentChunk.kb_version == kb_version,
            )
        )

    async def delete_by_product_id_except_version(
        self, product_id: int, kb_version: int
    ) -> None:
        """版本切换成功后清理旧版本父块。"""
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id,
                ParentChunk.kb_version != kb_version,
            )
        )

    def add_all(self, parent_chunks: list[ParentChunk]) -> None:
        self.session.add_all(parent_chunks)

    async def list_by_ids(self, ids: list[str]) -> list[ParentChunk]:
        result = await self.session.scalars(
            select(ParentChunk).where(ParentChunk.id.in_(ids))
        )
        return result.all()

    async def count_by_product_id(self, product_id: int) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(ParentChunk)
                .where(ParentChunk.product_id == product_id)
            )
            or 0
        )

    async def max_kb_version(self, product_id: int) -> int:
        return int(
            await self.session.scalar(
                select(func.coalesce(func.max(ParentChunk.kb_version), 0))
                .where(ParentChunk.product_id == product_id)
            )
            or 0
        )
