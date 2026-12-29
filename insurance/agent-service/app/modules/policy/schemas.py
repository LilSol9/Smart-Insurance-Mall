from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


POLICY_STATUS_LABELS: dict[str, str] = {
    "pending": "待生效",
    "active": "生效中",
    "expired": "已过期",
    "terminated": "已终止",
    "cancelled": "已取消",
}

CLAIM_TYPE_LABELS: dict[str, str] = {
    "medical": "医疗险",
    "accident": "意外险",
    "critical_illness": "重疾险",
    "life": "寿险",
}

CLAIM_STATUS_LABELS: dict[str, str] = {
    "submitted": "已提交，等待受理",
    "reviewing": "审核中",
    "approved": "已通过",
    "rejected": "已拒赔",
    "paid": "已赔付",
}

CLAIM_STATUS_MESSAGES: dict[str, str] = {
    "submitted": "理赔申请已提交，等待保险公司受理",
    "reviewing": "保险公司正在审核材料，可能要求补充资料",
    "approved": "理赔审核已通过，等待保险公司赔付",
    "rejected": "理赔申请未通过，可联系保险公司了解拒赔原因",
    "paid": "理赔款已支付完成",
}


class PolicySummary(BaseModel):
    """返回给模型/接口的保单摘要"""

    policy_id: str
    policy_number: str
    status: str
    status_label: str
    product_id: int
    product_name: str | None = None
    category: str | None = None
    holder_name: str | None = None
    insured_name: str | None = None
    effective_at: datetime
    expires_at: datetime | None = None
    coverage_amount: Decimal | None = None
    premium_amount: Decimal | None = None
    payment_frequency: str | None = None


class ClaimSummary(BaseModel):
    """返回给模型/接口的理赔摘要"""

    claim_id: str
    claim_number: str | None = None
    claim_type: str
    claim_type_label: str
    status: str
    status_label: str
    status_message: str
    amount: Decimal | None = None
    description: str | None = None
    product_id: int | None = None
    product_name: str | None = None
    policy_id: str | None = None
    policy_number: str | None = None
    submitted_at: datetime
    updated_at: datetime
