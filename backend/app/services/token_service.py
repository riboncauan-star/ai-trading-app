"""アクセス/リフレッシュトークンの発行・検証・ローテーション。

セキュリティ上の要点:
- リフレッシュトークンは不透明な乱数で、DB にはハッシュのみを保存する。
- 更新のたびにローテーションし、直前の 1 世代だけ照合用に保持する。
- 失効済み（ローテーション済み）トークンが提示された場合は漏えいの兆候とみなし、
  そのユーザーの全セッションを失効させる。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional, Sequence

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_token,
    utcnow,
)
from app.models.auth_session import AuthSession
from app.models.user import User


class RefreshTokenError(Exception):
    """リフレッシュトークンが無効・期限切れ・再利用された場合に送出する。"""


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    session: AuthSession


async def issue_session(
    db: AsyncSession,
    *,
    user: User,
    device_label: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> IssuedTokens:
    now = utcnow()
    refresh = generate_opaque_token()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=refresh.hashed,
        device_label=device_label,
        user_agent=user_agent,
        ip_address=ip_address,
        expires_at=now + timedelta(seconds=settings.refresh_token_ttl_seconds),
        last_used_at=now,
    )
    db.add(session)
    await db.flush()

    access_token = create_access_token(user_id=user.id, session_id=session.id)
    return IssuedTokens(
        access_token=access_token,
        refresh_token=refresh.plain,
        expires_in=settings.access_token_ttl_seconds,
        session=session,
    )


async def rotate_session(db: AsyncSession, *, refresh_token: str) -> IssuedTokens:
    """リフレッシュトークンを検証し、新しいトークンペアへローテーションする。"""

    token_hash = hash_token(refresh_token)
    now = utcnow()

    stmt = select(AuthSession).where(
        or_(
            AuthSession.refresh_token_hash == token_hash,
            AuthSession.previous_refresh_token_hash == token_hash,
        )
    )
    session = (await db.execute(stmt)).scalar_one_or_none()
    if session is None:
        raise RefreshTokenError("リフレッシュトークンが無効です")

    # ローテーション済みトークンの再利用 → 漏えいの疑いとして全セッションを失効
    if session.previous_refresh_token_hash == token_hash:
        await revoke_all_sessions(db, user_id=session.user_id)
        raise RefreshTokenError("リフレッシュトークンが再利用されました。再ログインが必要です")

    if not session.is_usable(now):
        raise RefreshTokenError("リフレッシュトークンの有効期限が切れています")

    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise RefreshTokenError("アカウントが利用できません")

    new_refresh = generate_opaque_token()
    session.previous_refresh_token_hash = session.refresh_token_hash
    session.refresh_token_hash = new_refresh.hashed
    session.last_used_at = now
    session.expires_at = now + timedelta(seconds=settings.refresh_token_ttl_seconds)
    await db.flush()

    access_token = create_access_token(user_id=user.id, session_id=session.id)
    return IssuedTokens(
        access_token=access_token,
        refresh_token=new_refresh.plain,
        expires_in=settings.access_token_ttl_seconds,
        session=session,
    )


async def revoke_session_by_refresh_token(db: AsyncSession, *, refresh_token: str) -> bool:
    token_hash = hash_token(refresh_token)
    stmt = select(AuthSession).where(
        or_(
            AuthSession.refresh_token_hash == token_hash,
            AuthSession.previous_refresh_token_hash == token_hash,
        )
    )
    session = (await db.execute(stmt)).scalar_one_or_none()
    if session is None or session.revoked_at is not None:
        return False
    session.revoked_at = utcnow()
    await db.flush()
    return True


async def revoke_session_by_id(
    db: AsyncSession, *, user_id: uuid.UUID, session_id: uuid.UUID
) -> bool:
    session = await db.get(AuthSession, session_id)
    if session is None or session.user_id != user_id or session.revoked_at is not None:
        return False
    session.revoked_at = utcnow()
    await db.flush()
    return True


async def revoke_all_sessions(
    db: AsyncSession, *, user_id: uuid.UUID, except_session_id: Optional[uuid.UUID] = None
) -> int:
    now = utcnow()
    stmt = (
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if except_session_id is not None:
        stmt = stmt.where(AuthSession.id != except_session_id)
    result = await db.execute(stmt)
    await db.flush()
    return int(result.rowcount or 0)


async def list_active_sessions(db: AsyncSession, *, user_id: uuid.UUID) -> Sequence[AuthSession]:
    now = utcnow()
    stmt = (
        select(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .order_by(AuthSession.created_at.desc())
    )
    return (await db.execute(stmt)).scalars().all()
