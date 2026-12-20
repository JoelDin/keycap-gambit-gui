"""Headless smoke run: drives the real App for a few hundred frames with scripted input.

    python tools/smoke.py                 # both renderers (GL falls back to soft without a GPU)
    python tools/smoke.py --renderer soft --frames 600 --scenes menu,kbdemo

Exits non-zero on any exception. Never touches the real save file and never opens a window.
"""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("KG_NO_MUSIC_RENDER", "1")
os.environ.setdefault("KG_GUI_STRICT", "1")          # errors a player would only see in the log fail here
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
_TMP = tempfile.mkdtemp(prefix="kg-smoke-")
os.environ["KG_SAVE"] = os.path.join(_TMP, "save.json")

import pygame  # noqa: E402

KEYS = [("K_DOWN", 81), ("K_UP", 82), ("K_LEFT", 80), ("K_RIGHT", 79), ("K_RETURN", 40), ("K_ESCAPE", 41),
        ("K_TAB", 43), ("K_BACKSPACE", 42), ("K_SPACE", 44)]


def drive(app, frames: int, rng: random.Random, *, scripted=(), escape_every=0, label="") -> float:
    """Step the app with scripted then random input; returns the average ms per frame."""
    script = dict(scripted)
    total = 0.0
    for f in range(1, frames + 1):
        if f % 100 == 0:
            print(f"    … {label} frame {f}/{frames} ({total / f * 1000:.1f} ms/frame)", flush=True)
        evs = script.get(f)
        if evs is None and f > max(script, default=0) + 10 and rng.random() < 0.08:
            evs = [rng.choice(KEYS + [("text", None), ("mouse", None)])]
        for name, sc in evs or ():
            if name == "text":
                ch = rng.choice("asdfjklñ é")
                app.inject(pygame.event.Event(pygame.TEXTINPUT, text=ch))
            elif name == "mouse":
                pos = (rng.randrange(app.renderer.size[0]), rng.randrange(app.renderer.size[1]))
                app.inject(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                if rng.random() < 0.3:
                    app.inject(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))
                    app.inject(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1))
                if rng.random() < 0.2:
                    app.inject(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=rng.choice((-1, 1)), flipped=False,
                                                  precise_x=0.0, precise_y=0.0))
            else:
                key = getattr(pygame, name)
                app.inject(pygame.event.Event(pygame.KEYDOWN, key=key, scancode=sc, mod=0, unicode=""))
                if name == "K_SPACE":
                    app.inject(pygame.event.Event(pygame.TEXTINPUT, text=" "))
                app.inject(pygame.event.Event(pygame.KEYUP, key=key, scancode=sc, mod=0, unicode=""))
        if escape_every and f % escape_every == 0 and app.top is not app.scene:
            app.pop()
        t0 = time.perf_counter()
        app.step(1 / 60)
        total += time.perf_counter() - t0
        if not app.running:              # the random walk reached "Quit": start again from the menu
            from keycap_gambit_gui import scenes
            app.running = True
            scenes.go_menu(app, transition="cut")
    return total / frames * 1000


def report(kind, name, ms, last) -> None:
    print(f"  ok  {kind:4} {name:18} {ms:6.2f} ms/frame   (ended in {last})", flush=True)


def run_one(renderer: str, frames: int, scene_names: list, seed: int) -> list:
    from keycap_gambit_gui.app import App
    from keycap_gambit_gui import scenes

    results = []
    first = argparse.Namespace(lang=None, mute=False, soft=renderer == "soft", unlock_all=False, seed=seed,
                               debug_scene=None, fullscreen=False)
    app = App(first, headless=True, size=(1280, 720), prefer=renderer)
    kind = app.renderer.kind
    rng = random.Random(seed)
    enter = [("K_RETURN", 40)]
    # boot -> skip -> language pick -> English -> menu
    ms = drive(app, 200, rng, scripted={20: enter, 80: enter, 150: [("K_RIGHT", 79)], 160: enter},
               label="first launch")
    results.append((kind, "first launch", ms, type(app.scene).__name__))
    report(*results[-1])
    app.close()
    for name in scene_names:
        if name not in scenes.debug_scenes():
            print(f"  (skipping unknown scene {name})")
            continue
        ns = argparse.Namespace(lang="es", mute=False, soft=renderer == "soft", unlock_all=False, seed=seed,
                                debug_scene=name, fullscreen=False)
        app = App(ns, headless=True, size=rng.choice([(1280, 720), (1024, 768), (1920, 1080), (800, 600)]),
                  prefer=renderer)
        ms = drive(app, frames, rng, escape_every=97, label=name)
        app.handle_event(pygame.event.Event(pygame.VIDEORESIZE, w=900, h=700, size=(900, 700)))
        ms2 = drive(app, 30, rng, label=name)
        app.quit()
        results.append((app.renderer.kind, name, (ms * frames + ms2 * 30) / (frames + 30), type(app.scene).__name__))
        report(*results[-1])
        app.close()
    return results


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--renderer", choices=("both", "soft", "auto", "gl"), default="both")
    p.add_argument("--frames", type=int, default=300)
    p.add_argument("--scenes", default="", help="comma separated (default: every registered debug scene)")
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args(argv)
    pygame.init()
    pygame.display.set_mode((1, 1))
    from keycap_gambit_gui import scenes
    names = [s for s in args.scenes.split(",") if s] or sorted(scenes.debug_scenes())
    pygame.display.quit()
    if args.renderer == "both":
        # each renderer in its own process with a time limit: a headless GL context on a CI virtual
        # machine without a GPU (macOS runners) can block forever inside the driver
        ok = True
        for r in ("soft", "auto"):
            frames = args.frames if r == "soft" else max(60, args.frames // 3)   # GL may be slow on CI
            cmd = [sys.executable, "-u", os.path.abspath(__file__), "--renderer", r,
                   "--frames", str(frames), "--seed", str(args.seed)]
            if args.scenes:
                cmd += ["--scenes", args.scenes]
            try:
                code = subprocess.run(cmd, timeout=240).returncode
            except subprocess.TimeoutExpired:
                if r == "auto" and sys.platform == "darwin":
                    print("  warning: the headless OpenGL context hung on this machine (a CI virtual machine "
                          "without a GPU); the software renderer passed above")
                    continue
                print(f"  renderer {r} timed out")
                code = 1
            ok = ok and code == 0
        print("SMOKE OK" if ok else "SMOKE FAILED")
        return 0 if ok else 1
    renderers = [args.renderer]
    ok = True
    for r in renderers:
        print(f"== renderer {r}", flush=True)
        try:
            run_one(r, args.frames, names, args.seed)
        except Exception:
            traceback.print_exc()
            ok = False
    print("SMOKE OK" if ok else "SMOKE FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
