"""Backend API tests for Options Desk."""
import os
import uuid
from datetime import date, timedelta

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://options-buyback.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@optionsdesk.com"
ADMIN_PASSWORD = "admin123"


# -------- Fixtures --------
@pytest.fixture(scope="session")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "access_token" in data and data["user"]["email"] == ADMIN_EMAIL
    return data["access_token"]


@pytest.fixture(scope="session")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def new_user():
    email = f"test_user_{uuid.uuid4().hex[:8]}@optionsdesk.com"
    password = "testpass123"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": password, "name": "Test User"}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    return {"email": email, "password": password, "token": data["access_token"], "id": data["user"]["id"]}


@pytest.fixture(scope="session")
def user_headers(new_user):
    return {"Authorization": f"Bearer {new_user['token']}", "Content-Type": "application/json"}


# -------- Auth tests --------
class TestAuth:
    def test_register_returns_token(self, new_user):
        assert new_user["token"] and len(new_user["token"]) > 20

    def test_register_duplicate_fails(self, new_user):
        r = requests.post(f"{API}/auth/register", json={"email": new_user["email"], "password": "x123456", "name": "dup"})
        assert r.status_code == 400

    def test_admin_login(self, admin_token):
        assert admin_token

    def test_invalid_login(self):
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrongpass"})
        assert r.status_code == 401

    def test_me_requires_auth(self):
        r = requests.get(f"{API}/auth/me")
        assert r.status_code == 401

    def test_me_returns_user(self, admin_headers):
        r = requests.get(f"{API}/auth/me", headers=admin_headers)
        assert r.status_code == 200
        assert r.json()["email"] == ADMIN_EMAIL

    def test_positions_requires_auth(self):
        r = requests.get(f"{API}/positions")
        assert r.status_code == 401


# -------- Positions CRUD --------
def _future(days):
    return (date.today() + timedelta(days=days)).isoformat()


class TestPositionsCRUD:
    created_ids = []

    def test_create_covered_call(self, user_headers):
        payload = {
            "ticker": "aapl",
            "strategy": "covered_call",
            "contracts": 2,
            "strike": 200.0,
            "expiry": _future(30),
            "premium": 5.00,
            "current_underlying": 190.0,
            "current_option_price": 1.00,
            "cost_basis": 180.0,
        }
        r = requests.post(f"{API}/positions", json=payload, headers=user_headers)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ticker"] == "AAPL"
        assert "id" in d and "analysis" in d
        a = d["analysis"]
        assert a["moneyness"] == "OTM"
        assert a["dte"] > 0
        # 80% captured (5 -> 1) so with dte>3 signal should be BUY BACK & SELL AGAIN
        assert a["signal"]["label"] == "BUY BACK & SELL AGAIN"
        assert a["pct_captured"] == 80.0
        assert a["covered"] is not None
        assert a["covered"]["cost_basis"] == 180.0
        TestPositionsCRUD.created_ids.append(d["id"])

    def test_list_positions_scoped(self, user_headers, admin_headers):
        r = requests.get(f"{API}/positions", headers=user_headers)
        assert r.status_code == 200
        user_positions = r.json()
        assert any(p["ticker"] == "AAPL" for p in user_positions)
        # admin should not see this user's positions
        r2 = requests.get(f"{API}/positions", headers=admin_headers)
        assert r2.status_code == 200
        admin_ids = {p["id"] for p in r2.json()}
        for pid in TestPositionsCRUD.created_ids:
            assert pid not in admin_ids

    def test_itm_short_call_rolls(self, user_headers):
        payload = {
            "ticker": "MSFT", "strategy": "covered_call", "contracts": 1,
            "strike": 400.0, "expiry": _future(5), "premium": 3.0,
            "current_underlying": 420.0, "current_option_price": 22.0, "cost_basis": 390.0,
        }
        r = requests.post(f"{API}/positions", json=payload, headers=user_headers)
        assert r.status_code == 200
        a = r.json()["analysis"]
        assert a["moneyness"] == "ITM"
        assert "ROLL" in a["signal"]["label"]
        TestPositionsCRUD.created_ids.append(r.json()["id"])

    def test_long_call_and_long_put(self, user_headers):
        for strat in ("long_call", "long_put"):
            payload = {
                "ticker": "SPY", "strategy": strat, "contracts": 1,
                "strike": 500.0, "expiry": _future(20), "premium": 4.0,
                "current_underlying": 495.0, "current_option_price": 3.0,
            }
            r = requests.post(f"{API}/positions", json=payload, headers=user_headers)
            assert r.status_code == 200, r.text
            a = r.json()["analysis"]
            assert a["signal"]["label"]
            assert a["pct_captured"] is None
            TestPositionsCRUD.created_ids.append(r.json()["id"])

    def test_update_position(self, user_headers):
        pid = TestPositionsCRUD.created_ids[0]
        payload = {
            "ticker": "AAPL", "strategy": "covered_call", "contracts": 3,
            "strike": 205.0, "expiry": _future(30), "premium": 5.0,
            "current_underlying": 190.0, "current_option_price": 1.0, "cost_basis": 180.0,
        }
        r = requests.put(f"{API}/positions/{pid}", json=payload, headers=user_headers)
        assert r.status_code == 200
        assert r.json()["contracts"] == 3
        assert r.json()["strike"] == 205.0

    def test_delete_position(self, user_headers):
        pid = TestPositionsCRUD.created_ids[-1]
        r = requests.delete(f"{API}/positions/{pid}", headers=user_headers)
        assert r.status_code == 200
        # verify removed from list
        r2 = requests.get(f"{API}/positions", headers=user_headers)
        assert all(p["id"] != pid for p in r2.json())

    def test_delete_other_user_position_forbidden(self, admin_headers):
        pid = TestPositionsCRUD.created_ids[0]
        r = requests.delete(f"{API}/positions/{pid}", headers=admin_headers)
        assert r.status_code == 404


# -------- AI Insights --------
class TestAI:
    def test_generate_insight(self, user_headers):
        # create a position first
        payload = {
            "ticker": "NVDA", "strategy": "covered_call", "contracts": 1,
            "strike": 150.0, "expiry": _future(20), "premium": 4.0,
            "current_underlying": 145.0, "current_option_price": 0.5, "cost_basis": 140.0,
        }
        r = requests.post(f"{API}/positions", json=payload, headers=user_headers)
        assert r.status_code == 200
        pid = r.json()["id"]
        r2 = requests.post(f"{API}/positions/{pid}/insights", headers=user_headers, timeout=90)
        assert r2.status_code == 200, r2.text
        data = r2.json()
        assert "insight" in data and isinstance(data["insight"], str) and len(data["insight"]) > 40


# -------- Quote (expected 400) --------
class TestQuote:
    def test_quote_endpoint_reachable(self, user_headers):
        # With Alpha Vantage key configured this may 200; without it 400. Either is acceptable.
        r = requests.get(f"{API}/quote/AAPL", headers=user_headers)
        assert r.status_code in (200, 400)
