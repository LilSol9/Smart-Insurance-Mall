"""保单与理赔的只读 ORM 模型。

这两张表由业务系统（投保 / 理赔流程）写入，agent-service 只做查询，
因此这里只声明字段映射，模块内不提供任何写入方法。
字段与 deploy/postgres/init/01-init-biz-schema.sql 保持一致。
"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class Policy(Base, CreateAtMixin, UpdateAtMixin):
    """用户保单（只读）"""

    __tablename__ = "policies"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"))
    policy_number: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # V14 扩展字段（教学演示投保流程）
    application_no: Mapped[str | None] = mapped_column(String(60))
    holder_name: Mapped[str | None] = mapped_column(String(80))
    insured_name: Mapped[str | None] = mapped_column(String(80))
    insured_id_no_masked: Mapped[str | None] = mapped_column(String(40))
    insured_phone: Mapped[str | None] = mapped_column(String(40))
    coverage_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    premium_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    payment_frequency: Mapped[str | None] = mapped_column(String(30))
    beneficiary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    coverage_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Claim(Base):
    """用户理赔案件（只读）

    注意：claims 表没有 created_at，只有 submitted_at / updated_at，
    因此不继承 CreateAtMixin。
    """

    __tablename__ = "claims"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    policy_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("policies.id"),
    )
    product_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("products.id"),
    )
    claim_number: Mapped[str | None] = mapped_column(String(60))
    claim_type: Mapped[str] = mapped_column(String(50))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
