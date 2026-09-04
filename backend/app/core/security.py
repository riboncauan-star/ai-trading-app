"""パスワードハッシュ、JWT、不透明トークン生成のプリミティブ。

方針（フェーズ0確定事項の実装）:
- パスワードは Argon2id でハッシュ化し、平文は一切保存しない。
- リフレッシュトークン / パスワードリセットトークンは十分な乱数長の不透明文字列とし、
  DB には SHA-256 ダイジェストのみを保存する。
- アクセストークンは短命の署名付き JWT。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings

_password_hasher = PasswordHasher(
    time_cost=settings.argon2_time_cost,
    memory_cost=settings.argon2_memory_cost_kib,
    parallelism=settings.argon2_parallelism,
    hash_len=settings.argon2_hash_length,
    salt_len=settings.argon2_salt_length,
)

ACCESS_TOKEN_TYPE = "access"


class TokenError(Exception):
    """アクセストークンの検証に失敗した場合に送出する。"""


@dataclass(frozen=True)
class GeneratedToken:
    """クライアントへ一度だけ返す平文と、DB 保存用のハッシュのペア。"""

    plain: str
    hashed: str


def utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def generate_opaque_token(num_bytes: int = 48) -> GeneratedToken:
    plain = secrets.token_urlsafe(num_bytes)
    return GeneratedToken(plain=plain, hashed=hash_token(plain))


def hash_token(token: str) -> str:
    """不透明トークンの検索・照合用ダイジェスト。

    トークン自体が高エントロピーな乱数なので、ソルト付き低速ハッシュではなく
    索引可能な SHA-256 を用いる。
    """

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(token: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash:
        return False
    return hmac.compare_digest(hash_token(token), stored_hash)


def create_access_token(
    *,
    user_id: uuid.UUID | str,
    session_id: uuid.UUID | str,
    expires_in: Optional[int] = None,
) -> str:
    ttl = expires_in if expires_in is not None else settings.access_token_ttl_seconds
    issued_at = utcnow()
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "typ": ACCESS_TOKEN_TYPE,
        "iss": settings.jwt_issuer,
        "iat": issued_at,
        "exp": issued_at + timedelta(seconds=ttl),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("invalid access token") from exc

    if payload.get("typ") != ACCESS_TOKEN_TYPE:
        raise TokenError("unexpected token type")
    return payload


def generate_api_key(prefix: str = "kak") -> tuple[str, str, str]:
    """公開 API 用キーを生成する（フェーズ5で利用する土台）。

    戻り値は (平文キー, 表示用プレフィックス, 保存用ハッシュ)。
    """

    secret = secrets.token_urlsafe(32)
    public_prefix = f"{prefix}_{secrets.token_hex(4)}"
    plain = f"{public_prefix}.{secret}"
    return plain, public_prefix, hash_token(plain)
