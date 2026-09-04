from __future__ import annotations

import uuid
from decimal import Decimal
from typing import List

from pydantic import BaseModel, ConfigDict, Field


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    display_order: int
    is_active: bool


class RuleItemResponse(BaseModel):
    category_id: uuid.UUID
    category_name: str
    ratio_percent: Decimal


class AllocationRuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    is_default: bool
    version: int
    total_ratio_percent: Decimal
    is_balanced: bool = Field(
        description="割合の合計がちょうど100%かどうか。false の場合はUI側で警告する。"
    )
    items: List[RuleItemResponse]
