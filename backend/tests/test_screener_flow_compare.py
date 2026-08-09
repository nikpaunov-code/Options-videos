"""Iter-6 tests: Screener / Roll-Compare / Flow endpoints.

Uses admin@optionsdesk.com to hit REACT_APP_BACKEND_URL.
Admin AAPL covered_call (strike 310, exp 2026-09-19) must exist.
"""
import os
import pytest
import requests
from datetime import date, timedelta

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "https://options-buyback.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "admin@optionsdesk.com", "password": "admin123"}
OTHER = {"email": "trader_iter6@optionsdesk.com", "password": "trader123", "name": "Trader6"}


# ---------------- fixtures ----------------
@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="module")
def other_token():
    # try login, register if needed
    r = requests.post(f"{API}/auth/login", json={"email": OTHER["email"], "password": OTHER["password"]}, timeout=30)
    if r.status_code != 200:
        rr = requests.post(f"{API}/auth/register", json=OTHER, timeout=30)
        assert rr.status_code in (200, 201), rr.text
        r = requests.post(f"{API}/auth/login", json={"email": OTHER["email"], "password": OTHER["password"]}, timeout=30)
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def aapl_position(admin_headers):
    r = requests.get(f"{API}/positions", headers=admin_headers, timeout=30)
    assert r.status_code == 200
    for p in r.json():
        if p.get("ticker") == "AAPL" and p.get("strategy") == "covered_call":
            return p
    pytest.skip("No AAPL covered_call position for admin")


# ---------------- SCREENER ----------------
class TestScreener:
    def test_requires_auth(self):
        r = requests.get(f"{API}/screener/AAPL", timeout=30)
        assert r.status_code in (401, 403)

    def test_screener_aapl_30_shape(self, admin_headers):
        r = requests.get(f"{API}/screener/AAPL", headers=admin_headers, params={"max_delta": 0.30}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["symbol"] == "AAPL"
        assert isinstance(d.get("spot"), (int, float)) and d["spot"] > 0
        assert "recommended_expiry" in d
        assert "covered_call" in d and "cash_secured_put" in d
        cc = d["covered_call"]; csp = d["cash_secured_put"]
        assert "best" in cc and "by_expiry" in cc
        assert "best" in csp and "by_expiry" in csp
        spot = d["spot"]

        # covered calls: strikes ABOVE spot; assignment <= 30
        for row in cc["by_expiry"]:
            assert row["strike"] > spot, f"CC strike {row['strike']} not > spot {spot}"
            assert row["assignment_prob_pct"] <= 30 + 0.5
            for k in ("expiry", "dte", "strike", "premium", "delta",
                      "assignment_prob_pct", "yield_pct", "annualized_pct", "oi", "collateral"):
                assert k in row, f"missing {k} in cc row"

        # CSPs: strikes BELOW spot; assignment <= 30
        for row in csp["by_expiry"]:
            assert row["strike"] < spot, f"CSP strike {row['strike']} not < spot {spot}"
            assert row["assignment_prob_pct"] <= 30 + 0.5

        # recommended expiry populated when best exists
        if cc["best"] or csp["best"]:
            rec = d["recommended_expiry"]
            assert rec and "date" in rec and "dte" in rec and "reason" in rec

    def test_screener_max_delta_15_conservative(self, admin_headers):
        r15 = requests.get(f"{API}/screener/AAPL", headers=admin_headers, params={"max_delta": 0.15}, timeout=60)
        r40 = requests.get(f"{API}/screener/AAPL", headers=admin_headers, params={"max_delta": 0.40}, timeout=60)
        assert r15.status_code == 200
        assert r40.status_code == 200
        d15 = r15.json(); d40 = r40.json()
        for row in d15["covered_call"]["by_expiry"] + d15["cash_secured_put"]["by_expiry"]:
            assert row["assignment_prob_pct"] <= 15 + 0.5, row
        # 40 candidates typically higher yield than 15 (compare best cc annualized)
        cc15 = d15["covered_call"]["best"]; cc40 = d40["covered_call"]["best"]
        if cc15 and cc40:
            assert cc40["annualized_pct"] >= cc15["annualized_pct"] - 1e-6, (
                f"expected 0.40-run yield >= 0.15-run: {cc40['annualized_pct']} vs {cc15['annualized_pct']}"
            )

    def test_screener_invalid_ticker(self, admin_headers):
        r = requests.get(f"{API}/screener/ZZZZZZ", headers=admin_headers, params={"max_delta": 0.30}, timeout=60)
        assert r.status_code == 400
        assert "options" in (r.json().get("detail") or "").lower() or "no" in (r.json().get("detail") or "").lower()

    def test_screener_cached(self, admin_headers):
        import time
        t0 = time.time()
        r1 = requests.get(f"{API}/screener/AAPL", headers=admin_headers, params={"max_delta": 0.30}, timeout=60)
        t1 = time.time() - t0
        t0 = time.time()
        r2 = requests.get(f"{API}/screener/AAPL", headers=admin_headers, params={"max_delta": 0.30}, timeout=60)
        t2 = time.time() - t0
        assert r1.status_code == 200 and r2.status_code == 200
        assert r1.json() == r2.json()
        # 2nd call should be much faster (cache hit) but don't be too strict
        assert t2 < max(2.0, t1)


# ---------------- ROLL-COMPARE ----------------
class TestRollCompare:
    def test_requires_auth(self, aapl_position):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-compare",
                          json={"candidates": [{"new_strike": 315, "new_expiry": "2026-10-17"}]}, timeout=30)
        assert r.status_code in (401, 403)

    def test_ownership_404(self, other_token, aapl_position):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-compare",
                          headers={"Authorization": f"Bearer {other_token}"},
                          json={"candidates": [{"new_strike": 315, "new_expiry": "2026-10-17"}]}, timeout=30)
        assert r.status_code == 404

    def test_empty_candidates(self, admin_headers, aapl_position):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-compare",
                          headers=admin_headers, json={"candidates": []}, timeout=30)
        assert r.status_code == 400

    def test_too_many_candidates(self, admin_headers, aapl_position):
        cands = [{"new_strike": 300 + i, "new_expiry": "2026-10-17"} for i in range(9)]
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-compare",
                          headers=admin_headers, json={"candidates": cands}, timeout=30)
        assert r.status_code == 400

    def test_compare_flags(self, admin_headers, aapl_position):
        cands = [
            {"new_strike": 315, "new_expiry": "2026-10-17"},
            {"new_strike": 320, "new_expiry": "2026-10-17"},
            {"new_strike": 305, "new_expiry": "2026-11-21"},
            {"new_strike": 200, "new_expiry": "2020-01-01"},  # past-date -> error item
        ]
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-compare",
                          headers=admin_headers, json={"candidates": cands}, timeout=90)
        assert r.status_code == 200, r.text
        results = r.json()["results"]
        assert len(results) == 4
        # last item is an error stub; overall request still succeeds
        assert results[-1].get("error"), results[-1]
        valid = [x for x in results if "error" not in x]
        assert len(valid) == 3
        for row in valid:
            for k in ("net_roll_total", "new_breakeven", "new_max_profit_total", "is_credit",
                      "best_net_credit", "best_breakeven"):
                assert k in row, f"missing {k}"
        # exactly one best_net_credit, one best_breakeven flagged
        assert sum(1 for r in valid if r["best_net_credit"]) == 1
        assert sum(1 for r in valid if r["best_breakeven"]) == 1
        # best_net_credit is max net_roll_total
        best_net = max(valid, key=lambda x: x["net_roll_total"])
        flagged = next(r for r in valid if r["best_net_credit"])
        assert flagged["net_roll_total"] == best_net["net_roll_total"]
        # best_breakeven = lowest new_breakeven (covered call, short)
        best_be = min(valid, key=lambda x: x["new_breakeven"])
        flagged_be = next(r for r in valid if r["best_breakeven"])
        assert flagged_be["new_breakeven"] == best_be["new_breakeven"]


