"""/api/v1/rules — 振り分けルールの参照（フェーズ2で更新系を拡張する）。"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentAuth, DbSession
from app.models.allocation_rule import AllocationRule
from app.models.allocation_rule_item import AllocationRuleItem
from app.schemas.rule import AllocationRuleResponse, RuleItemResponse

router = APIRouter(prefix="/rules", tags=["rules"])

HUNDRED = Decimal("100.00")


@router.get("/default", response_model=AllocationRuleResponse)
async def get_default_rule(auth: CurrentAuth, db: DbSession) -> AllocationRuleResponse:
    stmt = (
        select(AllocationRule)
        .where(
            AllocationRule.user_id == auth.user_id,
            AllocationRule.is_default.is_(True),
        )
        .options(selectinload(AllocationRule.items).selectinload(AllocationRuleItem.category))
    )
    rule = (await db.execute(stmt)).scalar_one_or_none()
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="デフォルトの振り分けルールがありません"
        )

    items = sorted(rule.items, key=lambda item: item.category.display_order)
    total = sum((item.ratio_percent for item in items), Decimal("0.00"))
    return AllocationRuleResponse(
        id=rule.id,
        name=rule.name,
        is_default=rule.is_default,
        version=rule.version,
        total_ratio_percent=total,
        is_balanced=total == HUNDRED,
        items=[
            RuleItemResponse(
                category_id=item.category_id,
                category_name=item.category.name,
                ratio_percent=item.ratio_percent,
            )
            for item in items
        ],
    )
