from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.user import User


class UserRepository:
    """用户表（users）的读取与新增。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def find_by_username_or_email(self, identity: str) -> User | None:
        return await self.session.scalar(
            select(User).where(
                or_(User.username == identity, User.email == identity)
            )
        )

    async def exists_username_or_email(self, username: str, email: str) -> bool:
        found = await self.session.scalar(
            select(User.id).where(
                or_(User.username == username, User.email == email)
            )
        )
        return found is not None

    def add(self, user: User) -> None:
        self.session.add(user)
