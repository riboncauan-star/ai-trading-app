from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, JSONType, TZDateTime, new_uuid, utcnow


class ApiKey(Base):
    """APIキーは平文を保存せず、ハッシュのみを保持する。"""

    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    api_client_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("api_clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    scopes: Mapped[Any] = mapped_column(JSONType(), nullable=False, default=list)
    expires_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)

    client: Mapped["ApiClient"] = relationship(back_populates="api_keys")  # noqa: F821
