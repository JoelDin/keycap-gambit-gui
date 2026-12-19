"""Headless screenshot harness: runs the real App with a dummy video driver and scripted input.

    python -m keycap_gambit_gui.shots --scene menu --out .shots/menu.png
    python -m keycap_gambit_gui.shots --scene menu --keys "DOWN DOWN ENTER" --frames 120 --out m.png
    python -m keycap_gambit_gui.shots --scene kbdemo --keys "40:RIGHT 60:RIGHT" --text "70:hola" --out k.png
    python -m keycap_gambit_gui.shots --scene boot --frames 150 --shot-at 20,45,80,140 --out boot.png
        -> boot-1.png ... boot-4.png (frame numbers count from 1)
    python -m keycap_gambit_gui.shots --scene menu --gif menu.gif --gif-range 1:120:3 --frames 120
    python -m keycap_gambit_gui.shots --first-launch --frames 200 --out lang.png   # boot -> language pick

Input script (frames are 1/60 s; tokens without "N:" follow the previous one by --every frames):
    --keys   "ESC ENTER UP DOWN LEFT RIGHT TAB BACKSPACE F1..F12 PGUP PGDN HOME END CTRL+W SHIFT+TAB"
             (SPACE or a single character is sent as typed text)
    --text   "N:some text"           typed one char every --text-every frames (key down + text + key up)
    --click  "N:x,y;M:x,y"           left click at logical coords (down at N, up at N+2)
    --move   "N:x,y"                 mouse move
Options: --size 1280x720 (window size, letterboxing included), --soft, --save file.json (copied to a
temp file: the real save is never touched), --lang es, --perf (prints ms per frame).
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time

KEYS = {"ESC": ("K_ESCAPE", 41), "ENTER": ("K_RETURN", 40), "BACKSPACE": ("K_BACKSPACE", 42),
        "TAB": ("K_TAB", 43), "UP": ("K_UP", 82), "DOWN": ("K_DOWN", 81), "LEFT": ("K_LEFT", 80),
        "RIGHT": ("K_RIGHT", 79), "PGUP": ("K_PAGEUP", 75), "PGDN": ("K_PAGEDOWN", 78), "HOME": ("K_HOME", 74),
        "END": ("K_END", 77), "DELETE": ("K_DELETE", 76), "INSERT": ("K_INSERT", 73), "SPACE": ("K_SPACE", 44),
        "W": ("K_w", 26), "A": ("K_a", 4), "C": ("K_c", 6), "Q": ("K_q", 20)}
for _i in range(1, 13):
    KEYS[f"F{_i}"] = (f"K_F{_i}", 57 + _i)


def parse_script(spec: str, start: int, every: int, sep: str = " ") -> list:
    """'40:DOWN ENTER' -> [(40, 'DOWN'), (40 + every, 'ENTER')]."""
    out = []
    frame = start - every
    for tok in [s for s in (spec or "").split(sep) if s != ""]:
        if ":" in tok and tok.split(":", 1)[0].isdigit():
            f, tok = tok.split(":", 1)
            frame = int(f)
        else:
            frame += every
        out.append((frame, tok))
    return out


def build_events(args, layout) -> dict:
    """frame -> list of pygame events."""
    import pygame

    from keycap_gambit import keysound as KS

    from .app import CODE_TO_SCANCODE

    ev: dict = {}

    def add(frame, e):
        ev.setdefault(max(1, frame), []).append(e)

    def key_events(frame, name):
        mods = 0
        parts = name.split("+")
        for m in parts[:-1]:
            mods |= {"CTRL": pygame.KMOD_LCTRL, "SHIFT": pygame.KMOD_LSHIFT, "ALT": pygame.KMOD_LALT}.get(m, 0)
        k = parts[-1]
        if k in KEYS:
            const, sc = KEYS[k]
            key = getattr(pygame, const)
            add(frame, pygame.event.Event(pygame.KEYDOWN, key=key, scancode=sc, mod=mods, unicode=""))
            if k == "SPACE" and not mods:
                add(frame, pygame.event.Event(pygame.TEXTINPUT, text=" "))
            add(frame + 2, pygame.event.Event(pygame.KEYUP, key=key, scancode=sc, mod=mods, unicode=""))
        elif len(k) == 1:
            type_char(frame, k)
        else:
            raise SystemExit(f"unknown key {name!r}")

    def type_char(frame, ch):
        code = KS.code_for(ch, layout)
        sc = CODE_TO_SCANCODE.get(code, 0)
        add(frame, pygame.event.Event(pygame.KEYDOWN, key=0, scancode=sc, mod=0, unicode=ch))
        add(frame, pygame.event.Event(pygame.TEXTINPUT, text=ch))
        add(frame + 2, pygame.event.Event(pygame.KEYUP, key=0, scancode=sc, mod=0, unicode=ch))

    for frame, name in parse_script(args.keys, args.start, args.every):
        key_events(frame, name)
    last_key = max([f for f, _ in parse_script(args.keys, args.start, args.every)] or [args.start - args.every])
    for frame, text in parse_script(args.text, last_key + args.every, args.every, sep="\x00"):
        for i, ch in enumerate(text):
            type_char(frame + i * args.text_every, ch)
    for frame, xy in parse_script(args.click, args.start, args.every, sep=";"):
        x, y = (float(v) for v in xy.split(","))
        add(frame, ("click_down", (x, y)))
        add(frame + 2, ("click_up", (x, y)))
    for frame, xy in parse_script(args.move, args.start, args.every, sep=";"):
        x, y = (float(v) for v in xy.split(","))
        add(frame, ("move", (x, y)))
    return ev


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m keycap_gambit_gui.shots", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scene", help="scene to open (default: boot); see --list")
    p.add_argument("--list", action="store_true", help="list scene names")
    p.add_argument("--size", default="1280x720")
    p.add_argument("--frames", type=int, default=90)
    p.add_argument("--keys", default="")
    p.add_argument("--text", default="")
    p.add_argument("--click", default="")
    p.add_argument("--move", default="")
    p.add_argument("--start", type=int, default=20, help="frame of the first scripted key")
    p.add_argument("--every", type=int, default=10, help="frames between scripted keys")
    p.add_argument("--text-every", type=int, default=4)
    p.add_argument("--out", default=None)
    p.add_argument("--shot-at", default="", help="comma separated frames: writes OUT-1.png, OUT-2.png...")
    p.add_argument("--gif", default=None, help="also write an animated GIF (needs Pillow)")
    p.add_argument("--gif-range", default="1:9999:2", help="first:last:step frames for the GIF")
    p.add_argument("--save", default=None, help="save file to start from (copied, never modified)")
    p.add_argument("--lang", default="es")
    p.add_argument("--first-launch", action="store_true", help="no language chosen yet")
    p.add_argument("--soft", action="store_true")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--unlock-all", action="store_true")
    p.add_argument("--perf", action="store_true")
    args = p.parse_args(argv)

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    tmp = tempfile.mkdtemp(prefix="kg-shots-")
    save_path = os.path.join(tmp, "save.json")
    if args.save:
        shutil.copyfile(args.save, save_path)
    os.environ["KG_SAVE"] = save_path

    import pygame

    from . import scenes
    from .app import App

    w, h = (int(v) for v in args.size.lower().split("x"))
    ns = argparse.Namespace(lang=None if args.first_launch else args.lang, mute=False, soft=args.soft,
                            unlock_all=args.unlock_all, seed=args.seed, debug_scene=args.scene, fullscreen=False)
    if args.list:
        pygame.init()
        pygame.display.set_mode((1, 1))
        print("\n".join(sorted(scenes.debug_scenes())))
        return 0
    if args.first_launch and args.save is None:
        pass
    app = App(ns, headless=True, size=(w, h), prefer="soft" if args.soft else "auto")
    from .ui.keyboard import layout_of
    events = build_events(args, layout_of(app.save))
    shots = sorted({int(v) for v in args.shot_at.split(",") if v.strip()})
    out = args.out or os.path.join(".shots", f"{args.scene or 'boot'}.png")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    stem, ext = os.path.splitext(out)
    g0, g1, gs = (int(v) for v in args.gif_range.split(":"))
    gif_frames = []
    written = []
    times = []
    dt = 1 / 60
    for frame in range(1, args.frames + 1):
        for e in events.get(frame, []):
            if isinstance(e, tuple):
                kind, (x, y) = e
                cr = app.renderer.canvas
                s = cr.width / 1280
                pos = (int(cr.x + x * s), int(cr.y + y * s))
                if kind == "move":
                    app.inject(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                else:
                    app.inject(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                    t = pygame.MOUSEBUTTONDOWN if kind == "click_down" else pygame.MOUSEBUTTONUP
                    app.inject(pygame.event.Event(t, pos=pos, button=1))
            else:
                app.inject(e)
        t0 = time.perf_counter()
        app.step(dt)
        if app.renderer.kind == "gl":
            app.renderer.ctx.finish()
        times.append((time.perf_counter() - t0) * 1000)
        if not app.running:
            print(f"app quit at frame {frame}")
            break
        if frame in shots:
            path = f"{stem}-{shots.index(frame) + 1}{ext}"
            pygame.image.save(app.snapshot(), path)
            written.append(path)
        if args.gif and g0 <= frame <= g1 and (frame - g0) % gs == 0:
            gif_frames.append(pygame.image.tobytes(app.snapshot(), "RGB"))
    if not shots:
        pygame.image.save(app.snapshot(), out)
        written.append(out)
    if args.gif and gif_frames:
        try:
            from PIL import Image
            ims = [Image.frombytes("RGB", (w, h), b).quantize(128) for b in gif_frames]
            ims[0].save(args.gif, save_all=True, append_images=ims[1:], duration=int(1000 * dt * gs), loop=0)
            written.append(args.gif)
        except ImportError:
            print("GIF needs Pillow (pip install pillow)")
    print(f"renderer: {app.renderer.kind} ({app.renderer.description})")
    for pth in written:
        print("wrote", pth)
    if args.perf and times:
        warm = times[10:] or times
        print(f"frame ms (update+draw+present+gpu sync): avg {sum(warm) / len(warm):.2f}  max {max(warm):.2f}")
        print(f"app.perf (smoothed): update {app.perf['update']:.2f} ms, draw {app.perf['draw']:.2f} ms, "
              f"present {app.perf['present']:.2f} ms")
    app.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
