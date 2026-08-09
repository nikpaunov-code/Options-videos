"""Backend tests for the new /positions/{pid}/levels endpoint, GEX persistence and greeks."""
import os
import uuid
from datetime import date, timedelta

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://options-buyback.preview.emergentagent.com").rstrip("/")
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
def other_user_headers():
    email = f"levels_other_{uuid.uuid4().hex[:6]}@optionsdesk.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "pw123456", "name": "Other"}, timeout=15)
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def aapl_position(admin_headers):
    """Create/reuse an AAPL covered_call for admin so we hit the shared 6h Alpha Vantage cache."""
    # try to reuse an existing AAPL covered_call to avoid extra API waste
    lst = requests.get(f"{API}/positions", headers=admin_headers, timeout=15).json()
    for p in lst:
        if p["ticker"] == "AAPL" and p["strategy"] == "covered_call":
            return p
    payload = {
        "ticker": "AAPL", "strategy": "covered_call", "contracts": 1,
        "strike": 260.0, "expiry": _future(30), "premium": 4.0,
        "current_underlying": 250.0, "current_option_price": 1.5, "cost_basis": 240.0,
    }
    r = requests.post(f"{API}/positions", json=payload, headers=admin_headers, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- Auth / ownership ----------
class TestLevelsAuth:
    def test_requires_auth(self, aapl_position):
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels")
        assert r.status_code == 401

    def test_404_for_other_user(self, aapl_position, other_user_headers):
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=other_user_headers, timeout=30)
        assert r.status_code == 404


# ---------- Shape / content ----------
class TestLevelsShape:
    def test_levels_returns_full_payload(self, aapl_position, admin_headers):
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r.status_code == 200, r.text
        d = r.json()
        # top-level keys
        for k in ["as_of", "technicals", "pivots", "swing", "greeks",
                  "resistances", "supports", "sell_strike_suggestion",
                  "buyback_level", "gex", "recommendations"]:
            assert k in d, f"missing key {k}"
        t = d["technicals"]
        for k in ["sma20", "sma50", "sma200", "rsi", "atr", "hist_vol_pct",
                  "bb_upper", "bb_lower", "trend",
                  "expected_move_1sigma", "expected_move_pct"]:
            assert k in t, f"missing technical {k}"
        g = d["greeks"]
        for k in ["delta", "gamma", "prob_itm"]:
            assert k in g
        assert isinstance(d["resistances"], list)
        assert isinstance(d["supports"], list)
        assert isinstance(d["recommendations"], list) and len(d["recommendations"]) >= 1
        # covered_call → should contain a 'sell' recommendation
        types = [r_["type"] for r_ in d["recommendations"]]
        assert "sell" in types
        assert "buyback" in types
        sell = next(r_ for r_ in d["recommendations"] if r_["type"] == "sell")
        buyback = next(r_ for r_ in d["recommendations"] if r_["type"] == "buyback")
        assert sell["level"] is not None
        assert buyback["level"] is not None

    def test_caching_second_call_fast(self, aapl_position, admin_headers):
        """Second call within 6h should be served from Mongo cache — no rate-limit failure."""
        import time
        t0 = time.time()
        r1 = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r1.status_code == 200
        r2 = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r2.status_code == 200
        # both must return technicals with same as_of
        assert r1.json()["as_of"] == r2.json()["as_of"]


