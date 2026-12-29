from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command

from app.agents.chitchat import init_chitchat_agent
from app.agents.claim import init_claim_agent
from app.agents.fallback import fallback_node
from app.agents.guard import (
    OUTPUT_BLOCKED_FALLBACK,
    collect_valid_refs,
    guard_input,
    guard_output,
)
from app.agents.human_handoff import human_handoff_node
from app.agents.insurance_advisor import init_insurance_advisor
from app.agents.message_utils import (
    find_last_reply_message,
    find_previous_ai_message,
    is_guard_message,
)
from app.agents.runtime_utils import get_thread_id, get_user_id
from app.agents.schemas import InsuranceAgentContext, InsuranceAgentState
from app.core.logging import get_logger
from app.modules.handoff.service import create_handoff_ticket

from .intent_router import intent_router

logger = get_logger(__name__)

# 一、定义节点


# 1.输入护栏节点（第二道保险）
# 第一道防线在 ChatService 调用 Agent 之前：命中则直接 handoff（写工单、发 handoff 事件），
# 不启动 graph、不写 checkpoint，拦截消息不入库。
# 这里的节点只跑确定性规则（不调用 LLM），防止绕过 ChatService 直接调用 graph 的入口；
# 命中后同样转人工：先以 guard_input 来源写入工单（human_handoff 节点会复用这张 pending 工单），
# 并向 ChatService 发出 handoff 自定义事件。
async def input_guard_node(
    state: InsuranceAgentState,
    runtime: Runtime[InsuranceAgentContext],
    config: RunnableConfig,
) -> Command[Literal["route", "human_handoff"]]:
    last_human = next(
        (message for message in reversed(state["messages"]) if isinstance(message, HumanMessage)),
        None,
    )
    result = await guard_input(last_human.text if last_human else "", use_llm=False)
    if not result.blocked:
        return Command(goto="route")

    logger.warning("输入护栏节点命中，转人工", category=result.category, reason=result.reason)
    payload = {"reason": result.reason, "category": result.category}
    try:
        writer = get_stream_writer()
        writer({"type": "handoff", **payload})
    except Exception:  # noqa: BLE001 - 非流式上下文（脚本直接调用 graph）没有 writer
        pass

    # 先按 guard_input 来源写入工单（幂等），human_handoff 节点会复用已有 pending 工单，
    # 这样工单来源准确，也不会把被拦截的原文写进工单原因。
    user_id = get_user_id(runtime.context)
    thread_id = get_thread_id(config)
    if user_id is not None and thread_id is not None:
        try:
            await create_handoff_ticket(
                user_id=user_id,
                thread_id=thread_id,
                source="guard_input",
                reason=(result.reason or "")[:500] or None,
            )
        except Exception:  # noqa: BLE001 - 工单写入失败时仍转人工节点兜底
            logger.exception("图内输入护栏命中后创建转人工工单失败")
    return Command(goto="human_handoff")


# 2.路由节点
async def route_node(
    state: InsuranceAgentState,
) -> Command[str]:
    """意图识别节点"""
    # 1.获取active_workflow，也就是上一轮会话的工作流
    previous_workflow = state.get("active_workflow", "")
    # 2.获取上轮AI消息（跳过护栏消息）
    previous_ai_message = find_previous_ai_message(state["messages"])
    # 3.拼接上下文
    context = f"上轮对话工作流:{previous_workflow}\n上轮对话AI回复:{previous_ai_message}"
    # 4.意图识别
    result = await intent_router.route(state["messages"][-1].content, context)

    # 4.1.返回str，说明是寒暄，直接返回固定回复，走出口护栏后结束
    if isinstance(result, str):
        return Command(
            update={
                "messages": [AIMessage(content=result)],
                "previous_workflow": previous_workflow,
                "active_workflow": "chitchat",
            },
            goto="output_guard",
        )

    # 4.2.返回RouteResult，记录上轮工作流、本轮工作流
    return Command(
        update={
            "previous_workflow": previous_workflow,
            "active_workflow": result.intent,
        },
        goto=result.intent,
    )


# 3.出口护栏节点：所有业务分支汇合到这里再结束
async def output_guard_node(state: InsuranceAgentState) -> dict:
    """审核本轮最终回复：合规话术、违法内容、医疗/法律建议、[ref-xxx] 引用核验、LLM 合规判定。

    - 通过：不改动状态，最后一条 AI 回复就是业务回复，由 ChatService 放行；
    - 不通过：删除这条回复并替换为合规兜底话术（标记为 guard 消息），被拦截文本
      不保留在历史里；兜底话术由 ChatService 按普通文本一次性发给用户，不转人工。
    """
    messages = state["messages"]
    reply = find_last_reply_message(messages)
    if reply is None or is_guard_message(reply):
        return {}

    valid_refs = collect_valid_refs(messages)
    result = await guard_output(reply.text, valid_refs)
    if not result.blocked:
        return {}

    logger.warning("输出护栏命中，替换为合规兜底话术", category=result.category, reason=result.reason)
    return {
        "messages": [
            RemoveMessage(id=reply.id),
            AIMessage(
                content=OUTPUT_BLOCKED_FALLBACK,
                additional_kwargs={
                    "guard": True,
                    "guard_stage": "output",
                    "guard_result": result.model_dump(),
                },
            ),
        ]
    }


# 二、定义主Graph
def init_insurance_orchestrator(
    checkpointer: AsyncPostgresSaver,
):
    """初始化保险顾问主Graph

    结构：START → input_guard → route → 业务分支 → output_guard → END
    （resume 路径从 interrupt 处恢复，不经过 input_guard；输入审核已在 ChatService 完成）
    """

    builder = StateGraph(
        InsuranceAgentState,
        context_schema=InsuranceAgentContext,
    )
    builder.add_node("input_guard", input_guard_node)
    builder.add_node("route", route_node)
    builder.add_node("chitchat", init_chitchat_agent())
    builder.add_node("recommendation_plan", init_insurance_advisor())
    builder.add_node("claim", init_claim_agent())
    builder.add_node("human_handoff", human_handoff_node)
    builder.add_node("fallback", fallback_node)
    builder.add_node("output_guard", output_guard_node)

    builder.add_edge(START, "input_guard")
    # input_guard 通过 Command 决定去 route 还是转人工（转人工后同样经 output_guard 收口）
    builder.add_edge("chitchat", "output_guard")
    builder.add_edge("recommendation_plan", "output_guard")
    builder.add_edge("claim", "output_guard")
    builder.add_edge("human_handoff", "output_guard")
    builder.add_edge("fallback", "output_guard")
    builder.add_edge("output_guard", END)

    return builder.compile(checkpointer=checkpointer)
