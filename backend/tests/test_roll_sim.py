"""Tests for roll simulator (POST /positions/{pid}/roll-sim) and IV-aware levels."""
import os
import uuid
from datetime import date, timedelta

import pytest
import requests

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "https://options-buyback.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@optionsdesk.com"
ADMIN_PASSWORD = "admin123"


def _future(days):
    return (date.today() + timedelta(days=days)).isoformat()


@pytest.fixture(scope="module")
def admin_headers():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def other_headers():
    email = f"rollsim_other_{uuid.uuid4().hex[:6]}@optionsdesk.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "pw123456", "name": "Other"}, timeout=15)
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def aapl_cc(admin_headers):
    lst = requests.get(f"{API}/positions", headers=admin_headers, timeout=15).json()
    for p in lst:
        if p["ticker"] == "AAPL" and p["strategy"] == "covered_call" and p.get("cost_basis") == 280 and p.get("strike") == 310.0:
            return p
    # fallback
    for p in lst:
        if p["ticker"] == "AAPL" and p["strategy"] == "covered_call":
            return p
    pytest.skip("Admin AAPL covered_call not present")


# -------- Auth / ownership --------
class TestRollSimAuth:
    def test_requires_auth(self, aapl_cc):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim",
                          json={"new_strike": 330, "new_expiry": _future(60)})
        assert r.status_code in (401, 403)

    def test_404_for_other_user(self, aapl_cc, other_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim",
                          headers=other_headers,
                          json={"new_strike": 330, "new_expiry": _future(60)}, timeout=30)
        assert r.status_code == 404


# -------- Date validation --------
class TestRollSimValidation:
    def test_past_expiry_rejected(self, aapl_cc, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": _future(-5)}, timeout=30)
        assert r.status_code == 400
        assert "future" in r.json()["detail"].lower()

    def test_today_expiry_rejected(self, aapl_cc, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": date.today().isoformat()}, timeout=30)
        assert r.status_code == 400
        assert "future" in r.json()["detail"].lower()

    def test_malformed_expiry_rejected(self, aapl_cc, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": "not-a-date"}, timeout=30)
        assert r.status_code == 400


# -------- Shape / math --------
class TestRollSimShape:
    def test_full_payload(self, aapl_cc, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": "2026-10-17"}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ["current_strike", "current_dte", "buyback_cost", "new_strike", "new_expiry",
                  "new_dte", "new_premium", "net_roll", "net_roll_total", "is_credit",
                  "total_net_credit", "new_breakeven", "breakeven_label",
                  "new_max_profit_total", "max_profit_label",
                  "iv_current_pct", "iv_new_pct", "priced_with", "contracts"]:
            assert k in d, f"missing {k}"
        # covered_call math sanity
        assert d["current_strike"] == aapl_cc["strike"]
        assert d["new_strike"] == 330
        assert d["breakeven_label"] == "Stock breakeven"
        assert d["max_profit_label"] == "Max profit if assigned"
        # net_roll == new_prem - buyback
        assert abs(d["net_roll"] - (d["new_premium"] - d["buyback_cost"])) < 0.02
        # net_roll_total = net_roll * contracts * 100
        assert abs(d["net_roll_total"] - d["net_roll"] * d["contracts"] * 100) < 0.5
        # is_credit consistent with sign
        assert d["is_credit"] == (d["net_roll"] >= 0)
        # priced_with is IV or HV
        assert d["priced_with"] in ("IV", "HV")

    def test_higher_strike_higher_credit(self, aapl_cc, admin_headers):
        """Rolling to a higher strike (same expiry) should yield a smaller premium hence
        possibly more debit; rolling out+up further in time can flip to credit.
        Just verify math consistency between two calls."""
        r1 = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                           json={"new_strike": 330, "new_expiry": _future(120)}, timeout=60).json()
        r2 = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                           json={"new_strike": 310, "new_expiry": _future(120)}, timeout=60).json()
        # Same expiry, lower strike should have higher premium → higher net_roll
        assert r2["new_premium"] > r1["new_premium"]
        assert r2["net_roll"] > r1["net_roll"]

    def test_breakeven_formula_covered_call(self, aapl_cc, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_cc['id']}/roll-sim", headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": "2026-10-17"}, timeout=60).json()
        # new_breakeven = cost_basis - total_net_credit
        cost_basis = float(aapl_cc["cost_basis"])
        expected_be = round(cost_basis - r["total_net_credit"], 2)
        assert abs(r["new_breakeven"] - expected_be) < 0.02
        # new_max_profit_total = (new_strike - basis + total_net_credit) * contracts * 100
        expected_mp = round((r["new_strike"] - cost_basis + r["total_net_credit"]) * r["contracts"] * 100, 2)
        assert abs(r["new_max_profit_total"] - expected_mp) < 1.0


# -------- IV present in /levels --------
class TestLevelsIV:
    def test_levels_iv_used(self, aapl_cc, admin_headers):
        r = requests.get(f"{API}/positions/{aapl_cc['id']}/levels", headers=admin_headers, timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert "priced_with" in d and d["priced_with"] in ("IV", "HV")
        if d["priced_with"] == "IV":
            assert isinstance(d["iv_used_pct"], (int, float))
            assert 1 < d["iv_used_pct"] < 300


# -------- Regression on existing endpoints --------
class TestRegression:
    def test_positions_list(self, admin_headers):
        r = requests.get(f"{API}/positions", headers=admin_headers, timeout=20)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_quote(self, admin_headers):
        r = requests.get(f"{API}/quote/AAPL", headers=admin_headers, timeout=30)
        assert r.status_code == 200
        assert "price" in r.json()

    def test_alerts_scan(self, admin_headers):
        r = requests.get(f"{API}/alerts/scan", headers=admin_headers, timeout=60)
        assert r.status_code == 200
        assert "triggered" in r.json()

    def test_alerts_history(self, admin_headers):
        r = requests.get(f"{API}/alerts/history", headers=admin_headers, timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)
