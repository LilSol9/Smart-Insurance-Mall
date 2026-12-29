"""为已建好的数据库重置/创建 demo 用户（幂等）。

初始化 SQL 里的 demo 用户 password_hash 曾是占位字符串，无法登录；
本脚本写入真实的 argon2id 哈希。

用法：
    .venv/Scripts/python.exe scripts/seed_demo_user.py
    .venv/Scripts/python.exe scripts/seed_demo_user.py --password 你的密码
"""

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import text

from app.core.logging import configure_logging
from app.core.security import hash_password
from app.infra.database import close_database, engine


async def seed(username: str, email: str, password: str, display_name: str) -> None:
    password_hash = hash_password(password)
    async with engine.begin() as conn:
        existing = (
            await conn.execute(
                text("SELECT id FROM users WHERE username = :username"),
                {"username": username},
            )
        ).first()
        if existing is None:
            await conn.execute(
                text(
                    "INSERT INTO users (username, email, password_hash, display_name, status) "
                    "VALUES (:username, :email, :password_hash, :display_name, 'active')"
                ),
                {
                    "username": username,
                    "email": email,
                    "password_hash": password_hash,
                    "display_name": display_name,
                },
            )
            action = "已创建"
        else:
            await conn.execute(
                text(
                    "UPDATE users SET password_hash = :password_hash, status = 'active' "
                    "WHERE username = :username"
                ),
                {"password_hash": password_hash, "username": username},
            )
            action = "已重置密码"
    print(f"{action} demo 用户：username={username}, password={password}")


def main() -> None:
    parser = argparse.ArgumentParser(description="重置 demo 用户密码")
    parser.add_argument("--username", default="demo")
    parser.add_argument("--email", default="demo@example.com")
    parser.add_argument("--password", default="demo123456")
    parser.add_argument("--display-name", default="演示用户")
    args = parser.parse_args()

    configure_logging("WARNING")
    asyncio.run(_run(args))


async def _run(args: argparse.Namespace) -> None:
    try:
        await seed(args.username, args.email, args.password, args.display_name)
    finally:
        await close_database()


if __name__ == "__main__":
    main()
