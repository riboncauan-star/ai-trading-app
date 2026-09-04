"""登録・ログイン・保護APIアクセス・トークン更新・ログアウトの検証。"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_token, verify_password
from app.models.auth_session import AuthSession
from app.models.user import User
from tests.conftest import (
    DEFAULT_EMAIL,
    DEFAULT_PASSWORD,
    auth_headers,
    login_user,
    register_user,
)


async def test_register_creates_user_with_hashed_password(client, db_session):
    data = await register_user(client)

    assert data["user"]["email"] == DEFAULT_EMAIL
    assert data["expires_in"] == settings.access_token_ttl_seconds
    assert data["access_token"] and data["refresh_token"]

    user = (await db_session.execute(select(User))).scalar_one()
    assert user.password_hash != DEFAULT_PASSWORD
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(DEFAULT_PASSWORD, user.password_hash)


async def test_register_seeds_default_allocation_rule(client):
    data = await register_user(client)

    response = await client.get(
        "/api/v1/rules/default", headers=auth_headers(data["access_token"])
    )
    assert response.status_code == 200
    rule = response.json()

    assert rule["is_default"] is True
    assert Decimal(rule["total_ratio_percent"]) == Decimal("100.00")
    assert rule["is_balanced"] is True
    assert [item["category_name"] for item in rule["items"]] == [
        "生活費",
        "貯金",
        "投資",
        "娯楽費",
        "予備費",
    ]


async def test_register_rejects_duplicate_email(client):
    await register_user(client)
    response = await client.post(
        "/api/v1/auth/register", json={"email": DEFAULT_EMAIL, "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 409


@pytest.mark.parametrize("password", ["short1", "onlyletters", "1234567890", " leading123"])
async def test_register_rejects_weak_password(client, password):
    response = await client.post(
        "/api/v1/auth/register", json={"email": "weak@example.com", "password": password}
    )
    assert response.status_code == 422


async def test_email_is_normalized_and_login_is_case_insensitive(client):
    await register_user(client, email="Mixed.Case@Example.COM")
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "mixed.case@example.com", "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200


async def test_login_with_wrong_password_returns_401(client):
    await register_user(client)
    response = await client.post(
        "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": "Wrong-pass-999"}
    )
    assert response.status_code == 401
    # 存在するアカウントかどうかが分かるメッセージ差分がないこと
    unknown = await client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "Wrong-pass-999"}
    )
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == response.json()["detail"]


async def test_protected_endpoint_requires_token(client):
    await register_user(client)
    assert (await client.get("/api/v1/me")).status_code == 401
    assert (await client.get("/api/v1/me", headers=auth_headers("garbage"))).status_code == 401


async def test_me_returns_authenticated_user(client):
    data = await register_user(client)
    response = await client.get("/api/v1/me", headers=auth_headers(data["access_token"]))
    assert response.status_code == 200
    assert response.json()["id"] == data["user"]["id"]


async def test_refresh_rotates_token_and_invalidates_old_one(client, db_session):
    data = await register_user(client)
    old_refresh = data["refresh_token"]

    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert response.status_code == 200
    rotated = response.json()
    assert rotated["refresh_token"] != old_refresh
    assert rotated["session_id"] == data["session_id"]

    # 新しいアクセストークンで保護APIが使える
    me = await client.get("/api/v1/me", headers=auth_headers(rotated["access_token"]))
    assert me.status_code == 200

    session = (await db_session.execute(select(AuthSession))).scalar_one()
    assert session.refresh_token_hash == hash_token(rotated["refresh_token"])
    assert session.previous_refresh_token_hash == hash_token(old_refresh)


async def test_reused_refresh_token_revokes_all_sessions(client, db_session):
    data = await register_user(client)
    old_refresh = data["refresh_token"]

    first = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert first.status_code == 200

    # ローテーション済みトークンの再提示 = 漏えいの疑い
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401

    sessions = (await db_session.execute(select(AuthSession))).scalars().all()
    assert all(session.revoked_at is not None for session in sessions)

    still_valid = await client.get(
        "/api/v1/me", headers=auth_headers(first.json()["access_token"])
    )
    assert still_valid.status_code == 401


async def test_refresh_uses_cookie_when_body_omitted(client):
    await register_user(client)
    assert settings.refresh_cookie_name in client.cookies

    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert response.json()["access_token"]


async def test_logout_revokes_session_and_access_token(client):
    data = await register_user(client)
    headers = auth_headers(data["access_token"])

    response = await client.post(
        "/api/v1/auth/logout", headers=headers, json={"refresh_token": data["refresh_token"]}
    )
    assert response.status_code == 200

    assert (await client.get("/api/v1/me", headers=headers)).status_code == 401
    replay = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]}
    )
    assert replay.status_code == 401


async def test_account_locks_after_repeated_failures(client):
    await register_user(client)

    for _ in range(settings.login_max_failed_attempts - 1):
        failed = await client.post(
            "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": "Wrong-pass-999"}
        )
        assert failed.status_code == 401

    locked = await client.post(
        "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": "Wrong-pass-999"}
    )
    assert locked.status_code == 423

    # 正しいパスワードでもロック中は拒否される
    correct = await client.post(
        "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": DEFAULT_PASSWORD}
    )
    assert correct.status_code == 423


async def test_successful_login_resets_failure_counter(client, db_session):
    await register_user(client)

    await client.post("/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": "Wrong-1234"})
    await login_user(client)

    user = (await db_session.execute(select(User))).scalar_one()
    assert user.failed_login_count == 0
    assert user.locked_until is None
    assert user.last_login_at is not None


async def test_health_endpoint(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