# ---------- GEX persistence + blending ----------
class TestGEXBlending:
    def test_gex_inputs_persist_and_blend(self, aapl_position, admin_headers):
        # Grab current price to construct sensible GEX walls
        S = float(aapl_position["current_underlying"])
        call_wall = round(S + 10, 2)
        put_wall = round(S - 10, 2)
        flip = round(S - 2, 2)  # place flip just below → "above flip → positive gamma"

        payload = {
            "ticker": aapl_position["ticker"], "strategy": aapl_position["strategy"],
            "contracts": aapl_position["contracts"], "strike": aapl_position["strike"],
            "expiry": aapl_position["expiry"], "premium": aapl_position["premium"],
            "current_underlying": S,
            "current_option_price": aapl_position.get("current_option_price"),
            "cost_basis": aapl_position.get("cost_basis"),
            "gex_call_wall": call_wall, "gex_put_wall": put_wall, "gex_flip": flip,
        }
        r = requests.put(f"{API}/positions/{aapl_position['id']}", json=payload, headers=admin_headers, timeout=20)
        assert r.status_code == 200, r.text
        saved = r.json()
        assert saved["gex_call_wall"] == call_wall
        assert saved["gex_put_wall"] == put_wall
        assert saved["gex_flip"] == flip

        r2 = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r2.status_code == 200, r2.text
        lv = r2.json()
        assert call_wall in lv["resistances"], f"call_wall {call_wall} not in resistances {lv['resistances']}"
        assert put_wall in lv["supports"], f"put_wall {put_wall} not in supports {lv['supports']}"
        # sell_strike is influenced by call_wall (cap logic + strike rounding). Allow within one strike step (5).
        assert lv["sell_strike_suggestion"] <= call_wall + 5.01, \
            f"sell_strike {lv['sell_strike_suggestion']} materially above call_wall {call_wall}"
        # gamma flip note present
        assert lv["gex"]["gamma_flip"] == flip
        assert isinstance(lv["gex"]["note"], str) and "gamma" in lv["gex"]["note"].lower()

    def test_deep_itm_greeks(self, admin_headers):
        # A deeply-ITM call: strike far below spot
        payload = {
            "ticker": "AAPL", "strategy": "covered_call", "contracts": 1,
            "strike": 50.0, "expiry": _future(30), "premium": 200.0,
            "current_underlying": 250.0, "current_option_price": 200.0, "cost_basis": 100.0,
        }
        r = requests.post(f"{API}/positions", json=payload, headers=admin_headers, timeout=15)
        assert r.status_code == 200
        pid = r.json()["id"]
        try:
            lv = requests.get(f"{API}/positions/{pid}/levels", headers=admin_headers, timeout=45).json()
            g = lv["greeks"]
            assert g["prob_itm"] >= 95, g
            assert g["delta"] >= 0.9, g
        finally:
            requests.delete(f"{API}/positions/{pid}", headers=admin_headers)

    def test_far_otm_greeks(self, admin_headers):
        payload = {
            "ticker": "AAPL", "strategy": "covered_call", "contracts": 1,
            "strike": 900.0, "expiry": _future(20), "premium": 0.05,
            "current_underlying": 250.0, "current_option_price": 0.05, "cost_basis": 100.0,
        }
        r = requests.post(f"{API}/positions", json=payload, headers=admin_headers, timeout=15)
        assert r.status_code == 200
        pid = r.json()["id"]
        try:
            lv = requests.get(f"{API}/positions/{pid}/levels", headers=admin_headers, timeout=45).json()
            g = lv["greeks"]
            assert g["prob_itm"] <= 5, g
            assert g["delta"] <= 0.15, g
        finally:
            requests.delete(f"{API}/positions/{pid}", headers=admin_headers)


# ---------- RSI recommendations ----------
class TestRecommendationLevels:
    def test_recommendation_contains_sell_and_buyback_levels(self, aapl_position, admin_headers):
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        sell = [x for x in recs if x["type"] == "sell"]
        buyback = [x for x in recs if x["type"] == "buyback"]
        assert sell and sell[0]["level"] is not None
        assert buyback and buyback[0]["level"] is not None


# ---------- AI insight references levels ----------
class TestAIInsightLevels:
    def test_insight_contains_levels_section(self, aapl_position, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/insights", headers=admin_headers, timeout=90)
        assert r.status_code == 200, r.text
        text = r.json().get("insight", "")
        assert isinstance(text, str) and len(text) > 100
        low = text.lower()
        assert "levels to watch" in low or "level" in low
