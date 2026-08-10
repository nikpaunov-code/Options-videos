import os, re, subprocess, imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

FF = imageio_ffmpeg.get_ffmpeg_exe()
FRAMES = "/app/media/frames"
COMP = "/app/media/comp"
OUT = "/app/media/out"
AUDIO = "/app/media/audio"
os.makedirs(COMP, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

W, H = 1920, 1080
FB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
GREEN = (62, 207, 142)
BG = (8, 12, 13)

def dur(path):
    p = subprocess.run([FF, "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", p.stderr)
    h, mn, s = m.groups()
    return int(h) * 3600 + int(mn) * 60 + float(s)

def wrap(draw, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textbbox((0, 0), t, font=font)[2] <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def caption_frame(src, caption, dst):
    img = Image.open(src).convert("RGB")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    band_top = 838
    for i in range(H - band_top):
        a = int(200 * (i / (H - band_top)) ** 0.7)
        od.line([(0, band_top + i), (W, band_top + i)], fill=(4, 8, 9, a))
    od.rectangle([0, band_top, W, band_top + 3], fill=(*GREEN, 200))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FB, 46)
    lines = wrap(d, caption, font, W - 320)
    lh = 60
    total = lh * len(lines)
    y = H - 70 - total
    for ln in lines:
        tw = d.textbbox((0, 0), ln, font=font)[2]
        x = (W - tw) // 2
        d.text((x + 2, y + 2), ln, font=font, fill=(0, 0, 0))
        d.text((x, y), ln, font=font, fill=(240, 245, 244))
        y += lh
    img.save(dst)

def end_card(dst, tagline):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i in range(H):
        v = int(6 + 10 * (1 - abs(i - H / 2) / (H / 2)))
        d.line([(0, i), (W, i)], fill=(v, v + 3, v + 3))
    fw = ImageFont.truetype(FB, 96)
    t1, t2 = "OPTIONS", "DESK"
    w1 = d.textbbox((0, 0), t1, font=fw)[2]
    w2 = d.textbbox((0, 0), t2, font=fw)[2]
    x0 = (W - (w1 + w2)) // 2
    y0 = H // 2 - 120
    d.text((x0, y0), t1, font=fw, fill=(240, 245, 244))
    d.text((x0 + w1, y0), t2, font=fw, fill=GREEN)
    ft = ImageFont.truetype(FR, 40)
    tw = d.textbbox((0, 0), tagline, font=ft)[2]
    d.text(((W - tw) // 2, y0 + 150), tagline, font=ft, fill=(150, 160, 158))
    disc = "For informational and illustrative purposes only. Not investment advice."
    fd = ImageFont.truetype(FR, 22)
    dw = d.textbbox((0, 0), disc, font=fd)[2]
    d.text(((W - dw) // 2, H - 90), disc, font=fd, fill=(90, 98, 96))
    img.save(dst)

def build(name, scenes, transition):
    audio = f"{AUDIO}/{name}.mp3"
    adur = dur(audio)
    total = adur + 0.6
    n = len(scenes)
    d = (total + (n - 1) * transition) / n

    comp_paths = []
    for i, (src, cap) in enumerate(scenes):
        dst = f"{COMP}/{name}_{i:02d}.png"
        if src == "__end__":
            end_card(dst, cap)
        else:
            caption_frame(f"{FRAMES}/{src}.png", cap, dst)
        comp_paths.append(dst)

    # xfade chain -> silent video
    silent = f"/tmp/{name}_silent.mp4"
    cmd = [FF, "-y"]
    for p in comp_paths:
        cmd += ["-loop", "1", "-t", f"{d:.3f}", "-i", p]
    fc = []
    for i in range(n):
        fc.append(f"[{i}:v]scale={W}:{H},setsar=1,fps=30,format=yuv420p[v{i}]")
    prev = "v0"
    off = d - transition
    for i in range(1, n):
        out = f"x{i}" if i < n - 1 else "vout"
        fc.append(f"[{prev}][v{i}]xfade=transition=fade:duration={transition}:offset={off:.3f}[{out}]")
        prev = out
        off += d - transition
    fc.append(f"[vout]fade=t=in:st=0:d=0.6,fade=t=out:st={total-0.7:.3f}:d=0.7[vf]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vf]", "-r", "30", silent]
    subprocess.run(cmd, check=True, capture_output=True, text=True)

    # music bed
    music = f"/tmp/{name}_music.wav"
    md = total
    chord = [130.81, 196.00, 261.63, 329.63, 392.00]
    mcmd = [FF, "-y"]
    for f in chord:
        mcmd += ["-f", "lavfi", "-i", f"sine=frequency={f}:sample_rate=44100:duration={md:.2f}"]
    mfc = "".join(f"[{i}]" for i in range(len(chord)))
    mfc += (f"amix=inputs={len(chord)}:duration=longest,volume=2.2,"
            f"tremolo=f=0.12:d=0.5,lowpass=f=1100,aecho=0.8:0.85:900|1600:0.28|0.18,"
            f"volume=0.055,afade=t=in:d=2.5,afade=t=out:st={md-3:.2f}:d=3[a]")
    mcmd += ["-filter_complex", mfc, "-map", "[a]", music]
    subprocess.run(mcmd, check=True, capture_output=True, text=True)

    # mux: narration + music, video, cut to shortest
    final = f"{OUT}/{name}.mp4"
    fcmd = [FF, "-y", "-i", silent, "-i", audio, "-i", music,
            "-filter_complex",
            "[1:a]volume=1.0[na];[2:a]volume=1.0[ma];[na][ma]amix=inputs=2:duration=first:dropout_transition=0[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-shortest", final]
    subprocess.run(fcmd, check=True, capture_output=True, text=True)
    print(name, "-> audio", round(adur, 2), "video scenes", n, "scene_dur", round(d, 2), "->", final)
    print("   final duration", round(dur(final), 2), "s")

TUTORIAL = [
    ("01_login", "Welcome to OptionsDesk — your command center for selling options with a plan."),
    ("02_dashboard", "Begin on your dashboard, where every position shows its moneyness and profit at a glance."),
    ("03_add_position", "Add a covered call: enter the ticker, strike, expiry and premium."),
    ("04_detail_top", "Instantly, OptionsDesk reads the trade and gives a clear signal to buy back, roll or hold."),
    ("06_levels", "Open a position for real gamma levels — and the exact price to sell the call again for even money."),
    ("07_rollsim", "Simulate a roll with live implied volatility: net credit, new breakeven and max profit."),
    ("08_alerts", "Set an upper and a lower alert — the desk watches the tape and sounds off the moment your level is hit."),
    ("05_earnings", "Before you sell, review the earnings history so no surprise ever catches you short."),
    ("__end__", "Trade premium with confidence."),
]

PROMO = [
    ("02_dashboard", "In the markets, patience is a strategy. And precision is an edge."),
    ("01_login", "Meet OptionsDesk — the command center for covered calls and cash-secured puts."),
    ("04_detail_top", "See every position at a glance — moneyness, profit and days to expiry in one clean view."),
    ("06_levels", "Know exactly when to buy back, and exactly when to sell again — with concrete price levels."),
    ("07_rollsim", "Read real gamma walls, and run live implied-volatility roll math."),
    ("05_earnings", "Get earnings warnings before you ever sell a contract."),
    ("10_finder_results", "Find the highest-yielding option with the lowest risk of assignment, in a single click."),
    ("08_alerts", "Set your levels — the desk watches the tape and, when price hits your target, you will hear it."),
    ("02_dashboard", "Harvest weekly premium, or defend a covered call that went in the money — stay a step ahead."),
    ("04_detail_top", "This is not luck. This is a plan."),
    ("__end__", "Harvest premium, without getting run over."),
]

if __name__ == "__main__":
    build("tutorial", TUTORIAL, 0.7)
    build("promo", PROMO, 0.6)
