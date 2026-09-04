from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TZDateTime, new_uuid, utcnow


class AuthSession(Base):
    """端末ごとのログインセッション。

    リフレッシュトークンはハッシュのみ保存し、更新時にローテーションする。
    ローテーション前のハッシュを 1 世代だけ残すことで、失効済みトークンの
    再利用（漏えいの兆候）を検知できるようにしている。
    """

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    previous_refresh_token_hash: Mapped[Optional[str]] = mapped_column(
        String(128), nullable=True, index=True
    )
    device_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="sessions")  # noqa: F821

    def is_usable(self, now: datetime) -> bool:
        return self.revoked_at is None and self.expires_at > now
