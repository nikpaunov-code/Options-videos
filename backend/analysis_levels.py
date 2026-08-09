"""Technical-analysis + options-greeks levels engine for buy-back / sell-again recommendations."""
import math
from statistics import mean, pstdev


def _sma(vals, n):
    if len(vals) < n:
        return None
    return round(mean(vals[-n:]), 2)


def _rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    gains, losses = [], []
    for i in range(-n, 0):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = mean(gains)
    avg_loss = mean(losses)
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 1)


def _atr(highs, lows, closes, n=14):
    if len(closes) < n + 1:
        return None
    trs = []
    for i in range(-n, 0):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr)
    return round(mean(trs), 2)


def _hist_vol(closes, n=30):
    """Annualized historical volatility from daily log returns."""
    seg = closes[-(n + 1):]
    if len(seg) < 3:
        return 0.3
    rets = [math.log(seg[i] / seg[i - 1]) for i in range(1, len(seg)) if seg[i - 1] > 0]
    if len(rets) < 2:
        return 0.3
    return pstdev(rets) * math.sqrt(252)


def _norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _norm_pdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def black_scholes(S, K, T, vol, is_call, r=0.045):
    """Return delta, gamma, prob_itm at expiry. T in years."""
    if T <= 0 or vol <= 0 or S <= 0 or K <= 0:
        intrinsic_itm = (S > K) if is_call else (S < K)
        return {"delta": 1.0 if (is_call and intrinsic_itm) else 0.0,
                "gamma": 0.0, "prob_itm": 100.0 if intrinsic_itm else 0.0}
    d1 = (math.log(S / K) + (r + 0.5 * vol * vol) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    delta = _norm_cdf(d1) if is_call else _norm_cdf(d1) - 1
    gamma = _norm_pdf(d1) / (S * vol * math.sqrt(T))
    prob_itm = _norm_cdf(d2) if is_call else _norm_cdf(-d2)
    return {"delta": round(delta, 3), "gamma": round(gamma, 5), "prob_itm": round(prob_itm * 100, 1)}


def bs_price(S, K, T, vol, is_call, r=0.045):
    """Black-Scholes option price per share."""
    if T <= 0 or vol <= 0 or S <= 0 or K <= 0:
        return max(0.0, (S - K) if is_call else (K - S))
    d1 = (math.log(S / K) + (r + 0.5 * vol * vol) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    disc = math.exp(-r * T)
    if is_call:
        return S * _norm_cdf(d1) - K * disc * _norm_cdf(d2)
    return K * disc * _norm_cdf(-d2) - S * _norm_cdf(-d1)


def _bisect(f, lo, hi, iters=60):
    flo, fhi = f(lo), f(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if flo * fhi > 0:
        return None  # target not bracketed
    for _ in range(iters):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) < 1e-4:
            return mid
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def solve_spot_for_premium(target, K, T, vol, is_call):
    """Stock price at which the same strike option is worth `target` premium/share."""
    if target is None or target <= 0:
        return None
    return _bisect(lambda S: bs_price(S, K, T, vol, is_call) - target, 0.01, K * 10)


def solve_strike_for_premium(target, S, T, vol, is_call):
    """Strike whose option (at current spot) is worth `target` premium/share."""
    if target is None or target <= 0:
        return None
    return _bisect(lambda K: bs_price(S, K, T, vol, is_call) - target, 0.01, S * 10)


def _round_strike(x):
    if x is None:
        return None
    step = 5 if x >= 50 else (2.5 if x >= 25 else 1)
    return round(round(x / step) * step, 2)


def _floor_strike(x):
    if x is None:
        return None
    step = 5 if x >= 50 else (2.5 if x >= 25 else 1)
    return round(math.floor(x / step) * step, 2)


def compute_levels(prices, position):
    """prices: list of {date, open, high, low, close, volume} ascending by date."""
    closes = [p["close"] for p in prices]
    highs = [p["high"] for p in prices]
    lows = [p["low"] for p in prices]
    S = float(position["current_underlying"])
    K = float(position["strike"])
    dte = position["_dte"]
    is_call = position["strategy"] in ("covered_call", "long_call")
    is_short = position["strategy"] in ("covered_call", "cash_secured_put")

    sma20, sma50, sma200 = _sma(closes, 20), _sma(closes, 50), _sma(closes, 200)
    rsi = _rsi(closes)
    atr = _atr(highs, lows, closes)
    vol = _hist_vol(closes)
    iv = position.get("_iv")
    pricing_vol = iv if iv else vol  # prefer live implied vol for option pricing

    # Bollinger (20,2)
    bb_up = bb_low = None
    if len(closes) >= 20:
        m = mean(closes[-20:]); sd = pstdev(closes[-20:])
        bb_up = round(m + 2 * sd, 2); bb_low = round(m - 2 * sd, 2)

    # swing high/low (last 20 sessions)
    win = min(20, len(closes))
    swing_high = round(max(highs[-win:]), 2)
    swing_low = round(min(lows[-win:]), 2)
    range_high = round(max(highs), 2)
    range_low = round(min(lows), 2)

    # classic pivots from last session
    H, L, C = highs[-1], lows[-1], closes[-1]
    P = (H + L + C) / 3
    r1 = round(2 * P - L, 2); s1 = round(2 * P - H, 2)
    r2 = round(P + (H - L), 2); s2 = round(P - (H - L), 2)

    # expected move to expiry (1 sigma)
    T = max(dte, 0) / 365.0
    em_days = max(dte, 1)
    em1 = round(S * vol * math.sqrt(em_days / 252.0), 2)
    em_pct = round((em1 / S) * 100, 1) if S else 0

    greeks = black_scholes(S, K, T, pricing_vol, is_call)

    # ---- Roll / re-sell "even money" suggestions (short options only) ----
    roll = None
    if is_short and T > 0:
        premium = float(position["premium"])
        mark = position.get("_mark")
        if mark is None:
            mark = bs_price(S, K, T, pricing_vol, is_call)
        # 1) Stock level to re-sell the SAME strike for a premium == original credit (even money)
        s_same = solve_spot_for_premium(premium, K, T, pricing_vol, is_call)
        # 2) Strike to sell NOW whose premium == buy-back cost -> net-zero "roll up/down"
        k_even = solve_strike_for_premium(mark, S, T, pricing_vol, is_call)
        roll = {
            "buyback_cost": round(mark, 2),
            "original_premium": round(premium, 2),
            "same_strike": K,
            "sell_again_level": round(s_same, 2) if s_same else None,
            "roll_strike": _round_strike(k_even) if k_even else None,
            "roll_strike_raw": round(k_even, 2) if k_even else None,
        }

    # GEX (user-supplied) levels
    call_wall = position.get("gex_call_wall")
    put_wall = position.get("gex_put_wall")
    gamma_flip = position.get("gex_flip")

    # resistance / support clusters
    resistances = [x for x in [bb_up, r1, r2, swing_high, round(S + em1, 2), range_high, call_wall] if x and x > S]
    supports = [x for x in [bb_low, s1, s2, sma20, sma50, round(S - em1, 2), range_low, put_wall] if x and x < S]
    resistances = sorted(set([round(x, 2) for x in resistances]))
    supports = sorted(set([round(x, 2) for x in supports]), reverse=True)

    nearest_res = resistances[0] if resistances else round(S + em1, 2)
    nearest_sup = supports[0] if supports else round(S - em1, 2)

    # trend read
    if sma50 and sma200:
        trend = "uptrend" if S > sma50 > sma200 else ("downtrend" if S < sma50 < sma200 else "sideways")
    elif sma20:
        trend = "up" if S > sma20 else "down"
    else:
        trend = "unknown"

    # ---- recommendations ----
    # Sell-call strike: at/above the resistance the stock is unlikely to breach + expected move
    sell_strike = _round_strike(max(nearest_res, S + em1))
    if call_wall and call_wall > S:
        sell_strike = _floor_strike(min(sell_strike, call_wall))  # never suggest above the call wall
    # Buy-back trigger: strongest support below price (call decays as stock drops)
    buyback_level = nearest_sup

    recs = []
    if is_short and is_call:
        recs.append({"type": "sell", "label": "Sell / roll calls into this zone",
                     "level": nearest_res,
                     "detail": f"Resistance sits near ${nearest_res}. Sell new calls with a strike around ${sell_strike} (≈+{em_pct}% expected move) — far enough that price is unlikely to reach it before expiry."})
        recs.append({"type": "buyback", "label": "Buy calls back here",
                     "level": buyback_level,
                     "detail": f"If the stock pulls back toward support at ${buyback_level}, your short calls lose value fast — buy them back cheap, then sell fresh calls once price stabilizes."})
        if rsi is not None and rsi >= 70:
            recs.append({"type": "warning", "label": "Overbought — assignment risk",
                         "level": None,
                         "detail": f"RSI {rsi} is overbought. Momentum up increases the chance your calls go ITM. Favor rolling up-and-out over holding."})
        elif rsi is not None and rsi <= 35:
            recs.append({"type": "buyback", "label": "Oversold — reset premium",
                         "level": None,
                         "detail": f"RSI {rsi} is oversold. Calls are likely cheap now; buy them back and wait for a bounce to sell again at a higher strike."})
    elif position["strategy"] == "cash_secured_put":
        recs.append({"type": "sell", "label": "Sell / roll puts near support",
                     "level": nearest_sup,
                     "detail": f"Support near ${nearest_sup}. Sell puts with a strike around ${_round_strike(min(nearest_sup, S - em1))} (≈-{em_pct}% expected move) to stay below the market."})
        recs.append({"type": "buyback", "label": "Buy puts back here",
                     "level": nearest_res,
                     "detail": f"If price rallies toward ${nearest_res}, buy the puts back for a quick profit and re-sell on the next dip."})
    else:  # long options
        target = nearest_res if is_call else nearest_sup
        recs.append({"type": "sell", "label": "Take profit target",
                     "level": target,
                     "detail": f"Consider closing your long {'call' if is_call else 'put'} as price approaches ${target}."})

    # roll / re-sell even-money recommendation
    if roll:
        if is_call:
            if roll["sell_again_level"]:
                recs.append({"type": "roll", "label": f"Re-sell the ${roll['same_strike']} call · even money",
                             "level": roll["sell_again_level"],
                             "detail": f"After buying the ${roll['same_strike']} call back for ${roll['buyback_cost']}, you can sell that SAME strike again for your original ${roll['original_premium']} credit once the stock eases to about ${roll['sell_again_level']} — a wash on the buy-back."})
            if roll["roll_strike"]:
                recs.append({"type": "roll", "label": f"Roll up to ${roll['roll_strike']} · net-zero now",
                             "level": roll["roll_strike"],
                             "detail": f"To roll up for even money right now, sell the ${roll['roll_strike']} call (worth ≈ your ${roll['buyback_cost']} buy-back cost at today's ${round(S,2)}). You raise the strike and pocket more upside at no net cost."})
        else:
            if roll["sell_again_level"]:
                recs.append({"type": "roll", "label": f"Re-sell the ${roll['same_strike']} put · even money",
                             "level": roll["sell_again_level"],
                             "detail": f"After buying the ${roll['same_strike']} put back for ${roll['buyback_cost']}, you can sell that SAME strike again for your original ${roll['original_premium']} credit once the stock rises to about ${roll['sell_again_level']}."})
            if roll["roll_strike"]:
                recs.append({"type": "roll", "label": f"Roll down to ${roll['roll_strike']} · net-zero now",
                             "level": roll["roll_strike"],
                             "detail": f"To roll down for even money now, sell the ${roll['roll_strike']} put (worth ≈ your ${roll['buyback_cost']} buy-back cost at today's ${round(S,2)})."})

    gex_note = None
    if gamma_flip:
        regime = "positive gamma (mean-reverting — good for selling premium)" if S > gamma_flip else "negative gamma (trendy/volatile — tighten risk)"
        gex_note = f"Price is {'above' if S > gamma_flip else 'below'} the gamma flip (${round(gamma_flip, 2)}) → {regime}."

    return {
        "as_of": prices[-1]["date"],
        "technicals": {
            "sma20": sma20, "sma50": sma50, "sma200": sma200,
            "rsi": rsi, "atr": atr, "hist_vol_pct": round(vol * 100, 1),
            "bb_upper": bb_up, "bb_lower": bb_low,
            "trend": trend,
            "expected_move_1sigma": em1, "expected_move_pct": em_pct,
        },
        "pivots": {"P": round(P, 2), "R1": r1, "R2": r2, "S1": s1, "S2": s2},
        "swing": {"high": swing_high, "low": swing_low, "range_high": range_high, "range_low": range_low},
        "greeks": greeks,
        "iv_used_pct": round(iv * 100, 1) if iv else None,
        "priced_with": "IV" if iv else "HV",
        "resistances": resistances[:4],
        "supports": supports[:4],
        "sell_strike_suggestion": sell_strike,
        "buyback_level": buyback_level,
        "roll": roll,
        "gex": {"call_wall": call_wall, "put_wall": put_wall, "gamma_flip": gamma_flip, "note": gex_note},
        "recommendations": recs,
    }
