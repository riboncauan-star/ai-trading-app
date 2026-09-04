"""パスワードリセット（forgot / reset）とパスワード変更の検証。"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.security import hash_token, utcnow
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from tests.conftest import (
    DEFAULT_EMAIL,
    DEFAULT_PASSWORD,
    auth_headers,
    login_user,
    register_user,
)

NEW_PASSWORD = "Renewed-pass-456"


async def test_forgot_password_issues_token(client, notifier, db_session):
    await register_user(client)

    response = await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    assert response.status_code == 200

    token = notifier.latest_token_for(DEFAULT_EMAIL)
    stored = (await db_session.execute(select(PasswordResetToken))).scalar_one()
    assert stored.token_hash == hash_token(token)
    assert stored.used_at is None


async def test_forgot_password_does_not_leak_registration_status(client, notifier):
    await register_user(client)

    known = await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    unknown = await client.post(
        "/api/v1/auth/password/forgot", json={"email": "nobody@example.com"}
    )

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert len(notifier.sent) == 1


async def test_reset_password_allows_login_with_new_password(client, notifier):
    await register_user(client)
    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    token = notifier.latest_token_for(DEFAULT_EMAIL)

    response = await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 200

    old = await client.post(
        "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": DEFAULT_PASSWORD}
    )
    assert old.status_code == 401

    new = await login_user(client, password=NEW_PASSWORD)
    assert new["access_token"]


async def test_reset_password_revokes_existing_sessions(client, device_client, notifier):
    first = await register_user(client, device_label="pc")
    second = await login_user(device_client, device_label="phone")

    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    token = notifier.latest_token_for(DEFAULT_EMAIL)
    await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )

    for session in (first, second):
        response = await client.get("/api/v1/me", headers=auth_headers(session["access_token"]))
        assert response.status_code == 401


async def test_reset_token_is_single_use(client, notifier):
    await register_user(client)
    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    token = notifier.latest_token_for(DEFAULT_EMAIL)

    first = await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )
    assert first.status_code == 200

    second = await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": "Another-pass-789"}
    )
    assert second.status_code == 400


async def test_expired_reset_token_is_rejected(client, notifier, db_session):
    await register_user(client)
    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    token = notifier.latest_token_for(DEFAULT_EMAIL)

    stored = (await db_session.execute(select(PasswordResetToken))).scalar_one()
    stored.expires_at = utcnow() - timedelta(seconds=1)
    await db_session.commit()

    response = await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 400


async def test_unknown_reset_token_is_rejected(client):
    await register_user(client)
    response = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": "not-a-real-token", "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 400


async def test_issuing_new_reset_token_invalidates_the_previous_one(client, notifier):
    await register_user(client)
    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    first_token = notifier.latest_token_for(DEFAULT_EMAIL)
    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    second_token = notifier.latest_token_for(DEFAULT_EMAIL)

    used = await client.post(
        "/api/v1/auth/password/reset", json={"token": second_token, "new_password": NEW_PASSWORD}
    )
    assert used.status_code == 200

    stale = await client.post(
        "/api/v1/auth/password/reset",
        json={"token": first_token, "new_password": "Another-pass-789"},
    )
    assert stale.status_code == 400


async def test_reset_clears_account_lockout(client, notifier, db_session):
    await register_user(client)
    user = (await db_session.execute(select(User))).scalar_one()
    user.failed_login_count = 5
    user.locked_until = utcnow() + timedelta(minutes=10)
    await db_session.commit()

    await client.post("/api/v1/auth/password/forgot", json={"email": DEFAULT_EMAIL})
    token = notifier.latest_token_for(DEFAULT_EMAIL)
    await client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )

    response = await client.post(
        "/api/v1/auth/login", json={"email": DEFAULT_EMAIL, "password": NEW_PASSWORD}
    )
    assert response.status_code == 200


async def test_password_change_keeps_current_session_and_drops_others(
    client, device_client, notifier
):
    current = await register_user(client, device_label="pc")
    other = await login_user(device_client, device_label="phone")

    response = await client.post(
        "/api/v1/auth/password/change",
        headers=auth_headers(current["access_token"]),
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200

    still_ok = await client.get("/api/v1/me", headers=auth_headers(current["access_token"]))
    assert still_ok.status_code == 200

    kicked = await device_client.get("/api/v1/me", headers=auth_headers(other["access_token"]))
    assert kicked.status_code == 401


async def test_password_change_requires_correct_current_password(client):
    current = await register_user(client)
    response = await client.post(
        "/api/v1/auth/password/change",
        headers=auth_headers(current["access_token"]),
        json={"current_password": "Wrong-pass-999", "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 400
