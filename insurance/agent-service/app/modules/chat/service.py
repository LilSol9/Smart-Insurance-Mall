from collections.abc import AsyncIterator
from typing import Any

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream import CustomTransformer
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.guard import guard_input
from app.agents.message_utils import find_last_reply_message, is_guard_message
from app.agents.schemas import AdditionalInfo, InsuranceAgentContext
from app.core.logging import get_logger
from app.modules.chat.schema import ChatRequest
from app.modules.chat_threads.exceptions import ChatThreadNotFoundError
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.handoff.service import create_handoff_ticket

logger = get_logger(__name__)

# 输入护栏命中后写入工单的原因字段长度上限
_TICKET_REASON_MAX_LEN = 500


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def chat_stream(
        self,
        user_id: int,
        request: ChatRequest,
    ) -> AsyncIterator[ServerSentEvent]:
        # 1.校验会话是否属于当前用户
        thread = await self.repository.find_owned(
            request.thread_id,
            user_id,
        )
        if thread is None:
            raise ChatThreadNotFoundError

        # 2.入口护栏（第一道防线）：在调用 Agent 之前审核用户输入。
        #    命中 → 写入转人工工单、发送 handoff 事件后直接结束：
        #    不启动 graph、不写 checkpoint，拦截的消息不入库。
        #    resume 路径（Command(resume=...)）不经过 START，这里同样要审 decision 里的自由文本
        #    （例如 reject_reason）。
        guard_text = _extract_input_text(request)
        if guard_text:
            guard_result = await guard_input(guard_text)
            if guard_result.blocked:
                logger.warning(
                    "输入护栏命中，拦截消息并转人工",
                    user_id=user_id,
                    thread_id=str(request.thread_id),
                    category=guard_result.category,
                    reason=guard_result.reason,
                )
                try:
                    await create_handoff_ticket(
                        user_id=user_id,
                        thread_id=request.thread_id,
                        source="guard_input",
                        reason=(guard_result.reason or "")[:_TICKET_REASON_MAX_LEN] or None,
                    )
                except Exception:  # noqa: BLE001 - 工单写入失败不阻塞 handoff 事件
                    logger.exception("输入护栏命中后创建转人工工单失败")
                yield ServerSentEvent(
                    data={
                        "reason": guard_result.reason,
                        "category": guard_result.category,
                    },
                    event="handoff",
                )
                yield ServerSentEvent(data="[DONE]", event="done")
                return

        # 3.校验通过后，调用Agent

        # 3.1.准备Agent输入
        # 有 decision 说明是在回复上一次的 interrupt（人工确认结果）
        if request.decision is not None:
            _input = Command(resume=request.decision)
        else:
            _input = {"messages": [HumanMessage(content=request.message)]}
        config = {"configurable": {"thread_id": str(request.thread_id)}}

        # 3.2.使用v3协议获取异步事件流
        # context 会把当前登录用户的 id 传给 Agent 及其工具
        # （save_insurance_plan 需要它来记录方案归属），
        # 不传的话工具里的 runtime.context 会是 None
        # transformers 加入 CustomTransformer，才能捕获工具里写入的 custom 事件
        stream = await self.agent.astream_events(
            _input,
            config,
            version="v3",
            context=InsuranceAgentContext(user_id=user_id),
            transformers=[CustomTransformer],
        )

        # 3.3.遍历事件流：出口护栏采用全缓冲，这里不转发任何回答文本，
        #     只转发工具进度 / 进入审核状态；引用来源先暂存，审核通过后再下发。
        additional_info: AdditionalInfo = {}
        guard_check_sent = False
        graph_handoff: dict[str, Any] | None = None

        async for event in stream:
            method = event["method"]

            if method == "messages":
                # messages 事件的 data 是 (payload, metadata) 二元组，
                # metadata 里的 langgraph_node 标识产生该消息的节点
                payload, metadata = event["params"]["data"]
                node = (metadata or {}).get("langgraph_node")

                # 收到文本但尚未放行 → 通知前端进入「正在核查回复内容…」状态
                if not guard_check_sent and _has_text(payload):
                    if node == "route" and isinstance(payload, dict):
                        # 路由模型输出的 RouteResult 是内部决策，不是给用户的回复
                        continue
                    if node in ("input_guard", "output_guard"):
                        # 护栏节点的固定文案由流结束后的统一出口下发
                        continue
                    guard_check_sent = True
                    yield ServerSentEvent(data={"stage": "guard_check"}, event="progress")

            elif method == "custom":
                # 节点 / 工具通过 get_stream_writer() 写出的自定义事件：
                # additional_info（条款引用来源）/ progress（工具进度）/ handoff（图内输入护栏命中）
                data = event["params"]["data"]
                if not isinstance(data, dict):
                    continue
                kind = data.get("type")
                if kind == "additional_info":
                    additional_info = data.get("data", {}) or {}
                elif kind == "progress":
                    yield ServerSentEvent(
                        data={
                            "stage": data.get("stage", "tool_start"),
                            "tool": data.get("tool"),
                        },
                        event="progress",
                    )
                elif kind == "handoff":
                    graph_handoff = {
                        "reason": data.get("reason") or "",
                        "category": data.get("category") or "other",
                    }

        interrupts = await stream.interrupts()

        # 3.4.图内输入护栏（第二道保险）命中：与入口护栏一致，只发 handoff 事件
        if graph_handoff is not None:
            yield ServerSentEvent(data=graph_handoff, event="handoff")
            yield ServerSentEvent(data="[DONE]", event="done")
            return

        # 3.5.本轮停在 interrupt（例如保存方案前的人工确认）：
        #     output_guard 尚未执行，也没有新的可展示回复，只下发中断信息
        if interrupts:
            for item in interrupts:
                yield ServerSentEvent(data=item.value, event="interrupt")
            yield ServerSentEvent(data="[DONE]", event="done")
            return

        # 3.6.流结束：output_guard 已审核本轮回复（不通过时已被替换为合规兜底话术），
        #     从最终状态取回复文本，一次性整段推给前端
        snapshot = await self.agent.aget_state(config)
        messages = (snapshot.values or {}).get("messages", [])
        reply = find_last_reply_message(messages)
        reply_text = reply.text if reply is not None else ""
        if reply_text:
            yield ServerSentEvent(data=reply_text, event="message")

        # 3.7.引用来源：只有正常业务回复才附带并写回 State
        #     （被护栏替换的兜底话术没有引用；刷新页面后历史接口还能恢复引用）
        if additional_info and reply is not None and not is_guard_message(reply):
            yield ServerSentEvent(data=additional_info, event="additional_info")
            await self.agent.aupdate_state(
                config,
                {"additional_info": {reply.id: additional_info}},
            )

        # 3.8.返回结束标识
        yield ServerSentEvent(data="[DONE]", event="done")


