from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class AllocationResult(Base):
    __tablename__ = "allocation_results"
    __table_args__ = (
        UniqueConstraint("salary_entry_id", "category_id", name="uq_results_entry_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    salary_entry_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("salary_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    ratio_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    allocated_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_manual_adjusted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime(), nullable=False, default=utcnow, onupdate=utcnow
    )

    salary_entry: Mapped["SalaryEntry"] = relationship(back_populates="results")  # noqa: F821
