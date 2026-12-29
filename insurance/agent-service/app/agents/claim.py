"""理赔咨询 Agent。

能力：
- 查询当前登录用户本人的保单（policies，只读模型）
- 查询当前登录用户本人的理赔记录与进度（claims，只读模型）
- 条款类问题复用 RAG 条款检索工具 query_product_clause
- 情况复杂、投诉纠纷或用户要求人工时，写入 handoff_tickets 工单
"""

import json

from fastapi.encoders import jsonable_encoder
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import ToolRuntime, tool

from app.agents.insurance_advisor import ToolCallRepairMiddleware
from app.agents.runtime_utils import get_thread_id, get_user_id
from app.agents.schemas import InsuranceAgentContext
from app.agents.tools import emit_tool_progress, query_product_clause
from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.handoff.service import create_handoff_ticket
from app.modules.policy.schemas import CLAIM_STATUS_LABELS, CLAIM_TYPE_LABELS, POLICY_STATUS_LABELS
from app.modules.policy.service import PolicyService

logger = get_logger(__name__)


CLAIM_SYSTEM_PROMPT = """
你是“保险商城”的理赔服务助手，负责回答报案、理赔责任、理赔材料、理赔流程和理赔进度相关问题。

工作要求：
1. 查询用户本人的保单或理赔记录时，必须先调用 query_my_policies / query_my_claims；只能查询当前登录用户本人的数据，严禁猜测或编造保单号、理赔案件号和理赔状态。
2. 用户询问具体产品的保障责任、理赔条件或条款约定时，先调用 query_product_clause 查询对应产品的条款，再根据检索结果回答。
3. 引用条款检索结果时，每个事实陈述必须紧跟检索结果中给出的 [ref-xxx] 引用标记；查询本人保单 / 理赔记录得到的信息不需要引用标记。
4. 如果没有查到保单或理赔记录，如实告知用户，并提示可以先查询保单或联系人工顾问。
5. 遇到投诉、理赔纠纷、拒赔争议、用户明确要求人工或情况复杂无法判断时，调用 transfer_to_human 创建人工工单，并把工单号告诉用户。
6. 回答要简短、准确、通俗易懂，使用中文，不要长篇大论。
""".strip()


@tool
async def query_my_policies(
    runtime: ToolRuntime[InsuranceAgentContext],
    status: str | None = None,
    product_name: str | None = None,
    policy_number: str | None = None,
    limit: int = 10,
) -> str:
    """查询当前登录用户本人的保单列表。

    Args:
        status: 保单状态筛选，可选值：active（生效中）、expired（已过期）、pending（待生效）、terminated（已终止）、cancelled（已取消）；不传则查询全部状态。
        product_name: 产品名称关键词，可选，例如“尊享e生”。
        policy_number: 保单号，可选，传保单号时精确查询该保单。
        limit: 最多返回的保单数量，默认 10。
    """
    emit_tool_progress("query_my_policies")
    user_id = get_user_id(runtime.context)
    if user_id is None:
        return "无法获取当前登录用户信息，请提示用户重新登录后再试。"

    if status:
        status = status.strip().lower()
        if status == "all":
            status = None
        elif status not in POLICY_STATUS_LABELS:
            return (
                "不支持的保单状态筛选条件："
                f"{status}。可选值为 active、expired、pending、terminated、cancelled，"
                "或不传该参数查询全部。"
            )

    async with AsyncSessionFactory() as session:
        service = PolicyService(session)
        policies = await service.list_my_policies(
            user_id=user_id,
            status=status,
            product_name=product_name,
            policy_number=policy_number,
            limit=max(1, min(limit, 20)),
        )

    if not policies:
        return "未查询到符合条件的保单。"

    payload = [jsonable_encoder(item) for item in policies]
    return json.dumps(payload, ensure_ascii=False)


@tool
async def query_my_claims(
    runtime: ToolRuntime[InsuranceAgentContext],
    status: str | None = None,
    claim_number: str | None = None,
    policy_number: str | None = None,
    limit: int = 10,
) -> str:
    """查询当前登录用户本人的理赔记录及处理进度。

    Args:
        status: 理赔状态筛选，可选值：submitted（已提交）、reviewing（审核中）、approved（已通过）、rejected（已拒赔）、paid（已赔付）；不传则查询全部状态。
        claim_number: 理赔案件号，可选，按关键词模糊匹配。
        policy_number: 保单号，可选，查询该保单下的理赔记录。
        limit: 最多返回的理赔记录数量，默认 10。
    """
    emit_tool_progress("query_my_claims")
    user_id = get_user_id(runtime.context)
    if user_id is None:
        return "无法获取当前登录用户信息，请提示用户重新登录后再试。"

    if status:
        status = status.strip().lower()
        if status == "all":
            status = None
        elif status not in CLAIM_STATUS_LABELS:
            return (
                "不支持的理赔状态筛选条件："
                f"{status}。可选值为 submitted、reviewing、approved、rejected、paid，"
                "或不传该参数查询全部。"
            )

    async with AsyncSessionFactory() as session:
        service = PolicyService(session)
        claims = await service.list_my_claims(
            user_id=user_id,
            status=status,
            claim_number=claim_number,
            policy_number=policy_number,
            limit=max(1, min(limit, 20)),
        )

    if not claims:
        return "未查询到符合条件的理赔记录。"

    payload = [jsonable_encoder(item) for item in claims]
    return json.dumps(payload, ensure_ascii=False)


@tool
async def transfer_to_human(
    reason: str,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> str:
    """将当前会话转交人工理赔专员处理，并创建人工服务工单。

    当用户投诉、发生理赔纠纷、对拒赔有争议、明确要求人工，或问题超出能力范围时使用。

    Args:
        reason: 转人工的原因摘要，简要说明用户诉求。
    """
    emit_tool_progress("transfer_to_human")
    user_id = get_user_id(runtime.context)
    thread_id = get_thread_id(runtime.config)
    if user_id is None or thread_id is None:
        logger.warning(
            "理赔转人工缺少用户或会话信息",
            user_id=user_id,
            thread_id=str(thread_id),
        )
        return "无法定位当前用户或会话，暂时不能创建人工工单，请如实告知用户稍后再试。"

    try:
        ticket, created = await create_handoff_ticket(
            user_id=user_id,
            thread_id=thread_id,
            source="claim_escalation",
            reason=(reason or "").strip()[:500] or None,
        )
    except Exception:
        logger.exception("理赔转人工工单创建失败")
        return "人工工单创建失败，请如实告知用户稍后再试。"

    if created:
        return (
            f"已创建人工服务工单 {ticket.ticket_no}，状态为等待人工接入。"
            "请回复用户：已为其转接人工理赔专员，工单号可以一并告知，专属顾问接入后会在此对话中回复，请用户稍候。"
        )
    return (
        f"当前会话已存在等待接入的人工服务工单 {ticket.ticket_no}。"
        "请回复用户：人工服务请求已受理，正在等待专属顾问接入，接入后会在此对话中回复，无需重复提交。"
    )


def init_claim_agent():
    """初始化理赔咨询 Agent"""
    model = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )

    agent = create_agent(
        model=model,
        tools=[query_my_policies, query_my_claims, query_product_clause, transfer_to_human],
        system_prompt=CLAIM_SYSTEM_PROMPT,
        checkpointer=True,
        context_schema=InsuranceAgentContext,
        middleware=[ToolCallRepairMiddleware()],
    )
    logger.info("理赔咨询Agent初始化成功~✅️")
    return agent
