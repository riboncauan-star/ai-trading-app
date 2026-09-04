"""登録・ログイン・ログアウト・パスワード管理のビジネスロジック。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    GeneratedToken,
    generate_opaque_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    utcnow,
    verify_password,
)
from app.models.allocation_rule import DEFAULT_RULE_NAME, AllocationRule
from app.models.allocation_rule_item import AllocationRuleItem
from app.models.category import Category
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User, UserStatus
from app.services import token_service
from app.services.token_service import IssuedTokens

# フェーズ0で定めたデフォルト振り分けルール（合計100%）
DEFAULT_CATEGORY_RATIOS: List[Tuple[str, Decimal]] = [
    ("生活費", Decimal("50.00")),
    ("貯金", Decimal("20.00")),
    ("投資", Decimal("15.00")),
    ("娯楽費", Decimal("10.00")),
    ("予備費", Decimal("5.00")),
]


class AuthError(Exception):
    """認証・アカウント操作の業務エラー。"""

    def __init__(self, message: str, *, code: str = "auth_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class EmailAlreadyRegisteredError(AuthError):
    def __init__(self) -> None:
        super().__init__("このメールアドレスは既に登録されています", code="email_taken")


class InvalidCredentialsError(AuthError):
    def __init__(self) -> None:
        # 列挙攻撃を避けるため、原因を区別しない共通メッセージを返す。
        super().__init__("メールアドレスまたはパスワードが正しくありません", code="invalid_credentials")


class AccountLockedError(AuthError):
    def __init__(self) -> None:
        super().__init__(
            "ログイン試行回数の上限に達しました。しばらく時間をおいて再度お試しください",
            code="account_locked",
        )


class InvalidResetTokenError(AuthError):
    def __init__(self) -> None:
        super().__init__("リセットトークンが無効か、有効期限が切れています", code="invalid_reset_token")


@dataclass(frozen=True)
class AuthResult:
    user: User
    tokens: IssuedTokens


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    stmt = select(User).where(func.lower(User.email) == normalize_email(email))
    return (await db.execute(stmt)).scalar_one_or_none()


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    device_label: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuthResult:
    normalized = normalize_email(email)
    if await get_user_by_email(db, normalized) is not None:
        raise EmailAlreadyRegisteredError()

    user = User(
        email=normalized,
        password_hash=hash_password(password),
        status=UserStatus.ACTIVE,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:  # 同時登録の競合
        await db.rollback()
        raise EmailAlreadyRegisteredError() from exc

    await seed_default_allocation_rule(db, user=user)

    tokens = await token_service.issue_session(
        db,
        user=user,
        device_label=device_label,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    user.last_login_at = utcnow()
    await db.commit()
    return AuthResult(user=user, tokens=tokens)


async def seed_default_allocation_rule(db: AsyncSession, *, user: User) -> AllocationRule:
    """新規ユーザーにデフォルトのカテゴリーと振り分けルールを作成する。"""

    rule = AllocationRule(
        user_id=user.id,
        name=DEFAULT_RULE_NAME,
        is_default=True,
        version=1,
    )
    db.add(rule)
    await db.flush()

    for order, (name, ratio) in enumerate(DEFAULT_CATEGORY_RATIOS):
        category = Category(user_id=user.id, name=name, display_order=order)
        db.add(category)
        await db.flush()
        db.add(
            AllocationRuleItem(
                rule_id=rule.id,
                category_id=category.id,
                ratio_percent=ratio,
            )
        )
    await db.flush()
    return rule


async def authenticate_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    device_label: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuthResult:
    now = utcnow()
    user = await get_user_by_email(db, email)

    if user is None:
        # タイミング差による存在推測を避けるため、ダミー検証を行う。
        verify_password(password, _DUMMY_PASSWORD_HASH)
        raise InvalidCredentialsError()

    if user.locked_until is not None and user.locked_until > now:
        raise AccountLockedError()

    if user.status == UserStatus.DELETED:
        raise InvalidCredentialsError()

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.login_max_failed_attempts:
            user.locked_until = now + timedelta(seconds=settings.login_lockout_seconds)
            user.failed_login_count = 0
            await db.commit()
            raise AccountLockedError()
        await db.commit()
        raise InvalidCredentialsError()

    if user.status == UserStatus.LOCKED:
        raise AccountLockedError()

    # ハッシュパラメータを引き上げた場合はログイン時に静かに再ハッシュする。
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now

    tokens = await token_service.issue_session(
        db,
        user=user,
        device_label=device_label,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await db.commit()
    return AuthResult(user=user, tokens=tokens)


async def logout(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    refresh_token: Optional[str],
    session_id: Optional[uuid.UUID],
    all_devices: bool = False,
) -> int:
    """ログアウト。all_devices の場合は全端末のセッションを失効させる。"""

    if all_devices:
        count = await token_service.revoke_all_sessions(db, user_id=user_id)
        await db.commit()
        return count

    revoked = False
    if refresh_token:
        revoked = await token_service.revoke_session_by_refresh_token(db, refresh_token=refresh_token)
    if not revoked and session_id is not None:
        revoked = await token_service.revoke_session_by_id(db, user_id=user_id, session_id=session_id)
    await db.commit()
    return 1 if revoked else 0


async def create_password_reset_token(
    db: AsyncSession, *, email: str
) -> Optional[Tuple[User, GeneratedToken]]:
    """リセットトークンを発行する。

    未登録メールでも呼び出し側は同一のレスポンスを返す必要があるため、
    ここでは None を返して「存在しない」ことだけを伝える。
    """

    user = await get_user_by_email(db, email)
    if user is None or user.status == UserStatus.DELETED:
        return None

    token = generate_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token.hashed,
            expires_at=utcnow() + timedelta(seconds=settings.password_reset_ttl_seconds),
        )
    )
    await db.commit()
    return user, token


async def reset_password(db: AsyncSession, *, token: str, new_password: str) -> User:
    now = utcnow()
    stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token))
    reset_token = (await db.execute(stmt)).scalar_one_or_none()
    if reset_token is None or not reset_token.is_usable(now):
        raise InvalidResetTokenError()

    user = await db.get(User, reset_token.user_id)
    if user is None or user.status == UserStatus.DELETED:
        raise InvalidResetTokenError()

    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    reset_token.used_at = now

    # パスワード変更時は全端末のセッションを失効させる。
    await token_service.revoke_all_sessions(db, user_id=user.id)
    await _invalidate_other_reset_tokens(db, user_id=user.id, keep_id=reset_token.id)
    await db.commit()
    return user


async def change_password(
    db: AsyncSession,
    *,
    user: User,
    current_password: str,
    new_password: str,
    keep_session_id: Optional[uuid.UUID] = None,
) -> User:
    if not verify_password(current_password, user.password_hash):
        raise InvalidCredentialsError()

    user.password_hash = hash_password(new_password)
    await token_service.revoke_all_sessions(
        db, user_id=user.id, except_session_id=keep_session_id
    )
    await db.commit()
    return user


async def _invalidate_other_reset_tokens(
    db: AsyncSession, *, user_id: uuid.UUID, keep_id: uuid.UUID
) -> None:
    stmt = select(PasswordResetToken).where(
        PasswordResetToken.user_id == user_id,
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.id != keep_id,
    )
    for token in (await db.execute(stmt)).scalars().all():
        token.used_at = utcnow()
    await db.flush()


# 存在しないユーザーに対する検証で使う固定ハッシュ（タイミング攻撃対策）。
_DUMMY_PASSWORD_HASH = hash_password("dummy-password-for-timing-equalization-0")
