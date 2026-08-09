"""Tests for the new Emergent Google session auth alongside JWT email/password auth."""
import os
import requests
import pytest

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") if os.environ.get("REACT_APP_BACKEND_URL") else None
if not BASE_URL:
    # fall back to frontend env
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
                break

ADMIN_EMAIL = "admin@optionsdesk.com"
ADMIN_PASSWORD = "admin123"


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "access_token" in data and data["user"]["email"] == ADMIN_EMAIL
    return data["access_token"]


# ---------------- Email/password regression ----------------
class TestEmailPasswordAuth:
    def test_login_success(self, admin_token):
        assert isinstance(admin_token, str) and len(admin_token) > 20

    def test_login_invalid(self):
        r = requests.post(f"{BASE_URL}/api/auth/login",
                          json={"email": ADMIN_EMAIL, "password": "wrong"}, timeout=15)
        assert r.status_code == 401

    def test_me_with_bearer(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/auth/me",
                         headers={"Authorization": f"Bearer {admin_token}"}, timeout=15)
        assert r.status_code == 200
        body = r.json()
        assert body["email"] == ADMIN_EMAIL
        assert body["role"] == "admin"
        assert "picture" in body  # field must be present (can be None)

    def test_me_without_creds_401(self):
        r = requests.get(f"{BASE_URL}/api/auth/me", timeout=15)
        assert r.status_code == 401

    def test_register_new_user(self):
        import uuid
        email = f"test_google_auth_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{BASE_URL}/api/auth/register",
                          json={"email": email, "password": "pw123456", "name": "Test"}, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["user"]["email"] == email
        assert "access_token" in data

    def test_positions_requires_auth(self):
        r = requests.get(f"{BASE_URL}/api/positions", timeout=15)
        assert r.status_code == 401

    def test_positions_with_jwt(self, admin_token):
        r = requests.get(f"{BASE_URL}/api/positions",
                         headers={"Authorization": f"Bearer {admin_token}"}, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ---------------- Google session contract ----------------
class TestGoogleSession:
    def test_missing_session_id_returns_400(self):
        r = requests.post(f"{BASE_URL}/api/auth/session", timeout=20)
        assert r.status_code == 400
        assert "X-Session-ID" in (r.json().get("detail") or "")

    def test_invalid_session_id_returns_401(self):
        r = requests.post(f"{BASE_URL}/api/auth/session",
                          headers={"X-Session-ID": "definitely-not-a-real-session-id-xyz"},
                          timeout=25)
        # Provider will reject -> 401. 502 acceptable if provider is unreachable.
        assert r.status_code in (401, 502)


# ---------------- Logout ----------------
class TestLogout:
    def test_logout_without_creds_ok(self):
        r = requests.post(f"{BASE_URL}/api/auth/logout", timeout=15)
        assert r.status_code == 200
        assert r.json() == {"ok": True}

    def test_logout_with_bearer_ok(self, admin_token):
        r = requests.post(f"{BASE_URL}/api/auth/logout",
                          headers={"Authorization": f"Bearer {admin_token}"}, timeout=15)
        assert r.status_code == 200
        # Admin JWT should still work after (JWT is stateless)
        me = requests.get(f"{BASE_URL}/api/auth/me",
                          headers={"Authorization": f"Bearer {admin_token}"}, timeout=15)
        assert me.status_code == 200