def _extract_input_text(request: ChatRequest) -> str:
    """取本次请求中需要过输入护栏的文本。

    - 新消息路径：用户输入的 message；
    - resume 路径（Command(resume=...)）：decision 里的自由文本，例如 reject_reason。
      action 等枚举字段不审核。
    """
    if request.decision is None:
        return (request.message or "").strip()
    return _collect_free_text(request.decision)


def _collect_free_text(value: object) -> str:
    """递归收集 decision 中的自由文本，跳过 action 等枚举字段。"""
    parts: list[str] = []

    def walk(node: object, key: str | None = None) -> None:
        if isinstance(node, str):
            text = node.strip()
            if key == "action" or text in ("approve", "reject"):
                return
            if text:
                parts.append(text)
        elif isinstance(node, dict):
            for child_key, child in node.items():
                if child_key == "action":
                    continue
                walk(child, str(child_key))
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)

    walk(value)
    return "\n".join(parts)


def _has_text(payload: object) -> bool:
    """判断 messages 事件里是否带有模型输出的文本内容（不关心具体文字）。"""
    if isinstance(payload, AIMessage):
        return bool(payload.text)

    if isinstance(payload, dict):
        if payload.get("event") == "content-block-delta":
            delta = payload.get("delta") or {}
            return delta.get("type") == "text-delta" and bool(delta.get("text"))
        delta = payload.get("delta")
        if isinstance(delta, dict):
            return bool(delta.get("text"))
    return False
