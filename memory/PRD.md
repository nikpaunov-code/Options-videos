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
- Alpha Vantage live-quote endpoint scaffolded (returns 400 until key added).
- Tested: 16/16 backend pytest pass, frontend E2E 100%.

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
