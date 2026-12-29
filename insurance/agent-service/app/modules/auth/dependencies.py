from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.common.user import User
from app.core.security import decode_token
from app.infra.database import AsyncSessionFactory
from app.modules.auth.exceptions import (
    InactiveUserError,
    InvalidAccessTokenError,
    UserNotFoundError,
)
from app.modules.auth.repository import UserRepository

# auto_error=False：缺失 Authorization 头时由我们自己抛 INVALID_ACCESS_TOKEN
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> User:
    """从 `Authorization: Bearer <access_token>` 解析当前登录用户。

    使用独立的短会话查询用户，不复用请求级 session：
    业务 service 里普遍用 `async with session.begin()` 开启事务，
    如果鉴权依赖在同一 session 上先做了一次 SELECT（autobegin），
    业务层再 begin() 会报 "A transaction is already begun on this Session"。
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidAccessTokenError

    payload = decode_token(credentials.credentials, "access")
    if payload is None:
        raise InvalidAccessTokenError

    async with AsyncSessionFactory() as session:
        user = await UserRepository(session).get(int(payload["sub"]))
        if user is None:
            raise UserNotFoundError
        if user.status != "active":
            raise InactiveUserError
        # 会话关闭后对象为 detached，但属性已加载（expire_on_commit=False）
        session.expunge(user)
    return user
