from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class SalaryEntry(Base):
    __tablename__ = "salary_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "target_month", name="uq_salary_entries_user_month"),
        CheckConstraint("net_amount >= 0", name="ck_salary_entries_amount_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_month: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    net_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("allocation_rules.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime(), nullable=False, default=utcnow, onupdate=utcnow
    )

    results: Mapped[List["AllocationResult"]] = relationship(  # noqa: F821
        back_populates="salary_entry", cascade="all, delete-orphan"
    )
