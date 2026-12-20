"""Record the README trailer: real scenes, played by a typing bot, captured headless.

    python tools/trailer.py OUT_DIR            # capture every clip as numbered JPEG frames
    python tools/trailer_edit.py OUT_DIR       # cut, caption and encode them (see that file)

Each clip runs the real App (headless, shaders through EGL when available) from one of the debug
scenes, feeds scripted keys and a bot that types the words on screen, and keeps every second frame
(30 fps). Nothing touches the real save file.
"""

from __future__ import annotations

import argparse
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("KG_NO_MUSIC_RENDER", "1")

# (name, scene, frames, keys {frame: key}, bot start frame or None, bot speed (frames per key))
CLIPS = [
    ("boot", "boot", 200, {}, None, 0),
    ("menu", "menu", 150, {35: "DOWN", 60: "DOWN", 85: "DOWN", 110: "UP", 125: "UP", 140: "UP"}, None, 0),
    ("hand", "run_play", 1300, {}, 25, 3),
    ("boss", "run_blind_boss", 110, {}, None, 0),
    ("mirror", "run_boss", 200, {}, 10, 4),
    ("shop", "run_shop", 170, {40: "RIGHT", 75: "RIGHT", 110: "RIGHT", 145: "DOWN"}, None, 0),
    ("learn", "learn", 130, {40: "RIGHT", 70: "RIGHT", 100: "DOWN"}, None, 0),
    ("lesson", "lesson_drill", 200, {}, 10, 4),
    ("result", "free_result", 220, {}, None, 0),
    ("workshop", "workshop", 330, {30: "RIGHT", 60: "RIGHT", 95: "DOWN", 120: "RIGHT", 150: "RIGHT",
                                   185: "TAB", 215: "RIGHT", 245: "TAB"}, 270, 5),
    ("switches", "switches", 160, {30: "DOWN", 55: "DOWN", 80: "DOWN", 105: "DOWN", 130: "DOWN"}, None, 0),
]


def next_char(scene) -> str | None:
    """What the bot types next on this scene, or None if nothing to type."""
    s = getattr(scene, "session", None)
    if s is not None and hasattr(s, "words") and hasattr(s, "typed"):
        if getattr(scene, "state", "typing") not in ("ready", "typing"):
            return None
        fin = s.finished
        if (fin() if callable(fin) else fin):
            return None
        i = s.idx
        if i >= len(s.words):
            return None
        word, typed = s.words[i], s.typed[i]
        if typed == word:
            return " "
        if not word.startswith(typed):
            return "\b"
        return word[len(typed)]
    drills = getattr(scene, "drills", None)
    if drills and getattr(scene, "state", "") == "drill":
        exp = drills[-1].expected
        return exp() if callable(exp) else exp
    return None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out")
    p.add_argument("--only", default="", help="comma separated clip names")
    p.add_argument("--lang", default="en")
    args = p.parse_args(argv)

    import pygame
    from keycap_gambit import keysound as KS

    from keycap_gambit_gui.app import CODE_TO_SCANCODE, App
    from keycap_gambit_gui.shots import KEYS
    from keycap_gambit_gui.ui.keyboard import layout_of

    only = {c for c in args.only.split(",") if c}
    for name, scene, frames, keys, bot_at, speed in CLIPS:
        if only and name not in only:
            continue
        tmp = tempfile.mkdtemp(prefix="kg-trailer-")
        os.environ["KG_SAVE"] = os.path.join(tmp, "save.json")
        ns = argparse.Namespace(lang=args.lang, mute=True, soft=False, unlock_all=True, seed=11,
                                debug_scene=scene, fullscreen=False)
        app = App(ns, headless=True, size=(1280, 720), prefer="auto")
        layout = layout_of(app.save)
        rng = random.Random(3)
        out = os.path.join(args.out, name)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        pending: dict = {}
        next_key = bot_at or 0
        n = 0

        def add(f, e, pending=pending):
            pending.setdefault(f, []).append(e)

        def press(f, k):
            const, sc = KEYS[k]
            add(f, pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, const), scancode=sc, mod=0, unicode=""))
            add(f + 2, pygame.event.Event(pygame.KEYUP, key=getattr(pygame, const), scancode=sc, mod=0, unicode=""))

        def type_ch(f, ch, layout=layout):
            if ch == "\b":
                press(f, "BACKSPACE")
                return
            sc = CODE_TO_SCANCODE.get(KS.code_for(ch, layout), 0)
            add(f, pygame.event.Event(pygame.KEYDOWN, key=0, scancode=sc, mod=0, unicode=ch))
            add(f, pygame.event.Event(pygame.TEXTINPUT, text=ch))
            add(f + 2, pygame.event.Event(pygame.KEYUP, key=0, scancode=sc, mod=0, unicode=ch))

        for f, k in keys.items():
            press(f, k)
        for frame in range(1, frames + 1):
            if bot_at is not None and frame >= next_key:
                ch = next_char(app.scene)
                if ch is not None:
                    type_ch(frame, ch)
                    next_key = frame + speed + rng.choice((0, 0, 1, 2)) + (2 if ch == " " else 0)
                elif name == "hand" and getattr(app.scene, "state", "") == "scoring" and frame % 20 == 0:
                    pass
            for e in pending.pop(frame, []):
                app.inject(e)
            app.step(1 / 60)
            if frame % 2 == 0:
                n += 1
                pygame.image.save(app.snapshot(), os.path.join(out, f"{n:04d}.jpg"))
        print(f"{name:10} {n} frames  ({app.renderer.kind}, ended in {type(app.scene).__name__})")
        app.close()
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
