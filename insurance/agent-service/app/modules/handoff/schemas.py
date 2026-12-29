from typing import Literal

# 转人工来源：路由意图 / 输入护栏 / 理赔升级
HandoffSource = Literal[
    "user_request",      # 用户明确要求人工
    "complaint",         # 投诉、纠纷类消息
    "high_risk",         # 高风险问题
    "guard_input",       # 输入护栏命中
    "claim_escalation",  # 理赔咨询中升级人工
]

HANDOFF_STATUS_LABELS: dict[str, str] = {
    "pending": "等待人工接入",
    "assigned": "人工顾问已接入",
    "closed": "已关闭",
}
