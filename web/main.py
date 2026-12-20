# /// script
# dependencies = ["numpy"]
# ///
"""Keycap Gambit in a web page (pygbag). tools/build_web.py copies this next to the game's packages."""

import asyncio
import os
import sys

import numpy  # noqa: F401  (pygbag loads what main.py imports at the top: numpy and pygame)
import pygame  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("XDG_CACHE_HOME", os.path.join(HERE, "cache"))   # the pre-rendered music
os.environ.setdefault("XDG_DATA_HOME", os.path.join(HERE, "data"))     # the save (mirrored to localStorage)
os.environ["KG_NO_MUSIC_RENDER"] = "1"


def log(msg: str) -> None:
    """Python's output goes to pygbag's hidden terminal: also send it to the browser console."""
    print(msg)
    try:
        import platform
        platform.window.console.log("[kg] " + msg)
    except Exception:
        pass


async def main():
    import traceback
    try:
        log("starting")
        from keycap_gambit_gui.__main__ import parse_args
        from keycap_gambit_gui.app import App
        argv = ["--soft", "--windowed"]
        for a in sys.argv:                   # pygbag passes the URL's #... here: #scene=run_shop opens it
            if str(a).startswith("scene="):
                argv += ["--debug-scene", str(a)[6:]]
        app = App(parse_args(argv))
        log(f"running · renderer {app.renderer.kind} · audio {app.audio.ok}")
        await app.main_loop_async()
    except BaseException:
        log("CRASH " + traceback.format_exc())
        raise


asyncio.run(main())
