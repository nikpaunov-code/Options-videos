# OptionsDesk — Product Requirements Document

## Original Problem Statement
"Create an app to analyze stock options — when calls are in the money, how and when to buy back and sell again."

## User Choices
- Track covered calls AND analyze any options (P/L scenarios)
- Data: Alpha Vantage (live) + manual entry — currently manual only (no AV key provided yet)
- AI-powered plain-English recommendations (Emergent LLM key, claude-sonnet-4-6)
- User login required (JWT Bearer tokens)
- Dark Bloomberg-style trading terminal UI

## Architecture
- Backend: FastAPI + MongoDB (motor). Auth via bcrypt + PyJWT Bearer tokens.
- Frontend: React + Tailwind + shadcn/ui, recharts payoff chart, sonner toasts.
- Options analysis engine in `server.py` (compute_analysis / compute_signal).

## User Personas
- Options income trader running covered calls / cash-secured puts who needs buy-back & roll timing.
- Directional trader holding long calls/puts tracking moneyness and P/L.

## Core Requirements (static)
- Register/login, per-user isolated positions.
- Add/edit/delete positions: covered_call, cash_secured_put, long_call, long_put.
- Analysis: moneyness (ITM/OTM/ATM), intrinsic/extrinsic value, mark, DTE, option P/L, % premium captured, buy-back cost, covered-call economics, payoff-at-expiration chart.
- Signals: BUY BACK & SELL AGAIN (>=80% captured), ROLL UP/DOWN & OUT (ITM near expiry), MONITOR, LET EXPIRE/ROLL, HOLD.
- AI insight per position (when/how to buy back and sell again).

## Implemented (2026-08-04)
- JWT auth (register/login/me/logout), admin seeding.
- Positions CRUD, per-user scoping.
- Full analysis engine + signals + covered-call P/L.
- Portfolio summary stats (Total P/L, Max Premium, Cost to Close All, Needs Action).
- Dark terminal UI: login, dashboard list + detail panel, payoff chart, AI insights panel.
- Alpha Vantage live quotes: Sync button (per position) + Live button (dialog). Key configured.
- Tested: 25/25 backend pytest pass, frontend E2E 100%.

## Implemented (2026-08-09) — Trade Levels engine
- New `analysis_levels.py`: SMA 20/50/200, RSI, ATR, Bollinger, swing highs/lows, classic pivots, historical vol, 1σ expected move; Black-Scholes delta/gamma/probability-ITM for the position.
- Recommendation engine outputs concrete sell-call zone (+ suggested strike) and buy-back trigger price from support/resistance clusters; RSI overbought/oversold nuances.
- GEX: user-supplied Call Wall / Put Wall / Gamma Flip inputs blend into support/resistance and set a gamma-regime note (honest — free tier has no dealer OI/gamma; HISTORICAL_OPTIONS is premium-only).
- `GET /api/positions/{pid}/levels` with 6h Mongo cache (respects 25/day free limit). AI insight now cites specific price levels.
- Frontend `TradeLevels.js` panel; GEX fields in the position dialog. Tested 100% (iteration_2), call-wall strike-cap bug fixed.

## Implemented (2026-08-09) — OptionWhales data + Price Alerts
- Switched data layer from Alpha Vantage to **OptionWhales** (`api.optionwhales.io`, `X-API-Key`): live quotes, daily OHLC candles (feed technicals), and **real GEX** (`/v1/gex/{session}/{ticker}/levels` → call wall / put wall / gamma flip / max pain). Session derived from last daily-candle date; 6h/10min Mongo caches.
- `POST /api/positions/{pid}/gex` auto-fills real GEX onto a position ("Live GEX" button); levels blend it in.
- **Price alerts**: per-position `alert_upper` (sell calls) / `alert_lower` (buy back) + `alerts_enabled`; `GET /api/alerts/scan` compares live price to levels.
- Frontend `AlertsBar` (bell, auto-scan interval, mute, scan-now) with **audible** Web-Audio chime + **visual** toast, pulsing banner, count badge, and highlighted position rows. "Arm Alerts" button sets alerts from computed sell/buy-back levels.
- Hardened `_ow_get` against non-200s. Tested 100% (iteration_3, 36/36 backend).

## Implemented (2026-08-09) — Even-money roll levels, Alert History, Roll Simulator, IV-aware pricing
- **Even-money roll/re-sell** (analysis_levels): stock level to re-sell the same bought-back strike for the original credit, and the higher/lower strike sellable now for ≈ the buy-back cost (net-zero roll). Shown as a Roll card + in AI insight.
- **Alert History**: `alert_history` collection; every scan trigger logged once per (position,type,level,day); `GET/DELETE /api/alerts/history[/{id}]` with live price-move tracking; `AlertHistory.js` dialog. Tested 100% (iteration_4).
- **Roll Simulator**: `POST /api/positions/{pid}/roll-sim` {new_strike,new_expiry} → net credit/debit, new breakeven, max profit, lifetime net credit, DTE, IV badge; `RollSimulator.js`.
- **IV-aware pricing**: `fetch_iv` pulls OptionWhales term-structure ATM IV interpolated to the DTE (6h cache) and feeds Black-Scholes for greeks, even-money roll levels, and the simulator (`priced_with: IV|HV`). Falls back to historical vol.
- Tested 100% (iteration_5, 13/13 new backend + frontend E2E).

## Implemented (2026-08-09) — Screener/Finder, Compare Rolls, Flow Signals, Earnings Flag
- **Options Finder** (`/finder`, `GET /api/screener/{symbol}`): best covered call & cash-secured put to sell (highest annualized yield within a max assignment-risk/delta band) + most favorable expiration, priced from the live OptionWhales chain (bid/ask, delta, OI). `Screener.js` page.
- **Compare Rolls** (`POST /api/positions/{pid}/roll-compare`): side-by-side strike/expiry combos, flags best net credit and best breakeven. `RollCompare.js`.
- **Flow Signals** (`GET /api/flow/{symbol}`): OptionWhales directional-flow intent (bias, confidence, intent label, key strikes) with a strategy-specific timing read. `FlowSignal.js`.
- **Earnings Flag** (`GET /api/earnings/{symbol}`): forward ~2-week earnings calendar; warns (red) when an option's expiry spans the report; green "clear" when none. Wired into position detail (`EarningsFlag.js`), screener rows (⚠ ER) and the levels response.
- Tested 100% (iterations 6 & 7: 19/19 + 10/10 backend, frontend E2E).

## Backlog / Remaining
- P1: Add Alpha Vantage API key to enable live quotes + auto-refresh marks.
- P1: Roll workflow — one-click "close & open new" that clones a position with new strike/expiry.
- P2: Historical/closed positions log & realized P/L tracking.
- P2: Options chain lookup + Greeks (needs live options data).
- P2: Mobile bottom navigation bar (currently responsive stacked layout).
- P2: Brute-force lockout / rate limiting on login.

## Next Tasks
1. Collect Alpha Vantage key and wire live quotes.
2. Roll/clone position workflow.
3. Closed-positions history.
