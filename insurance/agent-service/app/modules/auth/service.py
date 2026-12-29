"""注册登录服务。

双 token 机制：
- access token：JWT，默认 30 分钟，只验签不查 Redis，前端保存在内存；
- refresh token：JWT，默认 7 天，放在 httpOnly cookie 里；它的 jti 在 Redis 中维护白名单。

refresh 轮换与泄露检测：
- 每次刷新都把旧 jti 标记为 grace（默认 10 秒）并签发新 jti；
- 宽限期内旧 jti 再次出现（多标签页并发刷新）不算泄露，直接返回当前生效的 token；
- 宽限期过后旧 jti 再次出现，说明 token 被泄露/重放 → 吊销该用户全部 refresh token。

登录失败限流：同一身份连续失败 N 次后锁定一段时间，返回 429 RATE_LIMITED。
"""

from __future__ import annotations

import json
import re
from typing import TypeVar
from uuid import uuid4

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.user import User
from app.core.config import settings
from app.core.exceptions import ApplicationError
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.infra.redis import redis_client
from app.modules.auth.exceptions import (
    InactiveUserError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    InvalidRegisterRequestError,
    RateLimitedError,
    UserExistsError,
    UserNotFoundError,
)
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import AuthResponse, LoginRequest, RegisterRequest, UserResponse

logger = get_logger(__name__)

REFRESH_KEY = "auth:refresh:{user_id}:{jti}"
REFRESH_SET_KEY = "auth:refresh:set:{user_id}"
USED_KEY = "auth:refresh:used:{jti}"
LOGIN_FAIL_KEY = "auth:login:fail:{identity}"

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+$")
ErrorT = TypeVar("ErrorT", bound=ApplicationError)


def _fail(error_cls: type[ErrorT], message: str) -> ErrorT:
    """构造带自定义提示语的业务异常。"""
    error = error_cls()
    error.message = message
    return error


def _refresh_ttl_seconds() -> int:
    return settings.auth.refresh_token_expire_days * 24 * 3600


