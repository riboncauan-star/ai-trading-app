"""マルチデバイス想定のテスト。

同一アカウントで 2 端末からログインし、双方が独立したセッションを保持したまま
同一のサーバーデータを参照できること（フェーズ1の Definition of Done）を確認する。
"""

from __future__ import annotations

from sqlalchemy import select

from app.models.auth_session import AuthSession
from tests.conftest import DEFAULT_EMAIL, auth_headers, login_user, register_user


async def test_two_devices_hold_independent_sessions(client, device_client, db_session):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    assert pc["session_id"] != phone["session_id"]
    assert pc["refresh_token"] != phone["refresh_token"]

    sessions = (await db_session.execute(select(AuthSession))).scalars().all()
    assert len(sessions) == 2
    assert {session.device_label for session in sessions} == {"pc-chrome", "phone-safari"}
    assert all(session.revoked_at is None for session in sessions)


async def test_both_devices_read_the_same_user_data(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    pc_me = await client.get("/api/v1/me", headers=auth_headers(pc["access_token"]))
    phone_me = await device_client.get("/api/v1/me", headers=auth_headers(phone["access_token"]))

    assert pc_me.status_code == phone_me.status_code == 200
    assert pc_me.json()["id"] == phone_me.json()["id"] == pc["user"]["id"]

    pc_rule = await client.get("/api/v1/rules/default", headers=auth_headers(pc["access_token"]))
    phone_rule = await device_client.get(
        "/api/v1/rules/default", headers=auth_headers(phone["access_token"])
    )
    assert pc_rule.json() == phone_rule.json()


async def test_logout_on_one_device_does_not_affect_the_other(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    logout = await client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(pc["access_token"]),
        json={"refresh_token": pc["refresh_token"]},
    )
    assert logout.status_code == 200

    assert (await client.get("/api/v1/me", headers=auth_headers(pc["access_token"]))).status_code == 401
    phone_me = await device_client.get("/api/v1/me", headers=auth_headers(phone["access_token"]))
    assert phone_me.status_code == 200


async def test_logout_all_devices_revokes_every_session(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    response = await client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(pc["access_token"]),
        json={"all_devices": True},
    )
    assert response.status_code == 200

    for token, http in ((pc["access_token"], client), (phone["access_token"], device_client)):
        assert (await http.get("/api/v1/me", headers=auth_headers(token))).status_code == 401


async def test_sessions_endpoint_lists_all_devices(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    await login_user(device_client, device_label="phone-safari")

    response = await client.get(
        "/api/v1/me/sessions", headers=auth_headers(pc["access_token"])
    )
    assert response.status_code == 200
    sessions = response.json()

    assert {session["device_label"] for session in sessions} == {"pc-chrome", "phone-safari"}
    current = [session for session in sessions if session["is_current"]]
    assert len(current) == 1
    assert current[0]["id"] == pc["session_id"]


async def test_user_can_revoke_another_device_remotely(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    response = await client.delete(
        f"/api/v1/me/sessions/{phone['session_id']}", headers=auth_headers(pc["access_token"])
    )
    assert response.status_code == 200

    assert (
        await device_client.get("/api/v1/me", headers=auth_headers(phone["access_token"]))
    ).status_code == 401
    assert (
        await client.get("/api/v1/me", headers=auth_headers(pc["access_token"]))
    ).status_code == 200


async def test_cannot_revoke_a_session_of_another_user(client, device_client):
    owner = await register_user(client, device_label="pc-chrome")
    intruder = await register_user(
        device_client, email="intruder@example.com", device_label="attacker"
    )

    response = await device_client.delete(
        f"/api/v1/me/sessions/{owner['session_id']}",
        headers=auth_headers(intruder["access_token"]),
    )
    assert response.status_code == 404

    assert (
        await client.get("/api/v1/me", headers=auth_headers(owner["access_token"]))
    ).status_code == 200


async def test_users_cannot_read_each_others_rules(client, device_client):
    owner = await register_user(client)
    intruder = await register_user(device_client, email="intruder@example.com")

    owner_rule = await client.get(
        "/api/v1/rules/default", headers=auth_headers(owner["access_token"])
    )
    intruder_rule = await device_client.get(
        "/api/v1/rules/default", headers=auth_headers(intruder["access_token"])
    )

    assert owner_rule.status_code == intruder_rule.status_code == 200
    assert owner_rule.json()["id"] != intruder_rule.json()["id"]
    owner_categories = {item["category_id"] for item in owner_rule.json()["items"]}
    intruder_categories = {item["category_id"] for item in intruder_rule.json()["items"]}
    assert owner_categories.isdisjoint(intruder_categories)


async def test_refresh_on_one_device_keeps_the_other_usable(client, device_client):
    pc = await register_user(client, device_label="pc-chrome")
    phone = await login_user(device_client, device_label="phone-safari")

    rotated = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": pc["refresh_token"]}
    )
    assert rotated.status_code == 200

    phone_refresh = await device_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": phone["refresh_token"]}
    )
    assert phone_refresh.status_code == 200
    assert phone_refresh.json()["session_id"] == phone["session_id"]

    me = await device_client.get(
        "/api/v1/me", headers=auth_headers(phone_refresh.json()["access_token"])
    )
    assert me.status_code == 200
    assert me.json()["email"] == DEFAULT_EMAIL
