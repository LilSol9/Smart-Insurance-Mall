"""密码哈希（argon2）与 JWT 签发 / 校验。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Literal
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

_password_hasher = PasswordHash.recommended()

TokenType = Literal["access", "refresh"]


def hash_password(password: str) -> str:
    """使用 argon2id 生成密码哈希。"""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """校验明文密码与哈希。

    历史 demo 数据的 password_hash 可能是占位字符串（不是合法的 argon2 哈希），
    校验直接视为不匹配，而不是抛异常。
    """
    try:
        return _password_hasher.verify(password, password_hash)
    except Exception:  # noqa: BLE001 - 非法哈希格式一律按不匹配处理
        return False


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    """用于「用户不存在」分支的占位哈希（惰性计算一次）。"""
    return _password_hasher.hash("timing-attack-mitigation-dummy-password")


def verify_dummy_password(password: str) -> None:
    """用户不存在时也做一次等价的哈希校验，避免通过响应时间枚举用户名。"""
    verify_password(password, _dummy_password_hash())


def create_access_token(user_id: int) -> tuple[str, timedelta]:
    """签发 access token（短期，只验签不查 Redis）。"""
    expires_in = timedelta(minutes=settings.auth.access_token_expire_minutes)
    token = _sign(user_id, "access", expires_in, jti=str(uuid4()))
    return token, expires_in


def create_refresh_token(user_id: int, jti: str | None = None) -> tuple[str, str, timedelta]:
    """签发 refresh token，返回 (token, jti, 有效期)。jti 需要写入 Redis 白名单。"""
    expires_in = timedelta(days=settings.auth.refresh_token_expire_days)
    refresh_jti = jti or str(uuid4())
    token = _sign(user_id, "refresh", expires_in, jti=refresh_jti)
    return token, refresh_jti, expires_in


def _sign(user_id: int, token_type: TokenType, expires_in: timedelta, jti: str) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_in).timestamp()),
    }
    return jwt.encode(payload, settings.auth.secret_key, algorithm=settings.auth.algorithm)


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any] | None:
    """校验签名、有效期与 token 类型，失败返回 None。"""
    try:
        payload = jwt.decode(
            token,
            settings.auth.secret_key,
            algorithms=[settings.auth.algorithm],
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    if not payload.get("sub") or not payload.get("jti"):
        return None
    return payload