# ---------------- FLOW ----------------
class TestFlow:
    def test_requires_auth(self):
        r = requests.get(f"{API}/flow/AAPL", timeout=30)
        assert r.status_code in (401, 403)

    def test_flow_shape(self, admin_headers):
        r = requests.get(f"{API}/flow/AAPL", headers=admin_headers, params={"strategy": "covered_call"}, timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "available" in d
        if d["available"]:
            for k in ("ticker", "session", "intent_label", "direction_bias",
                      "confidence_pct", "key_strikes", "read"):
                assert k in d, f"missing {k}"
            assert isinstance(d["key_strikes"], list)
            assert isinstance(d["read"], str) and len(d["read"]) > 10
        else:
            assert d.get("ticker") == "AAPL"
            assert "message" in d

    def test_flow_read_differs_by_strategy(self, admin_headers):
        rc = requests.get(f"{API}/flow/AAPL", headers=admin_headers, params={"strategy": "covered_call"}, timeout=60)
        rp = requests.get(f"{API}/flow/AAPL", headers=admin_headers, params={"strategy": "cash_secured_put"}, timeout=60)
        rl = requests.get(f"{API}/flow/AAPL", headers=admin_headers, params={"strategy": "long_call"}, timeout=60)
        assert rc.status_code == rp.status_code == rl.status_code == 200
        dc, dp, dl = rc.json(), rp.json(), rl.json()
        if dc.get("available"):
            reads = {dc["read"], dp["read"], dl["read"]}
            # at least 2 distinct read strings across the three strategies
            assert len(reads) >= 2, reads


# ---------------- REGRESSION ----------------
class TestRegression:
    def test_positions_list(self, admin_headers):
        r = requests.get(f"{API}/positions", headers=admin_headers, timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_quote(self, admin_headers):
        r = requests.get(f"{API}/quote/AAPL", headers=admin_headers, timeout=30)
        assert r.status_code == 200

    def test_alerts_scan(self, admin_headers):
        r = requests.get(f"{API}/alerts/scan", headers=admin_headers, timeout=30)
        assert r.status_code == 200

    def test_alerts_history(self, admin_headers):
        r = requests.get(f"{API}/alerts/history", headers=admin_headers, timeout=30)
        assert r.status_code == 200

    def test_levels(self, admin_headers, aapl_position):
        r = requests.get(f"{API}/positions/{aapl_position['id']}/levels", headers=admin_headers, timeout=30)
        assert r.status_code == 200

    def test_roll_sim(self, admin_headers, aapl_position):
        r = requests.post(f"{API}/positions/{aapl_position['id']}/roll-sim",
                          headers=admin_headers,
                          json={"new_strike": 330, "new_expiry": "2026-10-17"}, timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert "net_roll_total" in d and "new_breakeven" in d
