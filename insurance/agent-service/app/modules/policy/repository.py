from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.policy.models import Claim, Policy
from app.modules.product.models import Product


class PolicyRepository:
    """保单 / 理赔只读仓储：只提供 SELECT 查询，不提供任何写入方法。"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_policies_by_user(
        self,
        user_id: int,
        status: str | None = None,
        product_name: str | None = None,
        limit: int = 10,
    ) -> list[tuple[Policy, Product | None]]:
        conditions = [Policy.user_id == user_id]
        if status:
            conditions.append(Policy.status == status)

        stmt = (
            select(Policy, Product)
            .outerjoin(Product, Policy.product_id == Product.id)
            .where(*conditions)
        )
        if product_name:
            stmt = stmt.where(Product.name.ilike(f"%{product_name}%"))

        stmt = stmt.order_by(Policy.effective_at.desc()).limit(limit)
        rows = await self.session.execute(stmt)
        return [(row[0], row[1]) for row in rows.all()]

    async def get_policy_by_number(
        self,
        user_id: int,
        policy_number: str,
    ) -> tuple[Policy, Product | None] | None:
        stmt = (
            select(Policy, Product)
            .outerjoin(Product, Policy.product_id == Product.id)
            .where(
                Policy.user_id == user_id,
                func.lower(Policy.policy_number) == policy_number.strip().lower(),
            )
        )
        row = (await self.session.execute(stmt)).first()
        return (row[0], row[1]) if row else None

    async def list_claims_by_user(
        self,
        user_id: int,
        status: str | None = None,
        claim_number: str | None = None,
        policy_number: str | None = None,
        policy_id: UUID | None = None,
        limit: int = 10,
    ) -> list[tuple[Claim, Policy | None, Product | None]]:
        conditions = [Claim.user_id == user_id]
        if status:
            conditions.append(Claim.status == status)
        if claim_number:
            conditions.append(Claim.claim_number.ilike(f"%{claim_number.strip()}%"))
        if policy_id:
            conditions.append(Claim.policy_id == policy_id)

        product_id_expr = func.coalesce(Claim.product_id, Policy.product_id)
        stmt = (
            select(Claim, Policy, Product)
            .outerjoin(Policy, Claim.policy_id == Policy.id)
            .outerjoin(Product, Product.id == product_id_expr)
            .where(*conditions)
        )
        if policy_number:
            stmt = stmt.where(Policy.policy_number.ilike(f"%{policy_number.strip()}%"))

        stmt = stmt.order_by(Claim.updated_at.desc()).limit(limit)
        rows = await self.session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in rows.all()]
