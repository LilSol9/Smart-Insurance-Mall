"""Auth 接口端到端自测（真实 PostgreSQL + 内存版 Redis 替身）。

运行：
    .venv/Scripts/python.exe tests/test_auth_flow.py

覆盖：
- /api/v1/auth/register|login|refresh|logout 的成功与错误码
- argon2 密码哈希、access 30 分钟、refresh 7 天 + httpOnly cookie
- Redis jti 白名单、refresh 轮换、10 秒宽限期、超期重放吊销全部会话、多会话隔离
- 登录失败 5 次锁定并返回 429 + Retry-After
- Bearer 鉴权依赖（缺少/无效 access token -> 401）
"""

from __future__ import annotations

import json
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.common.user import User  # noqa: E402
from app.core.exceptions import ApplicationError  # noqa: E402
from app.core.security import decode_token  # noqa: E402
from app.infra.database import engine  # noqa: E402
from app.modules.auth import service as auth_service_module  # noqa: E402
from app.modules.auth.dependencies import get_current_user  # noqa: E402
from app.modules.auth.router import router as auth_router  # noqa: E402


# --------------------------------------------------------------------------- #
# 内存版 Redis 替身：只实现 auth 模块用到的命令，时间可手动推进
# --------------------------------------------------------------------------- #
class FakeRedis:
    def __init__(self) -> None:
        self.now = 1000.0
        self.store: dict[str, tuple[str, float | None]] = {}
        self.sets: dict[str, set[str]] = {}

    def advance(self, seconds: float) -> None:
        self.now += seconds

    # ---- helpers ----
    def _live(self, key: str) -> tuple[str, float | None] | None:
        item = self.store.get(key)
        if item is None:
            return None
        _, expires_at = item
        if expires_at is not None and expires_at <= self.now:
            self.store.pop(key, None)
            return None
        return item

    # ---- commands ----
    async def get(self, key: str) -> str | None:
        item = self._live(key)
        return item[0] if item else None

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = (str(value), self.now + ex if ex else None)
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if self.store.pop(key, None) is not None:
                removed += 1
            self.sets.pop(key, None)
        return removed

    async def exists(self, key: str) -> int:
        return 1 if self._live(key) is not None else 0

    async def incr(self, key: str) -> int:
        item = self._live(key)
        value = int(item[0]) + 1 if item else 1
        expires_at = item[1] if item else None
        self.store[key] = (str(value), expires_at)
        return value

    async def expire(self, key: str, seconds: int, nx: bool = False) -> bool:
        item = self._live(key)
        if item is None:
            return False
        if nx and item[1] is not None:
            return False
        self.store[key] = (item[0], self.now + seconds)
        return True

    async def ttl(self, key: str) -> int:
        item = self._live(key)
        if item is None:
            return -2
        if item[1] is None:
            return -1
        return max(int(item[1] - self.now), 0)

    async def sadd(self, key: str, *values: str) -> int:
        bucket = self.sets.setdefault(key, set())
        before = len(bucket)
        bucket.update(values)
        return len(bucket) - before

    async def srem(self, key: str, *values: str) -> int:
        bucket = self.sets.get(key, set())
        before = len(bucket)
        bucket.difference_update(values)
        return before - len(bucket)

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))

    def pipeline(self) -> "FakePipeline":
        return FakePipeline(self)


class FakePipeline:
    def __init__(self, redis: FakeRedis) -> None:
        self.redis = redis
        self.ops: list[tuple[str, tuple, dict]] = []

    def __getattr__(self, name: str):
        def op(*args, **kwargs):
            self.ops.append((name, args, kwargs))
            return self

        return op

    async def execute(self) -> list:
        results = []
        for name, args, kwargs in self.ops:
            results.append(await getattr(self.redis, name)(*args, **kwargs))
        self.ops.clear()
        return results


