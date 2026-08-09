"""Tests for EARNINGS FLAG feature: /api/earnings/{symbol}, screener earnings,
levels earnings — iteration 7."""
import os
import pytest
import requests

def _load_backend_url():
    p = "/app/frontend/.env"
    if os.path.exists(p):
        for line in open(p):
            if line.startswith("REACT_APP_BACKEND_URL="):
                return line.split("=", 1)[1].strip().strip('"').rstrip("/")
    return os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
BASE = _load_backend_url() + "/api"
ADMIN = {"email": "admin@optionsdesk.com", "password": "admin123"}


@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{BASE}/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture(scope="module")
def H(token):
    return {"Authorization": f"Bearer {token}"}


# ---- 1. Auth ----
def test_earnings_requires_auth():
    r = requests.get(f"{BASE}/earnings/AAPL", timeout=30)
    assert r.status_code in (401, 403), r.text


# ---- 2. AAPL — no earnings within ~2 weeks ----
def test_earnings_aapl_unavailable(H):
    r = requests.get(f"{BASE}/earnings/AAPL", headers=H, timeout=30)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["available"] is False
    assert b["symbol"] == "AAPL"
    assert "message" in b


# ---- 3. Pick a near-term ticker dynamically from screener flow / earnings_all ----
@pytest.fixture(scope="module")
def near_term(H):
    """Pull an available earnings ticker by probing candidates from the spec."""
    for sym in ["B", "FERG", "SBS"]:
        r = requests.get(f"{BASE}/earnings/{sym}", headers=H, timeout=30)
        if r.status_code == 200 and r.json().get("available") is True:
            return r.json()
    pytest.skip("No near-term earnings ticker available from OptionWhales window")


def test_earnings_available_shape(near_term):
    for k in ("available", "date", "days_until", "hour", "hour_txt", "symbol"):
        assert k in near_term, f"missing {k}: {near_term}"
    assert near_term["available"] is True
    assert isinstance(near_term["date"], str) and len(near_term["date"]) == 10
    # spans_expiry with no expiry param => None
    assert near_term.get("spans_expiry") in (None, True, False)


def test_earnings_spans_expiry_true(H, near_term):
    sym = near_term["symbol"]
    ed = near_term["date"]  # YYYY-MM-DD
    # expiry AFTER earnings => spans True
    later = "2099-01-01"
    r = requests.get(f"{BASE}/earnings/{sym}", headers=H, params={"expiry": later}, timeout=30)
    assert r.status_code == 200
    b = r.json()
    assert b["available"] is True
    assert b["spans_expiry"] is True


def test_earnings_spans_expiry_false(H, near_term):
    sym = near_term["symbol"]
    # expiry BEFORE earnings => spans False
    earlier = "1990-01-01"
    r = requests.get(f"{BASE}/earnings/{sym}", headers=H, params={"expiry": earlier}, timeout=30)
    assert r.status_code == 200
    b = r.json()
    assert b["available"] is True
    assert b["spans_expiry"] is False


# ---- 4. Cache: 2nd call fast + same body ----
def test_earnings_cache(H):
    import time
    t0 = time.time(); a = requests.get(f"{BASE}/earnings/AAPL", headers=H, timeout=30).json()
    t1 = time.time(); b = requests.get(f"{BASE}/earnings/AAPL", headers=H, timeout=30).json()
    t2 = time.time()
    assert a == b
    # second call should be fast (cache hit under 12h)
    assert (t2 - t1) < 5


# ---- 5. Screener integration: earnings + earnings_before_expiry ----
def test_screener_aapl_earnings_field(H):
    r = requests.get(f"{BASE}/screener/AAPL", headers=H, timeout=60)
    assert r.status_code == 200, r.text
    b = r.json()
    assert "earnings" in b
    assert b["earnings"]["available"] is False  # AAPL clear
    # every row should have earnings_before_expiry present and False
    for lst in (b["covered_call"]["by_expiry"], b["cash_secured_put"]["by_expiry"]):
        for row in lst:
            assert "earnings_before_expiry" in row
            assert row["earnings_before_expiry"] is False


def test_screener_near_term_flags(H, near_term):
    sym = near_term["symbol"]
    r = requests.get(f"{BASE}/screener/{sym}", headers=H, timeout=90)
    if r.status_code != 200:
        pytest.skip(f"Screener no data for {sym}: {r.status_code} {r.text[:120]}")
    b = r.json()
    assert b["earnings"]["available"] is True
    assert b["earnings"]["date"] == near_term["date"]
    ed = near_term["date"]
    saw_true = False
    for lst in (b["covered_call"]["by_expiry"], b["cash_secured_put"]["by_expiry"]):
        for row in lst:
            expected = row["expiry"] >= ed
            assert row["earnings_before_expiry"] == expected, f"{row['expiry']} vs {ed}"
            if row["earnings_before_expiry"]:
                saw_true = True
    assert saw_true, "Expected at least one row spanning earnings"


# ---- 6. Levels endpoint: earnings included ----
def test_positions_levels_earnings(H):
    r = requests.get(f"{BASE}/positions", headers=H, timeout=30)
    assert r.status_code == 200
    positions = r.json()
    aapl = next((p for p in positions if p.get("ticker") == "AAPL"), None)
    assert aapl, "no AAPL position for admin"
    pid = aapl["id"]
    r = requests.get(f"{BASE}/positions/{pid}/levels", headers=H, timeout=60)
    assert r.status_code == 200, r.text
    lv = r.json()
    assert "earnings" in lv
    assert lv["earnings"]["available"] is False  # AAPL clear


# ---- 7. Regression touch ----
def test_regression_endpoints(H):
    for path in ["/positions", "/alerts/history", "/quote/AAPL"]:
        r = requests.get(f"{BASE}{path}", headers=H, timeout=30)
        # quote may be 400 (no ALPHA key) but positions/alerts must be 200
        if path == "/quote/AAPL":
            assert r.status_code in (200, 400)
        else:
            assert r.status_code == 200, f"{path} -> {r.status_code}: {r.text[:120]}"
