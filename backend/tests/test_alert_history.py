"""Tests for the Alert History feature.

Covers:
- /api/alerts/scan logging into alert_history (with dedupe by position_id+type+level+day)
- /api/alerts/history read shape + move/current_price computation
- /api/alerts/history DELETE (all + single, 404 semantics)
- Auth (401 without Bearer)
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://options-buyback.preview.emergentagent.com").rstrip("/")

ADMIN_EMAIL = "admin@optionsdesk.com"
ADMIN_PASSWORD = "admin123"


# ---------- fixtures ----------
@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def aapl_position(auth):
    """Find (or ensure) the admin AAPL covered_call position."""
    r = requests.get(f"{BASE_URL}/api/positions", headers=auth, timeout=30)
    assert r.status_code == 200
    positions = r.json()
    aapl = next((p for p in positions if p["ticker"] == "AAPL"), None)
    assert aapl is not None, "Admin AAPL position missing – required for history tests"
    return aapl


@pytest.fixture(scope="module")
def spot(auth):
    r = requests.get(f"{BASE_URL}/api/quote/AAPL", headers=auth, timeout=30)
    assert r.status_code == 200
    return r.json()["price"]


def _put_position(auth, pos, **overrides):
    """Rebuild a full PositionInput payload from a serialized position + overrides."""
    keys = ["ticker", "strategy", "contracts", "strike", "expiry", "premium",
            "current_underlying", "current_option_price", "cost_basis",
            "gex_call_wall", "gex_put_wall", "gex_flip",
            "alert_upper", "alert_lower", "alerts_enabled", "opened_at", "notes"]
    body = {k: pos.get(k) for k in keys}
    body.update(overrides)
    r = requests.put(f"{BASE_URL}/api/positions/{pos['id']}", json=body, headers=auth, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- module-level teardown to restore demo state ----------
@pytest.fixture(scope="module", autouse=True)
def _cleanup(auth, aapl_position):
    yield
    # restore demo state
    try:
        requests.delete(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=30)
        _put_position(auth, aapl_position,
                      alerts_enabled=False, alert_upper=None, alert_lower=None)
    except Exception:
        pass


# ---------- tests ----------

class TestAlertHistoryAuth:
    def test_history_requires_auth(self):
        r = requests.get(f"{BASE_URL}/api/alerts/history", timeout=15)
        assert r.status_code == 401

    def test_clear_history_requires_auth(self):
        r = requests.delete(f"{BASE_URL}/api/alerts/history", timeout=15)
        assert r.status_code == 401

    def test_delete_one_requires_auth(self):
        r = requests.delete(f"{BASE_URL}/api/alerts/history/507f1f77bcf86cd799439011", timeout=15)
        assert r.status_code == 401


class TestAlertHistoryScanAndPersistence:
    def test_scan_creates_history_and_dedupes(self, auth, aapl_position, spot):
        # Arm alert so that BOTH sell (upper) and buyback (lower) trigger
        upper = round(spot - 5, 2)   # <= spot => sell triggers
        lower = round(spot + 5, 2)   # >= spot => buyback triggers

        _put_position(auth, aapl_position,
                      alerts_enabled=True, alert_upper=upper, alert_lower=lower)

        # Clear any pre-existing history so we start from a clean slate
        r = requests.delete(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=30)
        assert r.status_code == 200

        # First scan – should trigger both sell + buyback, thus create 2 rows
        r = requests.get(f"{BASE_URL}/api/alerts/scan", headers=auth, timeout=30)
        assert r.status_code == 200
        triggered = r.json()["triggered"]
        types = sorted({t["type"] for t in triggered if t["ticker"] == "AAPL"})
        assert "sell" in types and "buyback" in types, f"Expected both triggers, got {triggered}"

        # Read history
        r = requests.get(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=60)
        assert r.status_code == 200
        rows = r.json()
        aapl_rows = [x for x in rows if x["ticker"] == "AAPL"]
        assert len(aapl_rows) == 2, f"Expected 2 rows after scan, got {len(aapl_rows)}: {aapl_rows}"

        # Validate row shape
        for row in aapl_rows:
            for k in ["id", "ticker", "type", "level", "strategy", "strike", "expiry",
                      "price_at_trigger", "current_price", "move", "move_pct",
                      "triggered_at", "day"]:
                assert k in row, f"missing key {k} in row {row}"
            assert row["ticker"] == "AAPL"
            assert row["type"] in ("sell", "buyback")
            assert row["strategy"] == "covered_call"
            assert row["price_at_trigger"] is not None
            # current price should be live and non-null
            assert row["current_price"] is not None
            expected_move = round(row["current_price"] - row["price_at_trigger"], 2)
            assert row["move"] == expected_move
            if row["price_at_trigger"]:
                expected_pct = round((expected_move / row["price_at_trigger"]) * 100, 2)
                assert row["move_pct"] == expected_pct

        # Newest first
        ts = [r["triggered_at"] for r in rows]
        assert ts == sorted(ts, reverse=True), "History should be newest-first"

        # Second scan same day => dedupe (still 2 rows)
        r2 = requests.get(f"{BASE_URL}/api/alerts/scan", headers=auth, timeout=30)
        assert r2.status_code == 200
        r = requests.get(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=60)
        aapl_rows2 = [x for x in r.json() if x["ticker"] == "AAPL"]
        assert len(aapl_rows2) == 2, f"Dedupe failed: got {len(aapl_rows2)} rows on 2nd scan"

    def test_delete_single_history_row(self, auth):
        r = requests.get(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=60)
        rows = r.json()
        assert len(rows) >= 1
        hid = rows[0]["id"]
        r = requests.delete(f"{BASE_URL}/api/alerts/history/{hid}", headers=auth, timeout=30)
        assert r.status_code == 200
        assert r.json()["ok"] is True

        # Verify removed
        r = requests.get(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=60)
        ids = [x["id"] for x in r.json()]
        assert hid not in ids

    def test_delete_nonexistent_history_returns_404(self, auth):
        r = requests.delete(f"{BASE_URL}/api/alerts/history/507f1f77bcf86cd799439011",
                            headers=auth, timeout=30)
        assert r.status_code == 404

    def test_clear_history_deletes_all(self, auth):
        r = requests.delete(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=30)
        assert r.status_code == 200
        assert "deleted" in r.json()
        r = requests.get(f"{BASE_URL}/api/alerts/history", headers=auth, timeout=30)
        assert r.status_code == 200
        assert r.json() == []
