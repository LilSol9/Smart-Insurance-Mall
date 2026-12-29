from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.policy.repository import PolicyRepository
from app.modules.policy.schemas import (
    CLAIM_STATUS_LABELS,
    CLAIM_STATUS_MESSAGES,
    CLAIM_TYPE_LABELS,
    POLICY_STATUS_LABELS,
    ClaimSummary,
    PolicySummary,
)


class PolicyService:
    """保单 / 理赔查询服务（只读）。"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = PolicyRepository(session)

    async def list_my_policies(
        self,
        user_id: int,
        status: str | None = None,
        product_name: str | None = None,
        policy_number: str | None = None,
        limit: int = 10,
    ) -> list[PolicySummary]:
        if policy_number:
            items = await self.repository.get_policy_by_number(user_id, policy_number)
            if items is None:
                return []
            policy, product = items
            if status and policy.status != status:
                return []
            return [self._to_policy_summary(policy, product)]

        rows = await self.repository.list_policies_by_user(
            user_id=user_id,
            status=status,
            product_name=product_name,
            limit=limit,
        )
        return [self._to_policy_summary(policy, product) for policy, product in rows]

    async def list_my_claims(
        self,
        user_id: int,
        status: str | None = None,
        claim_number: str | None = None,
        policy_number: str | None = None,
        limit: int = 10,
    ) -> list[ClaimSummary]:
        rows = await self.repository.list_claims_by_user(
            user_id=user_id,
            status=status,
            claim_number=claim_number,
            policy_number=policy_number,
            limit=limit,
        )
        return [
            self._to_claim_summary(claim, policy, product)
            for claim, policy, product in rows
        ]

    @staticmethod
    def _to_policy_summary(policy, product) -> PolicySummary:
        return PolicySummary(
            policy_id=str(policy.id),
            policy_number=policy.policy_number,
            status=policy.status,
            status_label=POLICY_STATUS_LABELS.get(policy.status, policy.status),
            product_id=policy.product_id,
            product_name=product.name if product else None,
            category=product.category if product else None,
            holder_name=policy.holder_name,
            insured_name=policy.insured_name,
            effective_at=policy.effective_at,
            expires_at=policy.expires_at,
            coverage_amount=policy.coverage_amount,
            premium_amount=policy.premium_amount,
            payment_frequency=policy.payment_frequency,
        )

    @staticmethod
    def _to_claim_summary(claim, policy, product) -> ClaimSummary:
        return ClaimSummary(
            claim_id=str(claim.id),
            claim_number=claim.claim_number,
            claim_type=claim.claim_type,
            claim_type_label=CLAIM_TYPE_LABELS.get(claim.claim_type, claim.claim_type),
            status=claim.status,
            status_label=CLAIM_STATUS_LABELS.get(claim.status, claim.status),
            status_message=CLAIM_STATUS_MESSAGES.get(claim.status, "理赔处理中"),
            amount=claim.amount,
            description=claim.description,
            product_id=claim.product_id
            or (policy.product_id if policy else None),
            product_name=product.name if product else None,
            policy_id=str(claim.policy_id) if claim.policy_id else None,
            policy_number=policy.policy_number if policy else None,
            submitted_at=claim.submitted_at,
            updated_at=claim.updated_at,
        )
