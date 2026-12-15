from fastapi.testclient import TestClient

from tests.conftest import auth_headers, signup_user


def test_signup_creates_inventory_and_rejects_duplicate_email(client: TestClient):
    resp = client.post(
        "/v1/auth/signup",
        json={
            "fname": "Alice",
            "lname": "Smith",
            "email": "Alice@Example.com",
            "password": "VerySecurePassword123!",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 900
    assert body["access_token"]
    assert body["refresh_token"]
    assert "password_hash" not in resp.text

    inv_resp = client.get("/v1/users/me/inventory", headers=auth_headers(body["access_token"]))
    assert inv_resp.status_code == 200
    assert inv_resp.json()["inventory_id"] > 0

    dup_resp = client.post(
        "/v1/auth/signup",
        json={
            "fname": "Alice",
            "lname": "Dup",
            "email": "alice@example.com",
            "password": "VerySecurePassword123!",
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "EMAIL_TAKEN"


def test_login_invalid_credentials_and_rate_limiting(client: TestClient):
    signup_user(client, "bob@example.com", password="CorrectPassword123!")

    # Case-insensitive email login works
    ok_resp = client.post(
        "/v1/auth/login",
        json={"email": "BOB@EXAMPLE.COM", "password": "CorrectPassword123!"},
    )
    assert ok_resp.status_code == 200

    # Unknown email and wrong password return the exact same error code and message
    unknown_resp = client.post(
        "/v1/auth/login",
        json={"email": "nobody@example.com", "password": "SomePassword123!"},
    )
    assert unknown_resp.status_code == 401
    assert unknown_resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

    for _ in range(5):
        bad_resp = client.post(
            "/v1/auth/login",
            json={"email": "bob@example.com", "password": "WrongPassword!"},
        )
        assert bad_resp.status_code == 401
        assert bad_resp.json()["error"]["code"] == "INVALID_CREDENTIALS"
        assert bad_resp.json()["error"]["message"] == unknown_resp.json()["error"]["message"]

    # 6th attempt is rate-limited
    limited_resp = client.post(
        "/v1/auth/login",
        json={"email": "bob@example.com", "password": "CorrectPassword123!"},
    )
    assert limited_resp.status_code == 429
    assert limited_resp.json()["error"]["code"] == "RATE_LIMITED"


def test_refresh_rotation_reuse_detection_and_logout(client: TestClient):
    user = signup_user(client, "carol@example.com")
    first_refresh = user["tokens"]["refresh_token"]

    # Rotate refresh token
    rot_resp = client.post("/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert rot_resp.status_code == 200
    second_tokens = rot_resp.json()
    second_refresh = second_tokens["refresh_token"]
    assert second_refresh != first_refresh

    # Reusing the old revoked refresh token fails and revokes all user refresh tokens
    reuse_resp = client.post("/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert reuse_resp.status_code == 401

    # Now even the newly rotated refresh token is revoked due to reuse detection
    after_reuse_resp = client.post("/v1/auth/refresh", json={"refresh_token": second_refresh})
    assert after_reuse_resp.status_code == 401

    # Re-login and test logout
    login_resp = client.post(
        "/v1/auth/login",
        json={"email": "carol@example.com", "password": "StrongPass123!"},
    )
    assert login_resp.status_code == 200
    fresh_tokens = login_resp.json()

    logout_resp = client.post(
        "/v1/auth/logout",
        headers=auth_headers(fresh_tokens["access_token"]),
        json={"refresh_token": fresh_tokens["refresh_token"]},
    )
    assert logout_resp.status_code == 204

    refresh_after_logout = client.post(
        "/v1/auth/refresh",
        json={"refresh_token": fresh_tokens["refresh_token"]},
    )
    assert refresh_after_logout.status_code == 401


def test_malformed_json_and_signup_validation_errors(client: TestClient):
    bad_json = client.post(
        "/v1/auth/signup",
        content="{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["error"]["code"] == "BAD_REQUEST"

    short_pw = client.post(
        "/v1/auth/signup",
        json={"fname": "A", "lname": "B", "email": "a@example.com", "password": "short"},
    )
    assert short_pw.status_code == 422
    assert short_pw.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_current_user_profile(client: TestClient):
    assert client.get("/v1/users/me").status_code == 401

    user = signup_user(client, "Me@Example.com", fname="Jane", lname="Doe")
    resp = client.get("/v1/users/me", headers=user["headers"])
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "me@example.com"
    assert data["fname"] == "Jane"
    assert data["lname"] == "Doe"
    assert "password_hash" not in data
