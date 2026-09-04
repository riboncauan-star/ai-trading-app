from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class AdjustmentMode:
    AUTO_REBALANCE = "auto_rebalance"
    WARNING_ONLY = "warning_only"


class AdjustmentHistory(Base):
    __tablename__ = "adjustment_histories"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    salary_entry_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("salary_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mode: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_category_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    before_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    after_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    delta_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    warning_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)
