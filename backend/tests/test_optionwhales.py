"""Backend tests for OptionWhales data layer, GEX endpoint, and Price Alerts."""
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
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def other_headers():
    email = f"ow_other_{uuid.uuid4().hex[:6]}@optionsdesk.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "pw123456", "name": "Other"}, timeout=15)
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def aapl_position(admin_headers):
    lst = requests.get(f"{API}/positions", headers=admin_headers, timeout=15).json()
    for p in lst:
        if p["ticker"] == "AAPL" and p["strategy"] == "covered_call":
            return p
    payload = {
        "ticker": "AAPL", "strategy": "covered_call", "contracts": 1,
        "strike": 260.0, "expiry": _future(30), "premium": 4.0,
        "current_underlying": 250.0, "current_option_price": 1.5, "cost_basis": 240.0,
    }
    r = requests.post(f"{API}/positions", json=payload, headers=admin_headers, timeout=20)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- Quote ----------
class TestQuote:
    def test_quote_requires_auth(self):
        r = requests.get(f"{API}/quote/AAPL")
        assert r.status_code == 401

    def test_quote_aapl_live(self, admin_headers):
        r = requests.get(f"{API}/quote/AAPL", headers=admin_headers, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("symbol", "price", "change_percent", "last_trading_day"):
            assert k in d, f"missing {k}"
        assert d["symbol"] == "AAPL"
        assert isinstance(d["price"], (int, float)) and d["price"] > 0
        assert isinstance(d["change_percent"], str) and d["change_percent"].endswith("%")


# ---------- GEX ----------
class TestGEX:
    def test_gex_requires_auth(self, aapl_position):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/gex")
        assert r.status_code == 401

    def test_gex_404_other_user(self, aapl_position, other_headers):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/gex", headers=other_headers, timeout=30)
        assert r.status_code == 404

    def test_gex_real_values_persist(self, aapl_position, admin_headers):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/gex", headers=admin_headers, timeout=45)
        assert r.status_code == 200, r.text
        g = r.json()
        for k in ("session", "spot", "call_wall", "put_wall", "gamma_flip", "max_pain"):
            assert k in g, f"missing gex key {k}"
        # at least one of the walls / flip must be non-null (real data)
        assert any(g[k] is not None for k in ("call_wall", "put_wall", "gamma_flip")), g

        # verify persisted onto position
        lst = requests.get(f"{API}/positions", headers=admin_headers, timeout=15).json()
        me = next(p for p in lst if p["id"] == aapl_position["id"])
        # Any of the persisted GEX fields on position match returned values
        if g["call_wall"] is not None:
            assert me.get("gex_call_wall") == g["call_wall"]
        if g["put_wall"] is not None:
            assert me.get("gex_put_wall") == g["put_wall"]
        if g["gamma_flip"] is not None:
            assert me.get("gex_flip") == g["gamma_flip"]

    def test_levels_reflects_gex(self, aapl_position, admin_headers):
        # Levels endpoint should include persisted gex walls in resistances/supports and gex.note
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=45)
        assert r.status_code == 200, r.text
        lv = r.json()
        assert "gex" in lv
        # gex block should have flip and note
        gex = lv["gex"]
        # note should be present (per playbook — rounded flip to 2 decimals)
        assert isinstance(gex.get("note"), str) and len(gex["note"]) > 0
        if gex.get("gamma_flip") is not None:
            # rounded to 2 decimals in note
            assert f"{round(float(gex['gamma_flip']), 2)}" in gex["note"] or "gamma" in gex["note"].lower()
        # sell_strike_suggestion must NOT exceed call_wall materially (within one strike step of 5)
        cw = gex.get("call_wall")
        if cw is not None and lv.get("sell_strike_suggestion") is not None:
            assert lv["sell_strike_suggestion"] <= cw + 5.01, \
                f"sell_strike {lv['sell_strike_suggestion']} > call_wall {cw}"


# ---------- Alerts ----------
class TestAlertsPersistence:
    def test_alert_fields_roundtrip(self, aapl_position, admin_headers):
        S = float(aapl_position["current_underlying"])
        payload = {
            "ticker": aapl_position["ticker"], "strategy": aapl_position["strategy"],
            "contracts": aapl_position["contracts"], "strike": aapl_position["strike"],
            "expiry": aapl_position["expiry"], "premium": aapl_position["premium"],
            "current_underlying": S,
            "current_option_price": aapl_position.get("current_option_price"),
            "cost_basis": aapl_position.get("cost_basis"),
            # keep any existing gex values by not touching them; alert fields:
            "alert_upper": round(S + 100, 2),   # unreachable high to avoid stale trigger
            "alert_lower": round(S - 100, 2),   # unreachable low
            "alerts_enabled": True,
        }
        r = requests.put(f"{API}/positions/{aapl_position['id']}", json=payload, headers=admin_headers, timeout=20)
        assert r.status_code == 200, r.text
        saved = r.json()
        assert saved["alert_upper"] == payload["alert_upper"]
        assert saved["alert_lower"] == payload["alert_lower"]
        assert saved["alerts_enabled"] is True

        # confirm via list
        lst = requests.get(f"{API}/positions", headers=admin_headers, timeout=15).json()
        me = next(p for p in lst if p["id"] == aapl_position["id"])
        assert me["alert_upper"] == payload["alert_upper"]
        assert me["alerts_enabled"] is True


