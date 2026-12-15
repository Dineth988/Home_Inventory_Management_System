from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_login_rate_limiter
from app.core.config import get_settings
from app.db.session import dispose_engines, init_db
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_inventory.db"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-suite-0123456789")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "14")
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "5")
    monkeypatch.setenv("LOGIN_WINDOW_MINUTES", "15")

    get_settings.cache_clear()
    get_login_rate_limiter.cache_clear()
    init_db()

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    dispose_engines()
    get_login_rate_limiter.cache_clear()
    get_settings.cache_clear()


def signup_user(
    client: TestClient,
    email: str,
    password: str = "StrongPass123!",
    fname: str = "Test",
    lname: str = "User",
) -> dict[str, Any]:
    resp = client.post(
        "/v1/auth/signup",
        json={"fname": fname, "lname": lname, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    tokens = resp.json()
    inv_resp = client.get("/v1/users/me/inventory", headers=auth_headers(tokens["access_token"]))
    assert inv_resp.status_code == 200, inv_resp.text
    return {
        "email": email.lower(),
        "tokens": tokens,
        "headers": auth_headers(tokens["access_token"]),
        "inventory": inv_resp.json(),
    }


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
