"""テスト共通フィクスチャ。

- DB は共有インメモリ SQLite（StaticPool）で、テストごとに作り直す。
- Argon2 のコストはテスト時間短縮のため最小構成に落とす（本番設定とは無関係）。
- パスワードリセットのメール送信はキャプチャ用の通知実装に差し替える。
"""

from __future__ import annotations

import os
from typing import AsyncIterator, Dict, List

# settings はインポート時に確定するため、app.* を読み込む前に環境変数を設定する。
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("ARGON2_TIME_COST", "1")
os.environ.setdefault("ARGON2_MEMORY_COST_KIB", "8192")
os.environ.setdefault("ARGON2_PARALLELISM", "1")
os.environ.setdefault("REFRESH_COOKIE_SECURE", "false")
os.environ.setdefault("ENVIRONMENT", "test")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.deps import PasswordResetNotifier, get_db, get_password_reset_notifier  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


class CapturingNotifier(PasswordResetNotifier):
    """送信されたリセットトークンをテストから参照できるようにする。"""

    def __init__(self) -> None:
        self.sent: List[Dict[str, object]] = []

    async def send(self, *, email: str, token: str, expires_in: int) -> None:
        self.sent.append({"email": email, "token": token, "expires_in": expires_in})

    def latest_token_for(self, email: str) -> str:
        for record in reversed(self.sent):
            if record["email"] == email.lower():
                return str(record["token"])
        raise AssertionError(f"{email} 宛のリセットメールが送信されていません")


@pytest.fixture
async def engine() -> AsyncIterator:
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield test_engine
    finally:
        await test_engine.dispose()


@pytest.fixture
async def session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)


@pytest.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


@pytest.fixture
def notifier() -> CapturingNotifier:
    return CapturingNotifier()


@pytest.fixture
async def client(session_factory, notifier) -> AsyncIterator[AsyncClient]:
    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_password_reset_notifier] = lambda: notifier

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client

    app.dependency_overrides.clear()


@pytest.fixture
async def device_client(session_factory, notifier) -> AsyncIterator[AsyncClient]:
    """2台目の端末を模した、Cookie ジャーが独立したクライアント。"""

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_password_reset_notifier] = lambda: notifier

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


DEFAULT_EMAIL = "user@example.com"
DEFAULT_PASSWORD = "Secure-pass-123"


async def register_user(
    client: AsyncClient,
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
    device_label: str | None = None,
) -> dict:
    payload = {"email": email, "password": password}
    if device_label:
        payload["device_label"] = device_label
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def login_user(
    client: AsyncClient,
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
    device_label: str | None = None,
) -> dict:
    payload = {"email": email, "password": password}
    if device_label:
        payload["device_label"] = device_label
    response = await client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def auth_headers(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