# --------------------------------------------------------------------------- #
# 测试用最小 FastAPI 应用：只挂载 auth 路由 + 统一异常处理 + 一个 Bearer 探针
# --------------------------------------------------------------------------- #
def build_app() -> FastAPI:
    app = FastAPI()

    @app.exception_handler(ApplicationError)
    def handle_exception(request: Request, exc: ApplicationError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
            headers=exc.headers,
        )

    @app.get("/_whoami")
    async def whoami(user: User = Depends(get_current_user)):
        return {"user_id": user.id}

    app.include_router(auth_router)
    return app


PREFIX = f"authtest_{uuid.uuid4().hex[:8]}"
PASSWORD = "Passw0rd!123"


class AuthFlowTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.fake_redis = FakeRedis()
        self._original_redis = auth_service_module.redis_client
        auth_service_module.redis_client = self.fake_redis  # type: ignore[assignment]
        self.app = build_app()
        self.transport = httpx.ASGITransport(app=self.app)
        self.client = httpx.AsyncClient(transport=self.transport, base_url="http://test")
        self.created_usernames: list[str] = []

    async def asyncTearDown(self) -> None:
        await self.client.aclose()
        auth_service_module.redis_client = self._original_redis
        async with engine.begin() as conn:
            for username in self.created_usernames:
                await conn.execute(
                    text("DELETE FROM users WHERE username LIKE :pattern"),
                    {"pattern": f"{username}%"},
                )
        # 每个用例都有独立事件循环，释放连接池避免连接跨 loop 复用
        await engine.dispose()

    # ---- helpers ----
    def name(self, suffix: str) -> str:
        value = f"{PREFIX}_{suffix}"
        self.created_usernames.append(value)
        return value

    async def register(self, suffix: str, password: str = PASSWORD):
        username = self.name(suffix)
        resp = await self.client.post(
            "/api/v1/auth/register",
            json={"username": username, "email": f"{username}@example.com", "password": password},
        )
        return username, resp

    def assert_auth_payload(self, body: dict, username: str) -> None:
        self.assertEqual(body["token_type"], "Bearer")
        self.assertTrue(body["access_token"])
        self.assertEqual(body["user"]["username"], username)
        self.assertEqual(body["user"]["email"], f"{username}@example.com")
        self.assertEqual(body["user"]["display_name"], username)

    async def user_id_of(self, username: str) -> int:
        async with engine.connect() as conn:
            value = await conn.scalar(
                text("SELECT id FROM users WHERE username = :name"), {"name": username}
            )
        return int(value)

    # ------------------------------------------------------------------ 注册
    async def test_register_validation_and_errors(self) -> None:
        for payload in (
            {"username": "", "email": "a@b.com", "password": "123456"},
            {"username": "   ", "email": "a@b.com", "password": "123456"},
            {"username": self.name("badmail"), "email": "not-an-email", "password": "123456"},
            {"username": self.name("short"), "email": "a@b.com", "password": "12345"},
            {},
        ):
            resp = await self.client.post("/api/v1/auth/register", json=payload)
            self.assertEqual(resp.status_code, 400, payload)
            self.assertEqual(resp.json()["code"], "INVALID_REGISTER_REQUEST")

        username, resp = await self.register("ok")
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assert_auth_payload(resp.json(), username)

        # 用户名重复 / 邮箱重复 -> 409 USER_EXISTS
        dup_name = await self.client.post(
            "/api/v1/auth/register",
            json={"username": username, "email": f"other_{username}@example.com", "password": PASSWORD},
        )
        self.assertEqual(dup_name.status_code, 409)
        self.assertEqual(dup_name.json()["code"], "USER_EXISTS")

        dup_email = await self.client.post(
            "/api/v1/auth/register",
            json={"username": self.name("dup"), "email": f"{username}@example.com", "password": PASSWORD},
        )
        self.assertEqual(dup_email.status_code, 409)
        self.assertEqual(dup_email.json()["code"], "USER_EXISTS")

    async def test_register_hashes_with_argon2_and_issues_double_token(self) -> None:
        username, resp = await self.register("tok")
        self.assertEqual(resp.status_code, 200, resp.text)
        token = resp.json()["access_token"]

        self.assertEqual(resp.headers["set-cookie"].count("refresh_token="), 1)
        cookie_header = resp.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie_header)
        self.assertIn("samesite=lax", cookie_header)
        self.assertIn("path=/api/v1/auth", cookie_header)
        self.assertIn("max-age=604800", cookie_header)  # 7 天

        # access token：30 分钟
        payload = decode_token(token, "access")
        self.assertIsNotNone(payload)
        self.assertEqual(payload["exp"] - payload["iat"], 30 * 60)
        self.assertIsNone(decode_token(token, "refresh"))

        # refresh token：7 天，jti 写入 Redis 白名单
        refresh_token = resp.cookies.get("refresh_token")
        refresh_payload = decode_token(refresh_token, "refresh")
        self.assertIsNotNone(refresh_payload)
        self.assertEqual(refresh_payload["exp"] - refresh_payload["iat"], 7 * 24 * 3600)
        user_id = await self.user_id_of(username)
        self.assertEqual(int(refresh_payload["sub"]), user_id)
        key = f"auth:refresh:{user_id}:{refresh_payload['jti']}"
        state = json.loads(await self.fake_redis.get(key))
        self.assertEqual(state["state"], "active")
        self.assertAlmostEqual(await self.fake_redis.ttl(key), 7 * 24 * 3600, delta=2)

        # 数据库里存的是 argon2 哈希
        async with engine.connect() as conn:
            password_hash = await conn.scalar(
                text("SELECT password_hash FROM users WHERE username = :name"), {"name": username}
            )
        self.assertTrue(password_hash.startswith("$argon2"))

    # ------------------------------------------------------------------ 登录
    async def test_login_success_and_failures(self) -> None:
        username, _ = await self.register("login")

        # 用户名登录
        resp = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assert_auth_payload(resp.json(), username)
        self.assertIn("refresh_token=", resp.headers.get("set-cookie", ""))

        # 邮箱登录
        resp = await self.client.post(
            "/api/v1/auth/login",
            json={"username": f"{username}@example.com", "password": PASSWORD},
        )
        self.assertEqual(resp.status_code, 200, resp.text)

        # 错误密码 / 不存在的用户 / 空字段 -> 400 INVALID_CREDENTIALS
        for payload in (
            {"username": username, "password": "wrong-password"},
            {"username": f"missing_{username}", "password": PASSWORD},
            {"username": "", "password": ""},
            {"username": username, "password": ""},
        ):
            bad = await self.client.post("/api/v1/auth/login", json=payload)
            self.assertEqual(bad.status_code, 400, payload)
            self.assertEqual(bad.json()["code"], "INVALID_CREDENTIALS")

    async def test_login_rate_limit_after_five_failures(self) -> None:
        username, _ = await self.register("ratelimit")
        fail_key = f"auth:login:fail:{username.lower()}"

        for i in range(5):
            resp = await self.client.post(
                "/api/v1/auth/login", json={"username": username, "password": "wrong"}
            )
            self.assertEqual(resp.status_code, 400, f"第 {i + 1} 次失败: {resp.text}")
            self.assertEqual(resp.json()["code"], "INVALID_CREDENTIALS")

        # 第 6 次（超限）-> 429 RATE_LIMITED，即使密码正确也是 429
        limited = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.json()["code"], "RATE_LIMITED")
        self.assertTrue(limited.json()["message"])
        retry_after = int(limited.headers["retry-after"])
        self.assertGreater(retry_after, 0)
        self.assertLessEqual(retry_after, 900)

        # 锁定期间再次尝试依旧 429
        again = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        self.assertEqual(again.status_code, 429)

        # 锁定期过后恢复
        self.fake_redis.advance(901)
        self.assertFalse(await self.fake_redis.exists(fail_key))
        ok = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        self.assertEqual(ok.status_code, 200, ok.text)

    async def test_login_success_resets_failure_counter(self) -> None:
        username, _ = await self.register("reset")
        for _ in range(4):
            await self.client.post("/api/v1/auth/login", json={"username": username, "password": "wrong"})
        ok = await self.client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertFalse(await self.fake_redis.exists(f"auth:login:fail:{username.lower()}"))
        # 计数已清零：再错一次仍然是 400 而不是 429
        resp = await self.client.post("/api/v1/auth/login", json={"username": username, "password": "wrong"})
        self.assertEqual(resp.status_code, 400)

    # ------------------------------------------------------------------ 刷新
    async def test_refresh_rotation_and_grace_period(self) -> None:
        username, reg = await self.register("refresh")
        r1 = reg.cookies.get("refresh_token")
        jti1 = decode_token(r1, "refresh")["jti"]
        user_id = await self.user_id_of(username)

        # 正常刷新：轮换
        resp = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r1}"}
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assert_auth_payload(resp.json(), username)
        r2 = resp.cookies.get("refresh_token")
        self.assertNotEqual(r1, r2)
        jti2 = decode_token(r2, "refresh")["jti"]
        self.assertNotEqual(jti1, jti2)

        # 旧 jti 进入 grace 状态，TTL = 10 秒；新 jti 为 active
        old_state = json.loads(await self.fake_redis.get(f"auth:refresh:{user_id}:{jti1}"))
        self.assertEqual(old_state["state"], "grace")
        self.assertEqual(old_state["next"], jti2)
        self.assertEqual(await self.fake_redis.ttl(f"auth:refresh:{user_id}:{jti1}"), 10)
        new_state = json.loads(await self.fake_redis.get(f"auth:refresh:{user_id}:{jti2}"))
        self.assertEqual(new_state["state"], "active")

        # 宽限期（10 秒）内重复使用旧 token：不算泄露，按正常刷新继续轮换
        self.fake_redis.advance(3)
        grace_resp = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r1}"}
        )
        self.assertEqual(grace_resp.status_code, 200, grace_resp.text)
        r3 = grace_resp.cookies.get("refresh_token")
        jti3 = decode_token(r3, "refresh")["jti"]
        self.assertNotIn(jti3, {jti1, jti2})
        # 轮换的是当前生效的 jti（jti2 进入 grace -> next=jti3）
        state2 = json.loads(await self.fake_redis.get(f"auth:refresh:{user_id}:{jti2}"))
        self.assertEqual(state2, {"state": "grace", "next": jti3})
        self.assertEqual(
            json.loads(await self.fake_redis.get(f"auth:refresh:{user_id}:{jti3}"))["state"], "active"
        )
        # 最新 token 可用
        resp = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r3}"}
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        r4 = resp.cookies.get("refresh_token")
        jti4 = decode_token(r4, "refresh")["jti"]

        # 超过宽限期后重放最初的 r1：视为泄露，吊销该用户全部 refresh token
        self.fake_redis.advance(11)
        replay = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r1}"}
        )
        self.assertEqual(replay.status_code, 401)
        self.assertEqual(replay.json()["code"], "INVALID_REFRESH_TOKEN")

        # 最新的 r4 也被吊销
        revoked = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r4}"}
        )
        self.assertEqual(revoked.status_code, 401)
        self.assertFalse(await self.fake_redis.exists(f"auth:refresh:{user_id}:{jti4}"))

    async def test_refresh_grace_stays_within_its_own_session(self) -> None:
        """多会话（多设备）时，宽限期命中只能沿着本会话的 next 链走，不能串到别的会话。"""
        username, reg = await self.register("multisession")
        a1 = reg.cookies.get("refresh_token")
        login_b = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        b1 = login_b.cookies.get("refresh_token")
        jti_b1 = decode_token(b1, "refresh")["jti"]

        # 会话 A 先正常轮换出 A2
        rot = await self.client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={a1}"})
        self.assertEqual(rot.status_code, 200)
        a2 = rot.cookies.get("refresh_token")
        jti_a2 = decode_token(a2, "refresh")["jti"]

        # 宽限期内用 A1 再次刷新：新 token 必须来自 A 的链（A2 的后继），不能是 B 的 token
        grace = await self.client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={a1}"})
        self.assertEqual(grace.status_code, 200, grace.text)
        a3 = grace.cookies.get("refresh_token")
        jti_a3 = decode_token(a3, "refresh")["jti"]
        self.assertNotIn(jti_a3, {jti_a2, jti_b1})
        user_id = await self.user_id_of(username)
        # B 的会话不受影响
        self.assertEqual(
            json.loads(await self.fake_redis.get(f"auth:refresh:{user_id}:{jti_b1}"))["state"], "active"
        )
        resp_b = await self.client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={b1}"})
        self.assertEqual(resp_b.status_code, 200, resp_b.text)

    async def test_refresh_invalid_cases(self) -> None:
        no_cookie = await self.client.post("/api/v1/auth/refresh")
        self.assertEqual(no_cookie.status_code, 401)
        self.assertEqual(no_cookie.json()["code"], "INVALID_REFRESH_TOKEN")

        garbage = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": "refresh_token=not-a-jwt"}
        )
        self.assertEqual(garbage.status_code, 401)
        self.assertEqual(garbage.json()["code"], "INVALID_REFRESH_TOKEN")

        # 用 access token 冒充 refresh token
        _, reg = await self.register("wrongtype")
        access = reg.json()["access_token"]
        wrong = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={access}"}
        )
        self.assertEqual(wrong.status_code, 401)

    # ------------------------------------------------------------------ 登出
    async def test_logout_revokes_refresh_token_and_clears_cookie(self) -> None:
        _, reg = await self.register("logout")
        r1 = reg.cookies.get("refresh_token")
        resp = await self.client.post(
            "/api/v1/auth/logout", headers={"Cookie": f"refresh_token={r1}"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"ok": True})
        set_cookie = resp.headers.get("set-cookie", "")
        self.assertIn("refresh_token=", set_cookie)
        self.assertIn("max-age=0", set_cookie.lower())

        after = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={r1}"}
        )
        self.assertEqual(after.status_code, 401)

        # 没有 cookie / 无效 cookie 也返回 ok
        self.assertEqual((await self.client.post("/api/v1/auth/logout")).json(), {"ok": True})

    # ------------------------------------------------------------------ 用户状态
    async def test_inactive_user(self) -> None:
        username, reg = await self.register("inactive")
        refresh_token = reg.cookies.get("refresh_token")
        async with engine.begin() as conn:
            await conn.execute(
                text("UPDATE users SET status = 'disabled' WHERE username = :name"),
                {"name": username},
            )

        login = await self.client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        self.assertEqual(login.status_code, 400)
        self.assertEqual(login.json()["code"], "INACTIVE_USER")

        refresh = await self.client.post(
            "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={refresh_token}"}
        )
        self.assertEqual(refresh.status_code, 400)
        self.assertEqual(refresh.json()["code"], "INACTIVE_USER")

        # 停用用户访问业务接口返回 400 INACTIVE_USER
        whoami = await self.client.get(
            "/_whoami", headers={"Authorization": f"Bearer {reg.json()['access_token']}"}
        )
        self.assertEqual(whoami.status_code, 400)
        self.assertEqual(whoami.json()["code"], "INACTIVE_USER")

    # ------------------------------------------------------------------ 鉴权依赖
    async def test_bearer_authentication_dependency(self) -> None:
        username, reg = await self.register("bearer")
        user_id = await self.user_id_of(username)
        access = reg.json()["access_token"]

        ok = await self.client.get("/_whoami", headers={"Authorization": f"Bearer {access}"})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json(), {"user_id": user_id})

        missing = await self.client.get("/_whoami")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing.json()["code"], "INVALID_ACCESS_TOKEN")

        # 旧的 x-user-id 头不再被接受
        legacy = await self.client.get("/_whoami", headers={"x-user-id": str(user_id)})
        self.assertEqual(legacy.status_code, 401)

        bad = await self.client.get("/_whoami", headers={"Authorization": "Bearer bad.token.here"})
        self.assertEqual(bad.status_code, 401)

        # refresh token 不能当 access token 用
        refresh_token = reg.cookies.get("refresh_token")
        wrong = await self.client.get(
            "/_whoami", headers={"Authorization": f"Bearer {refresh_token}"}
        )
        self.assertEqual(wrong.status_code, 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