class TestAlertsScan:
    def test_scan_requires_auth(self):
        r = requests.get(f"{API}/alerts/scan")
        assert r.status_code == 401

    def test_scan_no_trigger_when_out_of_range(self, aapl_position, admin_headers):
        # ensure alerts set to unreachable bounds
        S = float(aapl_position["current_underlying"])
        payload = {
            "ticker": aapl_position["ticker"], "strategy": aapl_position["strategy"],
            "contracts": aapl_position["contracts"], "strike": aapl_position["strike"],
            "expiry": aapl_position["expiry"], "premium": aapl_position["premium"],
            "current_underlying": S,
            "current_option_price": aapl_position.get("current_option_price"),
            "cost_basis": aapl_position.get("cost_basis"),
            "alert_upper": 10000.0, "alert_lower": 0.01, "alerts_enabled": True,
        }
        requests.put(f"{API}/positions/{aapl_position['id']}", json=payload, headers=admin_headers, timeout=20)
        r = requests.get(f"{API}/alerts/scan", headers=admin_headers, timeout=45)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "checked_at" in d and "quotes" in d and "triggered" in d
        assert isinstance(d["triggered"], list)
        # should not trigger for this position
        for t in d["triggered"]:
            assert t["position_id"] != aapl_position["id"]
        # ticker present in quotes since alerts_enabled
        assert aapl_position["ticker"] in d["quotes"]

    def test_scan_triggers_sell_and_buyback(self, aapl_position, admin_headers):
        # get current live price
        q = requests.get(f"{API}/quote/{aapl_position['ticker']}", headers=admin_headers, timeout=30).json()
        price = float(q["price"])
        # set alert_upper BELOW price → sell should trigger; alert_lower ABOVE price → buyback should trigger
        payload = {
            "ticker": aapl_position["ticker"], "strategy": aapl_position["strategy"],
            "contracts": aapl_position["contracts"], "strike": aapl_position["strike"],
            "expiry": aapl_position["expiry"], "premium": aapl_position["premium"],
            "current_underlying": aapl_position["current_underlying"],
            "current_option_price": aapl_position.get("current_option_price"),
            "cost_basis": aapl_position.get("cost_basis"),
            "alert_upper": round(price - 1, 2),
            "alert_lower": round(price + 1, 2),
            "alerts_enabled": True,
        }
        r = requests.put(f"{API}/positions/{aapl_position['id']}", json=payload, headers=admin_headers, timeout=20)
        assert r.status_code == 200
        try:
            r2 = requests.get(f"{API}/alerts/scan", headers=admin_headers, timeout=45)
            assert r2.status_code == 200
            d = r2.json()
            mine = [t for t in d["triggered"] if t["position_id"] == aapl_position["id"]]
            assert mine, f"expected triggers for {aapl_position['id']}: {d}"
            types = {t["type"] for t in mine}
            assert "sell" in types
            assert "buyback" in types
            for t in mine:
                for k in ("position_id", "ticker", "type", "price", "level", "message"):
                    assert k in t
                assert t["ticker"] == aapl_position["ticker"]
                assert isinstance(t["message"], str) and t["ticker"] in t["message"]
        finally:
            # Restore to safe non-triggering state (per playbook note)
            restore = {
                "ticker": aapl_position["ticker"], "strategy": aapl_position["strategy"],
                "contracts": aapl_position["contracts"], "strike": aapl_position["strike"],
                "expiry": aapl_position["expiry"], "premium": aapl_position["premium"],
                "current_underlying": aapl_position["current_underlying"],
                "current_option_price": aapl_position.get("current_option_price"),
                "cost_basis": aapl_position.get("cost_basis"),
                "alert_upper": None, "alert_lower": None, "alerts_enabled": False,
            }
            requests.put(f"{API}/positions/{aapl_position['id']}", json=restore, headers=admin_headers, timeout=20)

    def test_scan_skips_when_disabled(self, aapl_position, admin_headers):
        # After restore, scan should yield no triggered items for this position
        r = requests.get(f"{API}/alerts/scan", headers=admin_headers, timeout=45)
        assert r.status_code == 200
        for t in r.json()["triggered"]:
            assert t["position_id"] != aapl_position["id"]
