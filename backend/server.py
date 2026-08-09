from dotenv import load_dotenv
from pathlib import Path
import os

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Request, Depends, Response
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr, BeforeValidator, ConfigDict
from typing import List, Optional, Annotated, Any
from datetime import datetime, timezone, timedelta, date
from bson import ObjectId
import logging
import bcrypt
import jwt
import requests
from analysis_levels import compute_levels, bs_price, _hist_vol, black_scholes

# ---------------- DB ----------------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="Options Desk API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("optionsdesk")

JWT_ALGORITHM = "HS256"

# ---------------- Model helpers ----------------
def _to_str(v: Any) -> Any:
    if isinstance(v, ObjectId):
        return str(v)
    return v

PyObjectId = Annotated[str, BeforeValidator(_to_str)]

# ---------------- Auth helpers ----------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

def get_jwt_secret() -> str:
    return os.environ["JWT_SECRET"]

def create_access_token(user_id: str, email: str) -> str:
    payload = {"sub": user_id, "email": email,
               "exp": datetime.now(timezone.utc) + timedelta(days=7), "type": "access"}
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    if not token:
        token = request.cookies.get("session_token")
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    # 1) Emergent Google session token (looked up in user_sessions)
    sess = await db.user_sessions.find_one({"session_token": token})
    if sess:
        expires_at = sess.get("expires_at")
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at and expires_at < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Session expired")
        user = await db.users.find_one({"_id": ObjectId(sess["user_id"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["_id"] = str(user["_id"])
        user.pop("password_hash", None)
        return user

    # 2) JWT (email/password users)
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["_id"] = str(user["_id"])
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ---------------- Schemas ----------------
class RegisterInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str = "Trader"

class LoginInput(BaseModel):
    email: EmailStr
    password: str

class PositionInput(BaseModel):
    ticker: str
    strategy: str  # covered_call | cash_secured_put | long_call | long_put
    contracts: int = Field(ge=1)
    strike: float
    expiry: str  # YYYY-MM-DD
    premium: float  # per share credit(received) or debit(paid)
    current_underlying: float
    current_option_price: Optional[float] = None
    cost_basis: Optional[float] = None  # underlying entry price (for covered call)
    gex_call_wall: Optional[float] = None
    gex_put_wall: Optional[float] = None
    gex_flip: Optional[float] = None
    alert_upper: Optional[float] = None
    alert_lower: Optional[float] = None
    alerts_enabled: Optional[bool] = False
    opened_at: Optional[str] = None
    notes: Optional[str] = ""

# ---------------- Analysis engine ----------------
SHORT_STRATEGIES = {"covered_call", "cash_secured_put"}
CALL_STRATEGIES = {"covered_call", "long_call"}

def compute_analysis(p: dict) -> dict:
    strategy = p["strategy"]
    is_short = strategy in SHORT_STRATEGIES
    is_call = strategy in CALL_STRATEGIES
    mult = p["contracts"] * 100
    S = float(p["current_underlying"])
    K = float(p["strike"])
    premium = float(p["premium"])

    intrinsic = max(0.0, S - K) if is_call else max(0.0, K - S)

    # days to expiry
    try:
        exp = datetime.strptime(p["expiry"], "%Y-%m-%d").date()
        dte = (exp - date.today()).days
    except Exception:
        dte = 0

    mark = p.get("current_option_price")
    estimated = mark is None
    if mark is None:
        mark = round(intrinsic, 2)  # conservative estimate when no live/entered mark
    mark = float(mark)
    extrinsic = max(0.0, mark - intrinsic)

    # moneyness
    if is_call:
        itm = S > K
    else:
        itm = S < K
    if abs(S - K) / K < 0.005:
        moneyness = "ATM"
    else:
        moneyness = "ITM" if itm else "OTM"

    # P/L on the option leg
    if is_short:
        option_pl = (premium - mark) * mult
        max_profit = premium * mult
        pct_captured = ((premium - mark) / premium) if premium > 0 else 0.0
    else:
        option_pl = (mark - premium) * mult
        max_profit = None
        pct_captured = None

    # Covered call whole-position economics
    covered = None
    if strategy == "covered_call" and p.get("cost_basis") is not None:
        basis = float(p["cost_basis"])
        stock_pl = (S - basis) * mult
        premium_credit = premium * mult
        if_assigned = (K - basis + premium) * mult
        covered = {
            "cost_basis": basis,
            "stock_pl": round(stock_pl, 2),
            "premium_credit": round(premium_credit, 2),
            "total_pl_now": round(stock_pl + option_pl, 2),
            "profit_if_assigned": round(if_assigned, 2),
        }

    signal = compute_signal(strategy, is_short, is_call, itm, moneyness, dte, pct_captured, extrinsic, premium)

    return {
        "moneyness": moneyness,
        "itm": itm,
        "intrinsic_value": round(intrinsic, 2),
        "extrinsic_value": round(extrinsic, 2),
        "mark": round(mark, 2),
        "mark_estimated": estimated,
        "dte": dte,
        "option_pl": round(option_pl, 2),
        "max_profit": round(max_profit, 2) if max_profit is not None else None,
        "pct_captured": round(pct_captured * 100, 1) if pct_captured is not None else None,
        "buyback_cost": round(mark * mult, 2),
        "covered": covered,
        "signal": signal,
    }

def compute_signal(strategy, is_short, is_call, itm, moneyness, dte, pct_captured, extrinsic, premium):
    # For sold calls / puts: guidance on when to buy back and sell again
    if is_short:
        if pct_captured is not None and pct_captured >= 0.8 and dte > 3:
            return {"label": "BUY BACK & SELL AGAIN", "tone": "profit",
                    "reason": f"You've captured ~{round(pct_captured*100)}% of max premium. Buy the option back cheap to lock the gain, then sell a fresh contract to reset time decay."}
        if itm and dte <= 7:
            direction = "up & out" if is_call else "down & out"
            return {"label": f"ROLL {direction.upper()}", "tone": "loss",
                    "reason": f"Option is IN THE MONEY with only {dte} day(s) left — high assignment risk. Roll to a later expiry (and better strike) to avoid being called/put away."}
        if itm:
            return {"label": "MONITOR — ITM", "tone": "warning",
                    "reason": f"In the money with {dte} days left. Hold for now, but watch it. If it stays ITM near expiry, plan to roll."}
        if dte <= 5:
            return {"label": "LET EXPIRE / ROLL", "tone": "action",
                    "reason": f"Out of the money with {dte} day(s) left. Let it expire worthless to keep the full premium, then sell the next one."}
        return {"label": "HOLD", "tone": "hold",
                "reason": f"Out of the money with {dte} days and {round((extrinsic/premium)*100) if premium>0 else 0}% time value remaining. Let theta work — no action yet."}
    # Long options
    if itm:
        return {"label": "IN THE MONEY", "tone": "profit",
                "reason": f"Your long option is ITM with {dte} days left. Consider taking profit or selling to close if the move has played out."}
    if dte <= 7:
        return {"label": "TIME DECAY RISK", "tone": "loss",
                "reason": f"Out of the money with only {dte} day(s) left. Time decay is accelerating — decide to hold for a move or close to salvage value."}
    return {"label": "HOLD", "tone": "hold",
            "reason": f"Out of the money with {dte} days left. Needs the underlying to move toward your strike."}

def serialize_position(doc: dict) -> dict:
    d = dict(doc)
    d["id"] = str(d.pop("_id"))
    d.pop("user_id", None)
    d["analysis"] = compute_analysis(d)
    return d

# ---------------- Auth routes ----------------
@api_router.post("/auth/register")
async def register(body: RegisterInput):
    email = body.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    doc = {"email": email, "password_hash": hash_password(body.password),
           "name": body.name, "role": "user", "created_at": datetime.now(timezone.utc).isoformat()}
    res = await db.users.insert_one(doc)
    uid = str(res.inserted_id)
    token = create_access_token(uid, email)
    return {"access_token": token, "user": {"id": uid, "email": email, "name": body.name, "role": "user"}}

@api_router.post("/auth/login")
async def login(body: LoginInput):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    uid = str(user["_id"])
    token = create_access_token(uid, email)
    return {"access_token": token,
            "user": {"id": uid, "email": email, "name": user.get("name", "Trader"), "role": user.get("role", "user")}}

@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return {"id": user["_id"], "email": user["email"], "name": user.get("name", "Trader"),
            "role": user.get("role", "user"), "picture": user.get("picture")}

@api_router.post("/auth/session")
async def create_google_session(request: Request, response: Response):
    session_id = request.headers.get("X-Session-ID")
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing X-Session-ID header")
    try:
        r = requests.get("https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                         headers={"X-Session-ID": session_id}, timeout=15)
    except Exception:
        raise HTTPException(status_code=502, detail="Auth provider unavailable")
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    data = r.json()
    email = (data.get("email") or "").lower()
    if not email:
        raise HTTPException(status_code=401, detail="No email in session data")
    now = datetime.now(timezone.utc)
    existing = await db.users.find_one({"email": email})
    if existing:
        uid = str(existing["_id"])
        await db.users.update_one({"_id": existing["_id"]},
                                  {"$set": {"name": data.get("name", existing.get("name", "Trader")),
                                            "picture": data.get("picture")}})
    else:
        res = await db.users.insert_one({"email": email, "name": data.get("name", "Trader"),
                                         "picture": data.get("picture"), "role": "user",
                                         "auth": "google", "created_at": now.isoformat()})
        uid = str(res.inserted_id)
    token = data["session_token"]
    expires = now + timedelta(days=7)
    await db.user_sessions.insert_one({"user_id": uid, "session_token": token,
                                       "expires_at": expires.isoformat(), "created_at": now.isoformat()})
    response.set_cookie("session_token", token, httponly=True, secure=True,
                        samesite="none", path="/", max_age=7 * 24 * 3600)
    return {"access_token": token,
            "user": {"id": uid, "email": email, "name": data.get("name", "Trader"),
                     "picture": data.get("picture"), "role": "user"}}

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    token = token or request.cookies.get("session_token")
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}

# ---------------- Position routes ----------------
@api_router.get("/positions")
async def list_positions(user: dict = Depends(get_current_user)):
    docs = await db.positions.find({"user_id": user["_id"]}).sort("created_at", -1).to_list(500)
    return [serialize_position(d) for d in docs]

@api_router.post("/positions")
async def create_position(body: PositionInput, user: dict = Depends(get_current_user)):
    doc = body.model_dump()
    doc["ticker"] = doc["ticker"].upper().strip()
    doc["user_id"] = user["_id"]
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    if not doc.get("opened_at"):
        doc["opened_at"] = date.today().isoformat()
    res = await db.positions.insert_one(doc)
    saved = await db.positions.find_one({"_id": res.inserted_id})
    return serialize_position(saved)

@api_router.put("/positions/{pid}")
async def update_position(pid: str, body: PositionInput, user: dict = Depends(get_current_user)):
    existing = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not existing:
        raise HTTPException(status_code=404, detail="Position not found")
    upd = body.model_dump()
    upd["ticker"] = upd["ticker"].upper().strip()
    await db.positions.update_one({"_id": ObjectId(pid)}, {"$set": upd})
    saved = await db.positions.find_one({"_id": ObjectId(pid)})
    return serialize_position(saved)

@api_router.delete("/positions/{pid}")
async def delete_position(pid: str, user: dict = Depends(get_current_user)):
    res = await db.positions.delete_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Position not found")
    return {"ok": True}

# ---------------- OptionWhales data layer ----------------
OW_BASE = "https://api.optionwhales.io"

def _ow_headers():
    key = os.environ.get("OPTIONWHALES_API_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="Market data not configured (missing OptionWhales API key).")
    return {"X-API-Key": key}

def _ow_get(path: str, params: dict | None = None):
    r = requests.get(f"{OW_BASE}{path}", headers=_ow_headers(), params=params or {}, timeout=25)
    if r.status_code == 429:
        raise HTTPException(status_code=429, detail="Market data rate limit reached. Try again shortly.")
    if r.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Market data provider error ({r.status_code}).")
    try:
        return r.json()
    except Exception:
        raise HTTPException(status_code=502, detail="Bad response from market data provider.")

async def fetch_daily(symbol: str):
    """Daily OHLC (ascending) from OptionWhales, cached 6h in Mongo."""
    symbol = symbol.upper()
    cached = await db.market_cache.find_one({"symbol": symbol})
    now = datetime.now(timezone.utc)
    if cached:
        age = now - datetime.fromisoformat(cached["fetched_at"])
        if age < timedelta(hours=6) and cached.get("prices"):
            return cached["prices"]
    data = _ow_get(f"/v1/darkpool/daily-candles/{symbol}")
    candles = data.get("candles") if isinstance(data, dict) else None
    if not candles:
        if cached and cached.get("prices"):
            return cached["prices"]
        raise HTTPException(status_code=400, detail=f"No daily data for {symbol}.")
    prices = []
    for c in candles:
        d = datetime.fromtimestamp(c["t"] / 1000, tz=timezone.utc).date().isoformat()
        prices.append({"date": d, "open": float(c["o"]), "high": float(c["h"]),
                       "low": float(c["l"]), "close": float(c["c"]), "volume": float(c.get("v", 0))})
    prices.sort(key=lambda x: x["date"])
    await db.market_cache.update_one({"symbol": symbol},
                                     {"$set": {"symbol": symbol, "fetched_at": now.isoformat(), "prices": prices}},
                                     upsert=True)
    return prices

async def fetch_quote(symbol: str, max_age_min: int = 10):
    """Latest price from OptionWhales daily candle close, cached briefly for alert scans."""
    symbol = symbol.upper()
    cq = await db.quote_cache.find_one({"symbol": symbol})
    now = datetime.now(timezone.utc)
    if cq and (now - datetime.fromisoformat(cq["fetched_at"])) < timedelta(minutes=max_age_min):
        return cq["quote"]
    prices = await fetch_daily(symbol)
    if not prices:
        raise HTTPException(status_code=400, detail=f"No quote for {symbol}.")
    last = prices[-1]; prev = prices[-2] if len(prices) > 1 else last
    price = last["close"]
    chg = ((price - prev["close"]) / prev["close"] * 100) if prev["close"] else 0
    quote = {"symbol": symbol, "price": round(price, 2),
             "change_percent": f"{chg:+.2f}%", "last_trading_day": last["date"]}
    await db.quote_cache.update_one({"symbol": symbol},
                                    {"$set": {"symbol": symbol, "fetched_at": now.isoformat(), "quote": quote}},
                                    upsert=True)
    return quote

async def fetch_gex(symbol: str):
    """Real GEX levels (call wall / put wall / gamma flip / max pain) for the latest session."""
    symbol = symbol.upper()
    prices = await fetch_daily(symbol)
    session = prices[-1]["date"] if prices else "latest"
    data = _ow_get(f"/v1/gex/{session}/{symbol}/levels")

    def _lvl(v):
        if isinstance(v, dict):
            return v.get("strike")
        return v
    return {
        "session": data.get("session", session),
        "spot": data.get("spot"),
        "call_wall": _lvl(data.get("call_wall")),
        "put_wall": _lvl(data.get("put_wall")),
        "gamma_flip": data.get("gamma_flip"),
        "max_pain": data.get("max_pain"),
    }

def _interp_iv(term, dte):
    pts = sorted([(p["dte"], p["atm_iv"]) for p in term if p.get("atm_iv")], key=lambda x: x[0])
    if not pts:
        return None
    if dte <= pts[0][0]:
        return pts[0][1]
    if dte >= pts[-1][0]:
        return pts[-1][1]
    for i in range(1, len(pts)):
        if dte <= pts[i][0]:
            (d0, v0), (d1, v1) = pts[i - 1], pts[i]
            f = (dte - d0) / (d1 - d0) if d1 != d0 else 0
            return v0 + f * (v1 - v0)
    return pts[-1][1]

async def fetch_iv(symbol: str, dte: int):
    """ATM implied vol (decimal) interpolated at `dte` from OptionWhales term structure. None on failure."""
    symbol = symbol.upper()
    now = datetime.now(timezone.utc)
    c = await db.iv_cache.find_one({"symbol": symbol})
    term, atm = None, None
    if c and (now - datetime.fromisoformat(c["fetched_at"])) < timedelta(hours=6):
        term, atm = c.get("term", []), c.get("atm")
    else:
        try:
            data = _ow_get(f"/v1/volatility/{symbol}/term-structure")
            term = data.get("term_structure", []) or []
            atm = data.get("atm_iv")
            await db.iv_cache.update_one({"symbol": symbol},
                                         {"$set": {"symbol": symbol, "fetched_at": now.isoformat(), "term": term, "atm": atm}},
                                         upsert=True)
        except HTTPException:
            return None
    iv = _interp_iv(term or [], dte)
    return iv if iv else atm

@api_router.get("/quote/{symbol}")
async def get_quote(symbol: str, user: dict = Depends(get_current_user)):
    return await fetch_quote(symbol, max_age_min=1)

@api_router.post("/positions/{pid}/gex")
async def refresh_position_gex(pid: str, user: dict = Depends(get_current_user)):
    doc = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Position not found")
    gex = await fetch_gex(doc["ticker"])
    if gex["call_wall"] is None and gex["put_wall"] is None and gex["gamma_flip"] is None:
        raise HTTPException(status_code=400, detail=f"No GEX levels available for {doc['ticker']} yet (market may be closed).")
    await db.positions.update_one({"_id": ObjectId(pid)}, {"$set": {
        "gex_call_wall": gex["call_wall"], "gex_put_wall": gex["put_wall"], "gex_flip": gex["gamma_flip"]}})
    return gex

# ---------------- Price alerts ----------------
async def _log_alert(user_id, d, tkr, atype, price, level):
    today = date.today().isoformat()
    key = {"user_id": user_id, "position_id": str(d["_id"]), "type": atype, "level": level, "day": today}
    await db.alert_history.update_one(key, {"$setOnInsert": {
        **key, "ticker": tkr, "strategy": d.get("strategy"), "strike": d.get("strike"),
        "expiry": d.get("expiry"), "price_at_trigger": price,
        "triggered_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)

@api_router.get("/alerts/scan")
async def scan_alerts(user: dict = Depends(get_current_user)):
    docs = await db.positions.find({"user_id": user["_id"], "alerts_enabled": True}).to_list(500)
    docs = [d for d in docs if d.get("alert_upper") is not None or d.get("alert_lower") is not None]
    triggered, quotes = [], {}
    for d in docs:
        tkr = d["ticker"]
        try:
            if tkr not in quotes:
                quotes[tkr] = (await fetch_quote(tkr, max_age_min=10))["price"]
            price = quotes[tkr]
        except HTTPException:
            continue
        up, lo = d.get("alert_upper"), d.get("alert_lower")
        if up is not None and price >= up:
            triggered.append({"position_id": str(d["_id"]), "ticker": tkr, "type": "sell",
                              "price": price, "level": up,
                              "message": f"{tkr} hit ${price} — reached your upper level (${up}). Sell / roll calls into this zone."})
            await _log_alert(user["_id"], d, tkr, "sell", price, up)
        if lo is not None and price <= lo:
            triggered.append({"position_id": str(d["_id"]), "ticker": tkr, "type": "buyback",
                              "price": price, "level": lo,
                              "message": f"{tkr} dropped to ${price} — reached your buy-back level (${lo}). Close short calls cheap, then sell again."})
            await _log_alert(user["_id"], d, tkr, "buyback", price, lo)
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "quotes": quotes, "triggered": triggered}

@api_router.get("/alerts/history")
async def alert_history(user: dict = Depends(get_current_user)):
    logs = await db.alert_history.find({"user_id": user["_id"]}).sort("triggered_at", -1).to_list(300)
    quotes = {}
    out = []
    for lg in logs:
        tkr = lg["ticker"]
        cur = None
        try:
            if tkr not in quotes:
                quotes[tkr] = (await fetch_quote(tkr, max_age_min=30))["price"]
            cur = quotes[tkr]
        except HTTPException:
            cur = None
        p0 = lg.get("price_at_trigger")
        move = round(cur - p0, 2) if (cur is not None and p0) else None
        move_pct = round((move / p0) * 100, 2) if (move is not None and p0) else None
        out.append({
            "id": str(lg["_id"]), "ticker": tkr, "type": lg["type"], "level": lg["level"],
            "strategy": lg.get("strategy"), "strike": lg.get("strike"), "expiry": lg.get("expiry"),
            "price_at_trigger": p0, "current_price": cur, "move": move, "move_pct": move_pct,
            "triggered_at": lg["triggered_at"], "day": lg.get("day"),
        })
    return out

@api_router.delete("/alerts/history")
async def clear_alert_history(user: dict = Depends(get_current_user)):
    res = await db.alert_history.delete_many({"user_id": user["_id"]})
    return {"deleted": res.deleted_count}

@api_router.delete("/alerts/history/{hid}")
async def delete_alert_history(hid: str, user: dict = Depends(get_current_user)):
    res = await db.alert_history.delete_one({"_id": ObjectId(hid), "user_id": user["_id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="History item not found")
    return {"ok": True}

# ---------------- Earnings calendar ----------------
async def _earnings_all():
    now = datetime.now(timezone.utc)
    c = await db.earnings_cache.find_one({"symbol": "__ALL__"})
    if c and (now - datetime.fromisoformat(c["fetched_at"])) < timedelta(hours=12):
        return c.get("results", [])
    try:
        data = _ow_get("/v1/earnings/current")
    except HTTPException:
        return c.get("results", []) if c else []
    slim = [{"symbol": r.get("symbol"), "date": r.get("earningsDate"),
             "days_until": r.get("daysUntil"), "hour": r.get("hour")}
            for r in (data.get("results") or []) if r.get("symbol")]
    await db.earnings_cache.update_one({"symbol": "__ALL__"},
                                       {"$set": {"symbol": "__ALL__", "fetched_at": now.isoformat(), "results": slim}},
                                       upsert=True)
    return slim

async def fetch_earnings(symbol: str):
    symbol = symbol.upper()
    for r in await _earnings_all():
        if (r.get("symbol") or "").upper() == symbol:
            return r
    return None

def _earnings_flag(e: dict | None, expiry: str | None):
    if not e or not e.get("date"):
        return {"available": False}
    hour_txt = {"bmo": "before open", "amc": "after close"}.get(e.get("hour"), e.get("hour") or "")
    spans = None
    if expiry:
        try:
            spans = datetime.strptime(e["date"], "%Y-%m-%d").date() <= datetime.strptime(expiry, "%Y-%m-%d").date()
        except Exception:
            spans = None
    return {"available": True, "date": e["date"], "days_until": e.get("days_until"),
            "hour": e.get("hour"), "hour_txt": hour_txt, "spans_expiry": spans}

@api_router.get("/earnings/{symbol}")
async def get_earnings(symbol: str, expiry: str = None, user: dict = Depends(get_current_user)):
    e = await fetch_earnings(symbol)
    flag = _earnings_flag(e, expiry)
    if not flag["available"]:
        return {"available": False, "symbol": symbol.upper(),
                "message": "No earnings scheduled in the next ~2 weeks."}
    flag["symbol"] = symbol.upper()
    return flag

def _yahoo_daily(symbol: str):
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                     headers={"User-Agent": ua}, params={"range": "2y", "interval": "1d"}, timeout=20)
    res = (r.json().get("chart", {}).get("result") or [None])[0]
    if not res:
        return []
    ts = res.get("timestamp") or []
    closes = res.get("indicators", {}).get("quote", [{}])[0].get("close") or []
    out = []
    for t, c in zip(ts, closes):
        if c:
            out.append((datetime.fromtimestamp(t, tz=timezone.utc).date(), float(c)))
    out.sort(key=lambda x: x[0])
    return out

def _nasdaq_earnings_dates(symbol: str):
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    r = requests.get(f"https://api.nasdaq.com/api/company/{symbol}/earnings-surprise",
                     headers={"User-Agent": ua, "Accept": "application/json"}, timeout=20)
    rows = (r.json().get("data") or {}).get("earningsSurpriseTable", {}).get("rows") or []
    events = []
    for row in rows:
        ds = row.get("dateReported")
        if not ds:
            continue
        try:
            d = datetime.strptime(ds, "%m/%d/%Y").date()
        except Exception:
            continue
        surprise = row.get("percentageSurprise")
        try:
            surprise = float(surprise)
        except Exception:
            surprise = None
        events.append({"date": d.isoformat(), "eps_surprise_pct": surprise})
    return events

async def fetch_earnings_history(symbol: str, max_events: int = 6):
    symbol = symbol.upper()
    now = datetime.now(timezone.utc)
    c = await db.earnings_hist_cache.find_one({"symbol": symbol})
    if c and (now - datetime.fromisoformat(c["fetched_at"])) < timedelta(hours=24):
        return c["data"]
    try:
        dates = _nasdaq_earnings_dates(symbol)
        prices = _yahoo_daily(symbol)
    except Exception:
        dates, prices = [], []
    events = []
    if dates and prices:
        pdates = [p[0] for p in prices]
        closes = [p[1] for p in prices]
        for ev in dates:
            ed = datetime.strptime(ev["date"], "%Y-%m-%d").date()
            i = next((k for k, d in enumerate(pdates) if d >= ed), None)
            if i is None or i == 0:
                continue
            cands = []
            if i - 1 >= 0:
                cands.append((closes[i] - closes[i - 1]) / closes[i - 1])
            if i + 1 < len(closes):
                cands.append((closes[i + 1] - closes[i]) / closes[i])
            if not cands:
                continue
            move = max(cands, key=lambda x: abs(x))
            events.append({"date": ev["date"], "move_pct": round(move * 100, 2),
                           "abs_move_pct": round(abs(move) * 100, 2),
                           "eps_surprise_pct": ev.get("eps_surprise_pct")})
    events = events[:max_events]
    abs_moves = [e["abs_move_pct"] for e in events]
    data = {"symbol": symbol, "events": events,
            "avg_abs_move_pct": round(sum(abs_moves) / len(abs_moves), 2) if abs_moves else None,
            "max_abs_move_pct": max(abs_moves) if abs_moves else None,
            "count": len(events)}
    await db.earnings_hist_cache.update_one({"symbol": symbol},
                                            {"$set": {"symbol": symbol, "fetched_at": now.isoformat(), "data": data}},
                                            upsert=True)
    return data

@api_router.get("/earnings-history/{symbol}")
async def get_earnings_history(symbol: str, user: dict = Depends(get_current_user)):
    data = await fetch_earnings_history(symbol)
    if not data["events"]:
        return {"available": False, "symbol": symbol.upper(),
                "message": "No historical earnings-move data available."}
    return {"available": True, **data}

# ---------------- Options screener: best CC / CSP to sell ----------------
def _mid_price(c):
    b, a = c.get("bid"), c.get("ask")
    if b and a and a > 0:
        return (b + a) / 2
    return c.get("last_price")

def _best_short_contract(contracts, spot, dte, kind, max_delta, min_oi):
    best = None
    for c in contracts:
        if (c.get("open_interest") or 0) < min_oi:
            continue
        strike = c.get("strike")
        if strike is None:
            continue
        if kind == "call" and not (strike > spot):
            continue
        if kind == "put" and not (strike < spot):
            continue
        prem = _mid_price(c)
        if not prem or prem <= 0.02:
            continue
        delta = c.get("delta")
        iv = c.get("implied_volatility")
        if delta is None:
            if iv and iv > 0:
                delta = black_scholes(spot, strike, dte / 365.0, iv, kind == "call")["delta"]
            else:
                continue
        adelta = abs(delta)
        if adelta > max_delta or adelta < 0.03:
            continue
        yld = prem / spot if kind == "call" else prem / strike
        ann = yld * 365.0 / max(dte, 1)
        score = ann * (1 - adelta)
        row = {"expiry": c["expiration"], "dte": dte, "strike": strike, "type": kind,
               "premium": round(prem, 2), "delta": round(delta, 3),
               "assignment_prob_pct": round(adelta * 100, 1),
               "yield_pct": round(yld * 100, 2), "annualized_pct": round(ann * 100, 1),
               "oi": c.get("open_interest"), "bid": c.get("bid"), "ask": c.get("ask"),
               "occ": c.get("occ"), "iv_pct": round(iv * 100, 1) if iv else None,
               "collateral": round(spot if kind == "call" else strike, 2), "score": score}
        if best is None or score > best["score"]:
            best = row
    return best

@api_router.get("/screener/{symbol}")
async def screener(symbol: str, max_delta: float = 0.30, min_oi: int = 100,
                   user: dict = Depends(get_current_user)):
    symbol = symbol.upper().strip()
    now = datetime.now(timezone.utc)
    ck = {"symbol": symbol, "max_delta": max_delta, "min_oi": min_oi}
    cached = await db.screener_cache.find_one(ck)
    if cached and (now - datetime.fromisoformat(cached["fetched_at"])) < timedelta(hours=6):
        return cached["result"]

    exp_data = _ow_get(f"/v1/contracts/expiries/{symbol}")
    spot = exp_data.get("spot")
    exps = exp_data.get("expiries", []) or []
    if not spot or not exps:
        raise HTTPException(status_code=400, detail=f"No options data for {symbol}.")
    today = date.today()
    cand = []
    for e in exps:
        try:
            dte = (datetime.strptime(e["expiration"], "%Y-%m-%d").date() - today).days
        except Exception:
            continue
        if 7 <= dte <= 60:
            cand.append((e["expiration"], dte, e.get("total_oi", 0)))
    chosen = []
    for lo, hi in [(7, 14), (15, 25), (26, 38), (39, 52), (53, 60)]:
        bucket = [c for c in cand if lo <= c[1] <= hi]
        if bucket:
            bucket.sort(key=lambda x: -x[2])
            chosen.append(bucket[0])
    if not chosen and cand:
        cand.sort(key=lambda x: x[1])
        chosen = cand[:3]

    cc_by, csp_by = [], []
    for exp, dte, _oi in chosen:
        try:
            data = _ow_get(f"/v1/contracts/chain/{symbol}", {"expiry": exp, "min_oi": min_oi})
        except HTTPException:
            continue
        if data.get("spot"):
            spot = data["spot"]
        contracts = data.get("contracts", []) or []
        calls = [c for c in contracts if c.get("type") == "call"]
        puts = [c for c in contracts if c.get("type") == "put"]
        bc = _best_short_contract(calls, spot, dte, "call", max_delta, min_oi)
        bp = _best_short_contract(puts, spot, dte, "put", max_delta, min_oi)
        if bc:
            cc_by.append(bc)
        if bp:
            csp_by.append(bp)

    for lst in (cc_by, csp_by):
        lst.sort(key=lambda x: -x["annualized_pct"])

    # earnings flag per expiry (selling premium through earnings is risky)
    earn = await fetch_earnings(symbol)
    earn_date = earn.get("date") if earn else None
    for lst in (cc_by, csp_by):
        for r in lst:
            r["earnings_before_expiry"] = bool(earn_date and earn_date <= r["expiry"])

    best_cc = cc_by[0] if cc_by else None
    best_csp = csp_by[0] if csp_by else None

    rec = None
    pick = best_cc or best_csp
    if pick:
        rec = {"date": pick["expiry"], "dte": pick["dte"],
               "reason": f"{pick['dte']}-day expiry offers the best risk-adjusted premium — {pick['annualized_pct']}% annualized at only ~{pick['assignment_prob_pct']}% chance of finishing in the money (assignment)."}

    result = {"symbol": symbol, "spot": round(spot, 2), "as_of": now.isoformat(),
              "max_delta": max_delta, "min_oi": min_oi,
              "earnings": _earnings_flag(earn, None),
              "covered_call": {"best": best_cc, "by_expiry": cc_by},
              "cash_secured_put": {"best": best_csp, "by_expiry": csp_by},
              "recommended_expiry": rec}
    await db.screener_cache.update_one(ck, {"$set": {**ck, "fetched_at": now.isoformat(), "result": result}}, upsert=True)
    return result

# ---------------- Technical levels ----------------
@api_router.get("/positions/{pid}/levels")
async def position_levels(pid: str, user: dict = Depends(get_current_user)):
    doc = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Position not found")
    prices = await fetch_daily(doc["ticker"])
    a = compute_analysis(dict(doc))
    ctx = dict(doc)
    ctx["_dte"] = a["dte"]
    ctx["_mark"] = a["mark"]
    ctx["_iv"] = await fetch_iv(doc["ticker"], max(a["dte"], 1))
    lv = compute_levels(prices, ctx)
    lv["earnings"] = _earnings_flag(await fetch_earnings(doc["ticker"]), doc["expiry"])
    return lv

class RollSimInput(BaseModel):
    new_strike: float
    new_expiry: str

class RollCompareInput(BaseModel):
    candidates: List[RollSimInput]

async def _roll_math(doc: dict, new_strike: float, new_expiry: str, hv: float):
    S = float(doc["current_underlying"]); K = float(doc["strike"])
    strategy = doc["strategy"]
    is_call = strategy in CALL_STRATEGIES
    is_short = strategy in SHORT_STRATEGIES
    contracts = int(doc["contracts"]); mult = contracts * 100
    premium = float(doc["premium"])
    a = compute_analysis(dict(doc))
    cur_dte = max(a["dte"], 0)
    try:
        new_dte = (datetime.strptime(new_expiry, "%Y-%m-%d").date() - date.today()).days
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid new expiry date (use YYYY-MM-DD).")
    if new_dte <= 0:
        raise HTTPException(status_code=400, detail="New expiry must be in the future.")

    iv_cur = await fetch_iv(doc["ticker"], max(cur_dte, 1))
    iv_new = await fetch_iv(doc["ticker"], new_dte)
    vol_cur = iv_cur or hv
    vol_new = iv_new or hv
    priced_with = "IV" if (iv_cur and iv_new) else "HV"

    cur_mark = doc.get("current_option_price")
    if cur_mark is None:
        cur_mark = bs_price(S, K, max(cur_dte, 0) / 365.0, vol_cur, is_call)
    cur_mark = round(float(cur_mark), 2)
    new_prem = round(bs_price(S, new_strike, new_dte / 365.0, vol_new, is_call), 2)

    if is_short:
        net_roll = round(new_prem - cur_mark, 2)
        total_net_credit = round(premium - cur_mark + new_prem, 2)
        if is_call:
            basis = float(doc["cost_basis"]) if doc.get("cost_basis") is not None else S
            new_breakeven = round(basis - total_net_credit, 2)
            new_max_profit_total = round((new_strike - basis + total_net_credit) * mult, 2)
            be_label = "Stock breakeven"; mp_label = "Max profit if assigned"
        else:
            new_breakeven = round(new_strike - total_net_credit, 2)
            new_max_profit_total = round(total_net_credit * mult, 2)
            be_label = "Assignment breakeven"; mp_label = "Max profit (keep premium)"
    else:
        net_roll = round(cur_mark - new_prem, 2)
        total_net_credit = None
        new_breakeven = round(new_strike + new_prem, 2) if is_call else round(new_strike - new_prem, 2)
        new_max_profit_total = None
        be_label = "New breakeven"; mp_label = None

    return {
        "current_strike": K, "current_dte": cur_dte, "buyback_cost": cur_mark,
        "new_strike": new_strike, "new_expiry": new_expiry, "new_dte": new_dte,
        "new_premium": new_prem,
        "net_roll": net_roll, "net_roll_total": round(net_roll * mult, 2),
        "is_credit": net_roll >= 0,
        "total_net_credit": total_net_credit,
        "new_breakeven": new_breakeven, "breakeven_label": be_label,
        "new_max_profit_total": new_max_profit_total, "max_profit_label": mp_label,
        "iv_current_pct": round(iv_cur * 100, 1) if iv_cur else None,
        "iv_new_pct": round(iv_new * 100, 1) if iv_new else None,
        "priced_with": priced_with, "contracts": contracts,
    }

@api_router.post("/positions/{pid}/roll-sim")
async def roll_sim(pid: str, body: RollSimInput, user: dict = Depends(get_current_user)):
    doc = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Position not found")
    prices = await fetch_daily(doc["ticker"])
    hv = _hist_vol([p["close"] for p in prices])
    return await _roll_math(doc, body.new_strike, body.new_expiry, hv)

@api_router.post("/positions/{pid}/roll-compare")
async def roll_compare(pid: str, body: RollCompareInput, user: dict = Depends(get_current_user)):
    doc = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Position not found")
    if not body.candidates:
        raise HTTPException(status_code=400, detail="Provide at least one candidate.")
    if len(body.candidates) > 8:
        raise HTTPException(status_code=400, detail="Max 8 candidates per comparison.")
    prices = await fetch_daily(doc["ticker"])
    hv = _hist_vol([p["close"] for p in prices])
    results = []
    for c in body.candidates:
        try:
            results.append(await _roll_math(doc, c.new_strike, c.new_expiry, hv))
        except HTTPException as e:
            results.append({"new_strike": c.new_strike, "new_expiry": c.new_expiry, "error": e.detail})
    valid = [r for r in results if "error" not in r]
    best_credit_i = max(range(len(valid)), key=lambda i: valid[i]["net_roll_total"]) if valid else None
    # best breakeven: covered-call/csp lower breakeven = more protection; long higher = worse -> pick lowest for short
    best_be = min(valid, key=lambda r: r["new_breakeven"]) if valid else None
    best_credit_strike = valid[best_credit_i]["new_strike"] if best_credit_i is not None else None
    best_credit_exp = valid[best_credit_i]["new_expiry"] if best_credit_i is not None else None
    for r in valid:
        r["best_net_credit"] = (r["new_strike"] == best_credit_strike and r["new_expiry"] == best_credit_exp)
        r["best_breakeven"] = (best_be is not None and r["new_strike"] == best_be["new_strike"] and r["new_expiry"] == best_be["new_expiry"])
    return {"results": results}

# ---------------- Directional flow (OptionWhales) ----------------
def _flow_read(row: dict, strategy: str) -> str:
    bias = (row.get("direction_bias") or "neutral").lower()
    conf = row.get("intent_confidence") or 0
    short_call = strategy == "covered_call"
    csp = strategy == "cash_secured_put"
    if short_call:
        if bias == "bullish":
            return "Bullish flow — upward pressure raises the odds your calls go ITM. Avoid selling calls too close; be ready to roll up. If price spikes into your strike, buy back and re-sell higher."
        if bias == "bearish":
            return "Bearish flow — favorable for short calls. Theta works in your favor; hold or sell calls into strength. Good backdrop to let the current call decay before re-selling."
        return "Neutral flow — range-bound. Ideal for premium selling: let time decay work and re-sell around the same strikes."
    if csp:
        if bias == "bearish":
            return "Bearish flow — downside pressure raises assignment odds on your puts. Consider rolling down/out; buy back if price breaks support."
        if bias == "bullish":
            return "Bullish flow — favorable for short puts. Let them decay; re-sell on strength."
        return "Neutral flow — good for selling puts; collect premium in the range."
    # long options
    if bias == "bullish":
        return "Bullish flow supports long calls / pressures long puts."
    if bias == "bearish":
        return "Bearish flow supports long puts / pressures long calls."
    return "Neutral flow — no strong directional edge right now."

async def fetch_flow(symbol: str):
    """Latest directional-flow row for a ticker from OptionWhales (searches recent sessions). Cached 6h."""
    symbol = symbol.upper()
    now = datetime.now(timezone.utc)
    fc = await db.flow_cache.find_one({"symbol": symbol})
    if fc and (now - datetime.fromisoformat(fc["fetched_at"])) < timedelta(hours=6):
        return fc.get("row"), fc.get("session")
    prices = await fetch_daily(symbol)
    sessions = [p["date"] for p in reversed(prices[-5:])]
    found, sess = None, None
    for s in sessions:
        try:
            data = _ow_get(f"/v1/flow/{s}")
        except HTTPException:
            continue
        for r in (data.get("rankings") or []):
            if (r.get("ticker") or "").upper() == symbol:
                found, sess = r, data.get("session", s)
                break
        if found:
            break
    await db.flow_cache.update_one({"symbol": symbol},
                                   {"$set": {"symbol": symbol, "fetched_at": now.isoformat(), "row": found, "session": sess}},
                                   upsert=True)
    return found, sess

@api_router.get("/flow/{symbol}")
async def get_flow(symbol: str, strategy: str = "covered_call", user: dict = Depends(get_current_user)):
    row, sess = await fetch_flow(symbol)
    if not row:
        return {"available": False, "ticker": symbol.upper(),
                "message": "No directional-flow signal ranked for this ticker in recent sessions."}
    ks = []
    for k in (row.get("key_strikes") or "").split(";"):
        try:
            ks.append(float(k))
        except Exception:
            pass
    return {
        "available": True, "ticker": symbol.upper(), "session": sess,
        "intent_label": row.get("intent_label"),
        "intent_primary": row.get("intent_primary"),
        "intent_modifiers": row.get("intent_modifiers"),
        "direction_bias": row.get("direction_bias"),
        "confidence_pct": round((row.get("intent_confidence") or 0) * 100, 1),
        "net_delta": row.get("net_delta_last"),
        "net_gamma": row.get("net_gamma_last"),
        "short_term": (row.get("short_term_dominance") or 0) > 0.5,
        "long_dated_bias": row.get("long_dated_bias"),
        "key_strikes": ks[:6],
        "read": _flow_read(row, strategy),
    }

# ---------------- AI insights ----------------
@api_router.post("/positions/{pid}/insights")
async def position_insights(pid: str, user: dict = Depends(get_current_user)):
    doc = await db.positions.find_one({"_id": ObjectId(pid), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Position not found")
    pos = serialize_position(doc)
    a = pos["analysis"]
    # attach technical levels for grounded, price-specific advice
    levels_txt = ""
    try:
        prices = await fetch_daily(doc["ticker"])
        ctx = dict(doc); ctx["_dte"] = a["dte"]; ctx["_mark"] = a["mark"]; ctx["_iv"] = await fetch_iv(doc["ticker"], max(a["dte"], 1))
        lv = compute_levels(prices, ctx)
        t = lv["technicals"]; g = lv["greeks"]; rl = lv.get("roll")
        roll_line = ""
        if rl:
            roll_line = f"\n- Even-money roll: re-sell same ${rl['same_strike']} strike when stock ~${rl['sell_again_level']}; or roll to ${rl['roll_strike']} now for ~net-zero (buy-back cost ${rl['buyback_cost']})"
        levels_txt = f"""
TECHNICAL LEVELS (as of {lv['as_of']})
- Trend: {t['trend']}, RSI: {t['rsi']}, ATR: {t['atr']}, Hist vol: {t['hist_vol_pct']}%
- SMA20/50/200: {t['sma20']}/{t['sma50']}/{t['sma200']}
- Expected move to expiry (1 sigma): +/-{t['expected_move_1sigma']} ({t['expected_move_pct']}%)
- Resistance levels: {lv['resistances']}
- Support levels: {lv['supports']}
- Position greeks: delta {g['delta']}, gamma {g['gamma']}, probability ITM at expiry {g['prob_itm']}%
- Engine suggests: sell/roll calls near strike ${lv['sell_strike_suggestion']}, buy back if price reaches ${lv['buyback_level']}{roll_line}
- GEX: {lv['gex']['note'] or 'no user-supplied GEX levels'}"""
    except Exception:
        levels_txt = "\n(Technical levels unavailable - base advice on the position data only.)"

    prompt = f"""You are an experienced options strategist. Explain in plain English, in a concise, structured way, when and how the trader should manage this position - specifically the exact price levels to sell calls and to buy them back, and whether to roll, hold, or let it expire.

POSITION
- Ticker: {pos['ticker']}
- Strategy: {pos['strategy']}
- Contracts: {pos['contracts']}
- Strike: {pos['strike']}
- Expiry: {pos['expiry']} ({a['dte']} days left)
- Premium per share: {pos['premium']}
- Current underlying price: {pos['current_underlying']}
- Moneyness: {a['moneyness']}
- Intrinsic value: {a['intrinsic_value']}, Extrinsic (time) value: {a['extrinsic_value']}
- Current option P/L: {a['option_pl']}
- % of max premium captured: {a['pct_captured']}
- System signal: {a['signal']['label']} — {a['signal']['reason']}
{levels_txt}

Respond with 4 short sections using markdown headings:
### Where this stands
### Levels to watch
### What to do now
### The buy-back & sell-again plan
In "Levels to watch" cite the specific resistance/support prices and the sell-strike & buy-back prices above. Keep it under 260 words. Be specific about thresholds (e.g. capture 80%+ then roll). Do not give generic disclaimers."""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"],
                       session_id=f"insight-{pid}",
                       system_message="You are a precise, practical options trading coach.").with_model("anthropic", "claude-sonnet-4-6")
        reply = await chat.send_message(UserMessage(text=prompt))
        text = reply if isinstance(reply, str) else getattr(reply, "content", str(reply))
        return {"insight": text}
    except Exception as e:
        logger.exception("AI insight failed")
        raise HTTPException(status_code=500, detail=f"AI insight failed: {e}")

@api_router.get("/")
async def root():
    return {"message": "Options Desk API"}

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[os.environ.get("FRONTEND_URL", "http://localhost:3000"), "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@example.com").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        await db.users.insert_one({"email": admin_email, "password_hash": hash_password(admin_password),
                                   "name": "Admin", "role": "admin", "created_at": datetime.now(timezone.utc).isoformat()})
        logger.info("Seeded admin user")
    elif not verify_password(admin_password, existing["password_hash"]):
        await db.users.update_one({"email": admin_email}, {"$set": {"password_hash": hash_password(admin_password)}})

@app.on_event("shutdown")
async def shutdown():
    client.close()