class AuthService:
    def __init__(self, session: AsyncSession, redis: Redis | None = None) -> None:
        self.session = session
        self.repository = UserRepository(session)
        self.redis = redis if redis is not None else redis_client

    # ------------------------------------------------------------------ 注册

    async def register(self, data: RegisterRequest) -> tuple[AuthResponse, str]:
        username = data.username.strip()
        email = data.email.strip()
        password = data.password

        if not username:
            raise _fail(InvalidRegisterRequestError, "用户名不能为空")
        if len(username) > 80:
            raise _fail(InvalidRegisterRequestError, "用户名长度不能超过 80 个字符")
        if not email or "@" not in email or not _EMAIL_PATTERN.fullmatch(email):
            raise _fail(InvalidRegisterRequestError, "邮箱格式不正确")
        if len(email) > 160:
            raise _fail(InvalidRegisterRequestError, "邮箱长度不能超过 160 个字符")
        if len(password) < 6:
            raise _fail(InvalidRegisterRequestError, "密码长度不能少于 6 位")
        if len(password) > 128:
            raise _fail(InvalidRegisterRequestError, "密码长度不能超过 128 位")

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            display_name=username,
            status="active",
        )
        try:
            # 查重与插入放在同一个事务里：SQLAlchemy 2.0 的 SELECT 会自动开启事务，
            # 不能再在事务外单独 begin()。
            async with self.session.begin():
                if await self.repository.exists_username_or_email(username, email):
                    raise UserExistsError
                self.repository.add(user)
                await self.session.flush()
        except IntegrityError:
            # 并发注册同名用户时由数据库唯一约束兜底
            raise UserExistsError from None

        logger.info("新用户注册成功", user_id=user.id, username=user.username)
        return await self._issue_session(user)

    # ------------------------------------------------------------------ 登录

    async def login(self, data: LoginRequest) -> tuple[AuthResponse, str]:
        identity = data.username.strip()
        password = data.password
        if not identity or not password:
            raise _fail(InvalidCredentialsError, "用户名/邮箱或密码不能为空")

        fail_key = LOGIN_FAIL_KEY.format(identity=identity.lower())
        failures = int(await self.redis.get(fail_key) or 0)
        if failures >= settings.auth.login_max_failures:
            ttl = await self.redis.ttl(fail_key)
            raise RateLimitedError(ttl if ttl and ttl > 0 else settings.auth.login_lock_seconds)

        user = await self.repository.find_by_username_or_email(identity)
        if user is None:
            # 用户不存在时也做一次等价的哈希校验，避免通过响应时间枚举用户名
            verify_dummy_password(password)
            await self._record_login_failure(fail_key)
            raise InvalidCredentialsError
        if not verify_password(password, user.password_hash):
            await self._record_login_failure(fail_key)
            raise InvalidCredentialsError

        if user.status != "active":
            raise InactiveUserError

        await self.redis.delete(fail_key)
        logger.info("用户登录成功", user_id=user.id, username=user.username)
        return await self._issue_session(user)

    async def _record_login_failure(self, fail_key: str) -> None:
        pipe = self.redis.pipeline()
        pipe.incr(fail_key)
        # 只在第一次失败时设置锁定窗口，窗口内累计失败次数
        pipe.expire(fail_key, settings.auth.login_lock_seconds, nx=True)
        await pipe.execute()

    # ------------------------------------------------------------------ 刷新

    async def refresh(self, refresh_token: str | None) -> tuple[AuthResponse, str]:
        if not refresh_token:
            raise InvalidRefreshTokenError

        payload = decode_token(refresh_token, "refresh")
        if payload is None:
            raise InvalidRefreshTokenError

        try:
            user_id = int(payload["sub"])
        except (TypeError, ValueError):
            raise InvalidRefreshTokenError from None
        jti = str(payload["jti"])

        # 先校验用户状态，避免为不存在 / 已停用的用户轮换令牌
        user = await self.repository.get(user_id)
        if user is None:
            raise UserNotFoundError
        if user.status != "active":
            await self._revoke_all(user_id)
            raise InactiveUserError

        raw = await self.redis.get(REFRESH_KEY.format(user_id=user_id, jti=jti))
        if raw is None:
            await self._on_invalid_jti(user_id, jti)
            raise InvalidRefreshTokenError

        state = json.loads(raw)
        if state.get("state") == "grace":
            # 宽限期内旧 jti 再次出现（多标签页并发刷新）：不算泄露。
            # 顺着 next 指针找到当前生效的 jti（只属于本会话链，不会串到其他标签页/设备），
            # 再按正常刷新继续轮换这个 jti。
            active_jti = await self._resolve_active_jti(user_id, state.get("next"))
            if active_jti is None:
                await self._on_invalid_jti(user_id, jti)
                raise InvalidRefreshTokenError
            new_refresh_token = await self._rotate(user_id, active_jti)
        else:
            new_refresh_token = await self._rotate(user_id, jti)

        access_token, _ = create_access_token(user.id)
        return (
            AuthResponse(
                access_token=access_token,
                user=UserResponse.model_validate(user),
            ),
            new_refresh_token,
        )

    # ------------------------------------------------------------------ 登出

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        payload = decode_token(refresh_token, "refresh")
        if payload is None:
            return
        try:
            user_id = int(payload["sub"])
        except (TypeError, ValueError):
            return
        jti = str(payload["jti"])
        raw = await self.redis.get(REFRESH_KEY.format(user_id=user_id, jti=jti))
        targets = {jti}
        if raw is not None:
            state = json.loads(raw)
            if state.get("state") == "grace":
                # 退出时拿的是宽限期内的旧 jti：把当前生效的 jti 也一起删掉
                active_jti = await self._resolve_active_jti(user_id, state.get("next"))
                if active_jti:
                    targets.add(active_jti)
        pipe = self.redis.pipeline()
        for target in targets:
            pipe.delete(REFRESH_KEY.format(user_id=user_id, jti=target))
            pipe.srem(REFRESH_SET_KEY.format(user_id=user_id), target)
        await pipe.execute()

    # ------------------------------------------------------------ Redis 内部操作

    async def _issue_session(self, user: User) -> tuple[AuthResponse, str]:
        access_token, _ = create_access_token(user.id)
        refresh_token, jti, _ = create_refresh_token(user.id)
        await self._store_active(user.id, jti)
        return (
            AuthResponse(
                access_token=access_token,
                user=UserResponse.model_validate(user),
            ),
            refresh_token,
        )

    async def _store_active(self, user_id: int, jti: str) -> None:
        ttl = _refresh_ttl_seconds()
        pipe = self.redis.pipeline()
        pipe.set(
            REFRESH_KEY.format(user_id=user_id, jti=jti),
            json.dumps({"state": "active"}),
            ex=ttl,
        )
        pipe.sadd(REFRESH_SET_KEY.format(user_id=user_id), jti)
        pipe.expire(
            REFRESH_SET_KEY.format(user_id=user_id),
            ttl + settings.auth.refresh_grace_seconds + 60,
        )
        await pipe.execute()

    async def _rotate(self, user_id: int, old_jti: str) -> str:
        """旧 jti 进入宽限期（记录它轮换到的新 jti），签发并登记新 jti。"""
        new_jti = str(uuid4())
        pipe = self.redis.pipeline()
        pipe.set(
            REFRESH_KEY.format(user_id=user_id, jti=old_jti),
            json.dumps({"state": "grace", "next": new_jti}),
            ex=settings.auth.refresh_grace_seconds,
        )
        # 泄露检测墓碑：宽限期过后旧 jti 再出现，就能识别为「已轮换令牌被重放」
        pipe.set(
            USED_KEY.format(jti=old_jti),
            str(user_id),
            ex=_refresh_ttl_seconds(),
        )
        await pipe.execute()

        refresh_token, _, _ = create_refresh_token(user_id, new_jti)
        await self._store_active(user_id, new_jti)
        return refresh_token

    async def _resolve_active_jti(self, user_id: int, jti: str | None) -> str | None:
        """顺着 grace 记录的 next 指针，找到当前处于 active 的 jti。"""
        current = jti
        seen: set[str] = set()
        for _ in range(8):
            if not current or current in seen:
                return None
            seen.add(current)
            raw = await self.redis.get(REFRESH_KEY.format(user_id=user_id, jti=current))
            if raw is None:
                return None
            state = json.loads(raw)
            if state.get("state") == "active":
                return current
            if state.get("state") == "grace":
                current = state.get("next")
                continue
            return None
        return None

    async def _on_invalid_jti(self, user_id: int, jti: str) -> None:
        """jti 不在白名单：如果它曾经被轮换（宽限期已过），说明令牌被重放，吊销该用户全部会话。"""
        if await self.redis.exists(USED_KEY.format(jti=jti)):
            logger.warning(
                "检测到已轮换的 refresh token 被重复使用，吊销该用户全部会话",
                user_id=user_id,
                jti=jti,
            )
            await self._revoke_all(user_id)

    async def _revoke_all(self, user_id: int) -> None:
        set_key = REFRESH_SET_KEY.format(user_id=user_id)
        jtis = await self.redis.smembers(set_key)
        pipe = self.redis.pipeline()
        for jti in jtis:
            pipe.delete(REFRESH_KEY.format(user_id=user_id, jti=jti))
        pipe.delete(set_key)
        await pipe.execute()
