"""Cut the clips recorded by tools/trailer.py into the README trailer.

    python tools/trailer_edit.py CLIPS_DIR docs/

Writes docs/trailer.mp4 (1280x800, H.264) and docs/trailer.webp (small, plays inline on GitHub).
Needs Pillow and ffmpeg (with libx264 and libwebp).
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(HERE, "keycap_gambit_gui", "assets", "fonts")
INK, LACQUER, BRASS, CREAM, SMOKE, SIGNAL = "#130f1c", "#24162e", "#e8b04b", "#f4e8cc", "#8d81a0", "#ff4d3d"
W, H, BAR = 1280, 720, 80

# (clip, [(first, last, step)], caption)  frames are 1-based and at 30 fps
CUTS = [
    ("boot", [(12, 96, 1)], None),
    ("menu", [(1, 72, 1)], "One menu, four ways to type"),
    ("hand", [(4, 70, 1), (118, 172, 1)], "Type hands against the clock"),
    ("hand", [(176, 250, 1), (252, 330, 2)], "Stack chips × mult. Watch it add up."),
    ("boss", [(14, 55, 1)], "Eight bosses with dirty tricks"),
    ("mirror", [(1, 54, 1)], "Eight bosses with dirty tricks"),
    ("shop", [(8, 85, 1)], "Buy gadgets, wire switches into keys"),
    ("learn", [(5, 62, 1)], "Learn to type: 22 lessons"),
    ("lesson", [(1, 60, 1)], "Learn to type: 22 lessons"),
    ("result", [(1, 100, 1)], "Type freely. Beat your records."),
    ("workshop", [(1, 165, 2)], "Build your own keyboard"),
    ("workshop", [(132, 165, 1)], "Type anywhere to hear it"),
    ("switches", [(1, 76, 1)], "49 real switch sounds"),
]
FADE = 7


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


TITLE = font("Bungee-Regular.ttf", 30)
BIG = font("Bungee-Regular.ttf", 92)
UI = font("Jersey10-Regular.ttf", 34)
MONO = font("JetBrainsMono.ttf", 26)


def caption_bar(text: str | None, t: float) -> Image.Image:
    """The ink band under the game, with the caption sliding in like a sticker."""
    bar = Image.new("RGB", (W, BAR), INK)
    d = ImageDraw.Draw(bar)
    for x in range(0, W, 14):                      # a dotted rule, printed look
        d.rectangle((x, 2, x + 6, 4), fill=LACQUER)
    if not text:
        return bar
    k = min(1.0, t / 0.35)
    k = 1 - (1 - k) ** 3
    tw = d.textlength(text, font=TITLE)
    x = 48 - (1 - k) * 60
    w = tw + 44
    sticker = Image.new("RGBA", (int(w) + 12, 62), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sticker)
    sd.rounded_rectangle((6, 6, w + 6, 56), 6, fill=INK)
    sd.rounded_rectangle((0, 0, w, 50), 6, fill=BRASS, outline=INK, width=2)
    sd.text((22, 9), text, font=TITLE, fill=INK)
    sticker = sticker.rotate(-1.2 + (1 - k) * 4, resample=Image.BICUBIC, expand=True)
    alpha = sticker.getchannel("A").point(lambda a: int(a * k))
    sticker.putalpha(alpha)
    bar.paste(sticker, (int(x), 10), sticker)
    d.text((W - 40, BAR // 2 + 2), "KEYCAP GAMBIT", font=UI, fill=SMOKE, anchor="rm")
    return bar


def end_card(bg: Image.Image, t: float) -> Image.Image:
    base = bg.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.35))
    d = ImageDraw.Draw(base)
    k = min(1.0, t / 0.5)
    bounce = 1 - math.cos(k * math.pi / 2)
    y = int(250 - (1 - bounce) * 40)
    d.text((W // 2 + 6, y + 6), "KEYCAP GAMBIT", font=BIG, fill=INK, anchor="mm")
    d.text((W // 2, y), "KEYCAP GAMBIT", font=BIG, fill=BRASS, anchor="mm")
    d.text((W // 2, y + 78), "a typing roguelike, now with a window", font=UI, fill=CREAM, anchor="mm")
    if t > 0.4:
        cmd = "pipx install git+https://github.com/JoelDin/keycap-gambit-gui"
        tw = d.textlength(cmd, font=MONO)
        bx, by = (W - tw) // 2 - 24, y + 140
        d.rounded_rectangle((bx + 6, by + 6, bx + tw + 54, by + 64), 6, fill=INK)
        d.rounded_rectangle((bx, by, bx + tw + 48, by + 58), 6, fill=CREAM, outline=INK, width=2)
        d.text((bx + 24, by + 29), cmd, font=MONO, fill=INK, anchor="lm")
    if t > 0.8:
        d.text((W // 2, y + 250), "Windows  ·  macOS  ·  Linux  ·  free & MIT", font=UI, fill=SMOKE, anchor="mm")
    return base


def main(argv=None) -> int:
    clips_dir, out_dir = (argv or sys.argv[1:])[:2]
    tmp = tempfile.mkdtemp(prefix="kg-edit-")
    frames: list = []          # (Image 1280x720, caption, caption time)
    for clip, ranges, cap in CUTS:
        files = sorted(os.listdir(os.path.join(clips_dir, clip)))
        seq = []
        for a, b, step in ranges:
            seq += [os.path.join(clips_dir, clip, files[i - 1]) for i in range(a, min(b, len(files)) + 1, step)]
        prev_cap = frames[-1][1] if frames else None
        t0 = frames[-1][2] + 1 / 30 if frames and prev_cap == cap else 0.0
        clip_frames = [(p, cap, t0 + i / 30) for i, p in enumerate(seq)]
        if frames and prev_cap != cap and FADE:
            # crossfade: blend the tail of the previous clip into the head of this one
            tail = frames[-FADE:]
            del frames[-FADE:]
            for i, (pp, _pc, _pt) in enumerate(tail):
                frames.append((("blend", pp, clip_frames[i][0], (i + 1) / (FADE + 1)), cap, clip_frames[i][2]))
            clip_frames = clip_frames[FADE:]
        frames += clip_frames
    n = 0

    def load(src):
        if isinstance(src, tuple):
            _, a, b, k = src
            return Image.blend(load(a), load(b), k)
        return Image.open(src).convert("RGB")

    last = None
    for src, cap, t in frames:
        img = load(src)
        last = img
        canvas = Image.new("RGB", (W, H + BAR), INK)
        canvas.paste(img, (0, 0))
        canvas.paste(caption_bar(cap, t), (0, H))
        n += 1
        canvas.save(os.path.join(tmp, f"{n:05d}.png"))
    for i in range(int(30 * 3.2)):
        canvas = Image.new("RGB", (W, H + BAR), INK)
        canvas.paste(end_card(last, i / 30), (0, 0))
        canvas.paste(caption_bar(None, 0), (0, H))
        n += 1
        canvas.save(os.path.join(tmp, f"{n:05d}.png"))
    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, "trailer.mp4")
    webp = os.path.join(out_dir, "trailer.webp")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "30", "-i", os.path.join(tmp, "%05d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25", "-preset", "slow",
                    "-movflags", "+faststart", mp4], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "30", "-i", os.path.join(tmp, "%05d.png"),
                    "-vf", "fps=15,scale=720:-1:flags=lanczos", "-c:v", "libwebp_anim", "-lossless", "0",
                    "-q:v", "58", "-compression_level", "6", "-loop", "0", webp], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{n} frames ({n / 30:.1f} s) -> {mp4} ({os.path.getsize(mp4) // 1024} KB), "
          f"{webp} ({os.path.getsize(webp) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
