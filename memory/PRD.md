# OptionsDesk — Product Requirements

## Problem statement
A dark "trading terminal" web app for options sellers focused on covered calls (esp. ITM):
when to buy back, when/where to sell again, roll guidance, GEX/technical analysis,
IV-aware roll math, earnings risk, price alerts, and a CC/CSP finder.

## Stack & platform
- Backend: FastAPI (`/app/backend/server.py`, `analysis_levels.py`), MongoDB via MONGO_URL/DB_NAME. All routes `/api` prefixed.
- Frontend: React (`/app/frontend/src`), uses REACT_APP_BACKEND_URL.
- Auth: JWT email/password + Emergent-managed Google sign-in.

## Data integrations
- OptionWhales (X-API-Key): primary — GEX, IV term structure, chains/marks, candles, direction flow, earnings.
- Yahoo chart + Nasdaq earnings: historical earnings-move analysis.
- Alpha Vantage: legacy/fallback daily quotes.
- OpenAI TTS (via emergentintegrations, EMERGENT_LLM_KEY): narration "onyx".
- Chromium/Playwright + imageio-ffmpeg: video production (no system ffmpeg).

## Implemented (as of Jun 2026)
- Positions CRUD, live quotes, technical levels, GEX, alerts + history, earnings flag/history,
  CC/CSP finder, direction flow, roll simulator + compare, IV-aware pricing, disclaimers.
- Google auth alongside JWT.
- **Marketing + tutorial videos** (Jun 2026): `/app/media/out/tutorial.mp4` (53s) and
  `/app/media/out/promo.mp4` (36s). 1920x1080 H.264+AAC. App screens only (no presenter),
  onyx narration, burned-in captions, crossfades, ambient music bed, branded end card w/ disclaimer.
  Build pipeline: `capture.py`/`capture_add.py` (screens) → `gen_tts.py` (narration) → `build_video.py` (compose).

## Backlog / next
- Optionally extend promo narration to ~60s (currently 36s, per user "keep 36s").
- Host/download the MP4s (currently in container `/app/media/out/`).
- Verify live Google OAuth consent flow end-to-end on deploy.
