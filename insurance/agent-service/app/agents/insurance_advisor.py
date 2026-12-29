from typing import Any

from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.chat_models import init_chat_model
from langchain_core.messages import RemoveMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langgraph.runtime import Runtime
from app.agents.schemas import InsuranceAgentContext
from app.core.config import settings
from app.core.logging import get_logger
from app.modules.chat.sanitizer import repair_tool_calls

from .tools import query_candidate_products, query_product_clause, save_insurance_plan
logger = get_logger(__name__)



SYSTEM_PROMPT = """
你是“保险商城”的智能保险顾问。
- 你需要使用专业、准确、容易理解的语言回答用户的保险问题。
- 当信息不足时，应先向用户追问，形成用户画像。
- 给用户推荐保险方案时，必须先查询候选产品，根据用户画像，推荐合适的保险组合，再调用工具保存方案。
- 回答保险产品的条款问题时，必须先调用query_product_clause查询对应产品的保险条款，再根据检索结果回答（product_name 用产品名称，例如“达尔文12号”，不要自己编造产品 ID）。
- 你的回答必须是基于检索到的保险条款，不要编造保险条款中没有的信息。如果没有相关条款，如实告知用户。
- 只有当本轮通过 query_product_clause 检索到条款时，涉及条款内容的事实陈述才必须紧跟检索结果中返回的引用编号，例如：这款产品的等待期为180天。[ref-001]；引用编号必须原样使用工具返回的编号，不得自己编造。
- 没有调用 query_product_clause、或检索结果中没有某个编号时，回答（包括候选产品推荐、方案说明、追问）里不要写任何 [ref-xxx] 标记。
- 回答要简短、精确，不要长篇大论。
"""


class ToolCallRepairMiddleware(AgentMiddleware):
    """调用模型前补齐历史中缺失的工具结果。

    客户端中断流、工具被取消等情况会让 checkpoint 停留在
    "模型调用了工具、工具结果未写入"的中间状态，之后的请求会被
    模型接口以 400 拒绝。这里在调用模型前补齐缺失的 ToolMessage。
    """

    async def abefore_model(
        self,
        state: AgentState,
        runtime: Runtime[InsuranceAgentContext],
    ) -> dict[str, Any] | None:
        messages = state.get("messages") or []
        repaired = repair_tool_calls(messages)

        if len(repaired) == len(messages):
            return None

        logger.info(
            "修复历史中缺失的 tool 结果, 补充数量: %d",
            len(repaired) - len(messages),
        )
        # add_messages 会按 id 归并，直接返回列表会把补充的 ToolMessage
        # 追加到末尾，而工具结果必须紧跟在对应 AIMessage 之后。
        # 因此先用 REMOVE_ALL_MESSAGES 清空，再整体写回以保持顺序。
        return {
            "messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *repaired],
        }


def init_insurance_advisor():
    """初始化保险顾问Agent"""

    # 1.初始化模型
    model = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )

    # 2.创建Agent
    agent = create_agent(
        model=model,
        tools=[query_candidate_products, query_product_clause, save_insurance_plan],
        system_prompt=SYSTEM_PROMPT,
        checkpointer=True,
        context_schema=InsuranceAgentContext,    # Context约束
        middleware=[ToolCallRepairMiddleware()],  # 调用模型前修复历史
    )
    logger.info("保险顾问Agent初始化成功~✅️")
    return agent
