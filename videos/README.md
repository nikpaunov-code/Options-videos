# OptionsDesk — Videos

Prebuilt marketing/tutorial videos (1920×1080, H.264 + AAC).

- `tutorial.mp4` — ~53s product walkthrough (login → dashboard → add position → AI signal → gamma levels → roll simulator → alerts → earnings → end card).
- `promo.mp4` — ~59s marketing spot.

Both use OpenAI TTS "onyx" narration, burned-in captions, crossfades, an ambient music bed, and a branded end card carrying the "not investment advice" disclaimer. All visuals are real captured app screens (no presenter).

## Regenerate
From the repo root:
1. `python capture.py && python capture_add.py`  → screenshots into `media/frames/`
2. `python gen_tts.py`                            → narration into `media/audio/` (needs EMERGENT_LLM_KEY)
3. `python build_video.py`                        → outputs into `media/out/`
