from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class AllocationRuleItem(Base):
    __tablename__ = "allocation_rule_items"
    __table_args__ = (
        UniqueConstraint("rule_id", "category_id", name="uq_rule_items_rule_category"),
        CheckConstraint(
            "ratio_percent >= 0 AND ratio_percent <= 100",
            name="ck_rule_items_ratio_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("allocation_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    ratio_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime(), nullable=False, default=utcnow, onupdate=utcnow
    )

    rule: Mapped["AllocationRule"] = relationship(back_populates="items")  # noqa: F821
    category: Mapped["Category"] = relationship(lazy="selectin")  # noqa: F821
