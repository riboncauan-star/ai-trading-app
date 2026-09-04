"""FastAPI の依存関係。

ユーザー境界の認可（自分のデータしか触れない）はここで一元化する。
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Annotated, AsyncIterator, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import TokenError, decode_access_token, utcnow
from app.db.session import get_session
from app.models.auth_session import AuthSession
from app.models.user import User

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="認証情報が無効です",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_db() -> AsyncIterator[AsyncSession]:
    async for session in get_session():
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


@dataclass(frozen=True)
class AuthContext:
    """認証済みリクエストのコンテキスト。"""

    user: User
    session: AuthSession

    @property
    def user_id(self) -> uuid.UUID:
        return self.user.id

    @property
    def session_id(self) -> uuid.UUID:
        return self.session.id


async def get_auth_context(
    db: DbSession,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise CREDENTIALS_EXCEPTION

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError:
        raise CREDENTIALS_EXCEPTION

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError):
        raise CREDENTIALS_EXCEPTION

    auth_session = await db.get(AuthSession, session_id)
    # ログアウト・パスワード変更で失効したセッションのアクセストークンは即座に無効化する。
    if auth_session is None or auth_session.user_id != user_id:
        raise CREDENTIALS_EXCEPTION
    if not auth_session.is_usable(utcnow()):
        raise CREDENTIALS_EXCEPTION

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise CREDENTIALS_EXCEPTION

    return AuthContext(user=user, session=auth_session)


async def get_current_user(
    context: Annotated[AuthContext, Depends(get_auth_context)],
) -> User:
    return context.user


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def get_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> Optional[str]:
    return request.headers.get("user-agent")


class PasswordResetNotifier:
    """パスワードリセットの通知チャネル。

    実際のメール送信基盤は未導入のため、既定実装はログ出力のみ。
    TODO(phase1.5): SES / SendGrid 等のトランザクションメール送信に差し替える。
    """

    async def send(self, *, email: str, token: str, expires_in: int) -> None:
        if settings.debug:
            logger.warning("password reset token for %s: %s (expires in %ss)", email, token, expires_in)
        else:
            logger.info("password reset requested for %s (token not logged)", email)


_notifier = PasswordResetNotifier()


def get_password_reset_notifier() -> PasswordResetNotifier:
    return _notifier


Notifier = Annotated[PasswordResetNotifier, Depends(get_password_reset_notifier)]
