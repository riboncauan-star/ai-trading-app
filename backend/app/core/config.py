"""アプリケーション設定。

運用で調整が必要な値（トークンTTL、ハッシュパラメータ、ロックアウト閾値）は
すべて環境変数で上書きできるようにしている。フェーズ0で「Phase1で決定」と
された値はここに集約し、コード中に定数を散らさない。
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "kakeibo-allocation-api"
    environment: str = Field(default="development")
    debug: bool = False

    database_url: str = Field(
        default="sqlite+aiosqlite:///./kakeibo.db",
        description="SQLAlchemy async DSN。本番は postgresql+asyncpg://... を想定。",
    )
    db_echo: bool = False

    # --- JWT / セッション -------------------------------------------------
    # 本番では必ず環境変数 JWT_SECRET_KEY で上書きすること。
    jwt_secret_key: str = Field(default="insecure-dev-secret-change-me")
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "kakeibo-allocation-api"

    # TTL は運用調整前提の暫定値。負荷・UX 検証後に見直す。
    access_token_ttl_seconds: int = 900          # 15分
    refresh_token_ttl_seconds: int = 60 * 60 * 24 * 14  # 14日
    password_reset_ttl_seconds: int = 1800       # 30分

    # --- パスワードハッシュ (Argon2id) -----------------------------------
    # 実運用値は本番相当ハードウェアでのベンチマーク後に確定する。
    argon2_time_cost: int = 3
    argon2_memory_cost_kib: int = 65536
    argon2_parallelism: int = 2
    argon2_hash_length: int = 32
    argon2_salt_length: int = 16

    password_min_length: int = 10
    password_max_length: int = 128

    # --- ブルートフォース対策 --------------------------------------------
    login_max_failed_attempts: int = 8
    login_lockout_seconds: int = 900

    # --- CORS -------------------------------------------------------------
    cors_allow_origins: List[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # --- Cookie -----------------------------------------------------------
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_secure: bool = True
    refresh_cookie_samesite: str = "lax"
    refresh_cookie_path: str = "/api/v1/auth"

    @field_validator("cors_allow_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
