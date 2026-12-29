"""Redis 客户端。

Redis 在系统中的职责只有登录相关两件事：

1. refresh token 的 jti 白名单（含轮换宽限期、泄露吊销）；
2. 登录失败限流计数。

其余模块（知识库任务去重、缓存等）不使用 Redis：
去重由 PostgreSQL 的唯一部分索引 + RabbitMQ 队列保证。
"""

from redis.asyncio import Redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

redis_client: Redis = Redis.from_url(
    settings.redis.url,
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5,
)


async def init_redis() -> None:
    """启动时检查 Redis 连接。"""
    await redis_client.ping()
    logger.info("Redis 连接初始化成功~✅️")


async def close_redis() -> None:
    """关闭 Redis 连接池。"""
    await redis_client.aclose()
    logger.info("Redis 连接已关闭")
