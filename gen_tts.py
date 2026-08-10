import asyncio, os
from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path(__file__).parent / "backend" / ".env")
from emergentintegrations.llm.openai import OpenAITextToSpeech

TUTORIAL = (
    "Welcome to OptionsDesk — your command center for selling options with a plan. "
    "Let me show you how it works. Begin on your dashboard, where every position shows its moneyness and profit at a glance. "
    "Add a covered call: enter the ticker, strike, expiry, and premium. "
    "Instantly, OptionsDesk reads the trade — intrinsic and time value, days to expiry, and a clear signal to buy back, roll, or hold. "
    "Open a position to go deeper. Pull real gamma levels, simulate a roll with live implied volatility, "
    "and see the exact price to sell again for even money. "
    "Set an upper and a lower alert, and the desk watches the tape — sounding off the moment your level is hit. "
    "And before you sell, review the earnings history, so no surprise ever catches you short. "
    "That is OptionsDesk. Trade premium with confidence."
)

PROMO = (
    "In the markets, patience is a strategy. And precision is an edge. "
    "Meet OptionsDesk — the command center for covered calls and cash-secured puts. "
    "See every position at a glance: moneyness, profit, and days to expiry, all in one clean view. "
    "Know exactly when to buy back, and exactly when to sell again — with concrete price levels, not guesswork. "
    "Read real gamma walls, and run live implied-volatility roll math. "
    "And get earnings warnings before you ever sell a contract. "
    "Find the highest-yielding option with the lowest risk of assignment, in a single click. "
    "Set your levels, and let the desk watch the tape — when price reaches your target, you will hear it. "
    "Whether you're harvesting weekly premium or defending a covered call that went in the money, "
    "OptionsDesk keeps you a step ahead. "
    "This is not luck. This is a plan. "
    "OptionsDesk. Harvest premium, without getting run over."
)

async def main():
    tts = OpenAITextToSpeech(api_key=os.getenv("EMERGENT_LLM_KEY"))
    for name, text in [("promo", PROMO)]:
        audio = await tts.generate_speech(text=text, model="tts-1-hd", voice="onyx", speed=0.92)
        out = f"/app/media/audio/{name}.mp3"
        with open(out, "wb") as f:
            f.write(audio)
        print(name, "bytes", len(audio), "->", out)

asyncio.run(main())
