"""从消息列表中定位"本轮可展示的 AI 回复"。"""

from __future__ import annotations

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage


def is_guard_message(message: BaseMessage) -> bool:
    """判断一条消息是否是安全护栏生成的（拒答 / 兜底话术）。"""
    kwargs = getattr(message, "additional_kwargs", None) or {}
    return bool(kwargs.get("guard"))


def find_previous_ai_message(messages: list[BaseMessage]) -> str:
    """查找本轮用户消息之前最近一条可展示的 AI 回复（跳过工具调用消息和护栏消息）。"""

    for message in reversed(messages[:-1]):
        if not isinstance(message, AIMessage):
            continue
        # 跳过工具消息
        if message.tool_calls:
            continue
        # 护栏生成的拒答/兜底不进入路由上下文
        if is_guard_message(message):
            continue
        if message.text:
            return message.text
    return ""


def find_last_reply_message(messages: list[BaseMessage]) -> AIMessage | None:
    """查找本轮（最近一条 HumanMessage 之后）最后一条可展示的 AI 回复。

    找不到说明本轮没有面向用户展示的文本（例如停在工具调用 / interrupt 中断）。
    """
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return None
        if isinstance(message, AIMessage) and not message.tool_calls and message.text:
            return message
    return None
