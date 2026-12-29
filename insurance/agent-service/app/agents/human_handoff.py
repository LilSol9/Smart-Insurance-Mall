"""人工服务节点：写入 handoff_tickets 工单表并返回受理话术。"""

import re

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime

from app.agents.runtime_utils import get_thread_id, get_user_id
from app.agents.schemas import InsuranceAgentContext, InsuranceAgentState
from app.core.logging import get_logger
from app.modules.handoff.service import create_handoff_ticket

logger = get_logger(__name__)

COMPLAINT_PATTERN = re.compile(
    r"投诉|举报|维权|起诉|告你们|差评|不满意|骗人|欺诈|欺骗|虚假宣传|12378|12315|监管|消协|银保监"
)

CREATED_REPLY = (
    "已为您转接人工顾问（工单号 {ticket_no}），"
    "专属顾问接入后会在本对话中回复，请稍候。"
)

EXISTING_REPLY = (
    "您已提交过人工服务请求（工单号 {ticket_no}），正在等待专属顾问接入，"
    "接入后会在本对话中回复，无需重复提交。"
)

FAILED_REPLY = "暂时无法提交人工服务请求，请稍后重试，或联系客服热线处理。"


def _last_user_message(state: InsuranceAgentState) -> str:
    for message in reversed(state.get("messages", [])):
        if isinstance(message, HumanMessage):
            return message.text or ""
    return ""


def _detect_source(message: str) -> str:
    """根据用户消息区分投诉类与普通的人工请求。"""
    if COMPLAINT_PATTERN.search(message):
        return "complaint"
    return "user_request"


async def human_handoff_node(
    state: InsuranceAgentState,
    runtime: Runtime[InsuranceAgentContext],
    config: RunnableConfig,
) -> dict:
    """记录转人工请求到 handoff_tickets，并回复用户。

    同一会话已有 pending 工单时复用该工单，不重复创建。
    """
    user_id = get_user_id(runtime.context)
    thread_id = get_thread_id(config)

    if user_id is None or thread_id is None:
        logger.warning(
            "转人工节点缺少用户或会话信息",
            user_id=user_id,
            thread_id=str(thread_id),
        )
        return {"messages": [AIMessage(content=FAILED_REPLY)]}

    message = _last_user_message(state)
    source = _detect_source(message)
    reason = message.strip()[:500] or None

    try:
        ticket, created = await create_handoff_ticket(
            user_id=user_id,
            thread_id=thread_id,
            source=source,
            reason=reason,
        )
    except Exception:
        logger.exception("转人工工单创建失败")
        return {"messages": [AIMessage(content=FAILED_REPLY)]}

    template = CREATED_REPLY if created else EXISTING_REPLY
    return {
        "messages": [
            AIMessage(content=template.format(ticket_no=ticket.ticket_no))
        ]
    }
