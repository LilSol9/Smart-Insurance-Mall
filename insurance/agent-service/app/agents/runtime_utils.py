from uuid import UUID

from langchain_core.runnables import RunnableConfig


def get_thread_id(config: RunnableConfig | None) -> UUID | None:
    """从运行配置中解析当前会话 ID（configurable.thread_id）。

    子图（claim / recommendation_plan）与主图共享同一个 configurable.thread_id，
    因此 Graph 节点与工具都可以用它定位当前会话。
    """
    configurable = (config or {}).get("configurable") or {}
    raw = configurable.get("thread_id")
    if not raw:
        return None
    try:
        return UUID(str(raw))
    except (ValueError, AttributeError, TypeError):
        return None


def get_user_id(context: object | None) -> int | None:
    """从运行时上下文读取当前登录用户 ID。"""
    if context is None:
        return None
    user_id = getattr(context, "user_id", None)
    if user_id is None and isinstance(context, dict):
        user_id = context.get("user_id")
    return int(user_id) if user_id is not None else None
