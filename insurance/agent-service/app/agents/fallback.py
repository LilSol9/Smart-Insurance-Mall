"""兜底节点：固定答复 + 连续计数限制。"""

from langchain_core.messages import AIMessage

from app.agents.schemas import InsuranceAgentState
from app.core.logging import get_logger

logger = get_logger(__name__)

# 连续无法识别时的最大计数，达到后不再累加，改为引导用户转人工或重述需求
MAX_FALLBACK_COUNT = 3

FALLBACK_REPLIES: dict[int, str] = {
    1: (
        "抱歉，我暂时没有理解您的需求。"
        "您可以说明是想了解保险产品、规划保障方案，还是查询保单和理赔。"
    ),
    2: (
        "我还不太确定您的意思。"
        "例如您可以说“帮我推荐百万医疗险”“查一下我的保单”或“查询理赔进度”。"
    ),
    MAX_FALLBACK_COUNT: (
        "抱歉，我多次没能准确理解您的需求。"
        "您可以回复“转人工”联系人工顾问，"
        "或直接说明您想了解的是保险产品、保障方案还是理赔服务。"
    ),
}


def fallback_node(state: InsuranceAgentState) -> dict:
    """连续 fallback 计数并返回对应引导话术。

    上一轮不是 fallback 时重新开始计数；达到上限后计数封顶。
    """
    count = state.get("fallback_count", 0)
    if state.get("previous_workflow") != "fallback":
        count = 0

    count = min(count + 1, MAX_FALLBACK_COUNT)
    logger.info("处理兜底回复", fallback_count=count)

    return {
        "messages": [AIMessage(content=FALLBACK_REPLIES[count])],
        "fallback_count": count,
    }
