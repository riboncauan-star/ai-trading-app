from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class ApiClientStatus:
    ACTIVE = "active"
    REVOKED = "revoked"


class ApiClient(Base):
    """公開 API の利用者（外部アプリ）単位の登録。フェーズ5で本格利用する。"""

    __tablename__ = "api_clients"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ApiClientStatus.ACTIVE)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime(), nullable=False, default=utcnow, onupdate=utcnow
    )

    api_keys: Mapped[List["ApiKey"]] = relationship(  # noqa: F821
        back_populates="client", cascade="all, delete-orphan"
    )
