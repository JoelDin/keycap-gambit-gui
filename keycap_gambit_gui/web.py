"""The browser build (pygbag / WebAssembly): what changes when the game runs in a web page.

There are no threads or child processes there, the file system is wiped on every page load and the
page needs the main loop to give control back every frame. Everything else is the same game.
"""

from __future__ import annotations

import os
import sys
import threading

WEB = sys.platform == "emscripten"
SAVE_KEY = "keycap-gambit-save"


def trace(msg: str) -> None:
    """In a web page: a progress line in the browser console (no-op on desktop)."""
    if not WEB:
        return
    try:
        import platform as _pf
        import time
        _pf.window.console.log(f"[kg] {time.monotonic():8.2f}s {msg}")
    except Exception:
        pass


def browser_lang() -> str | None:
    """The page's language (navigator.language, e.g. "es-ES" -> "es"), in a web page only."""
    if not WEB:
        return None
    try:
        import platform as _pf
        return str(_pf.window.navigator.language or "").split("-")[0].lower() or None
    except Exception:
        return None


def spawn(fn, *args) -> None:
    """Background work on desktop; in the browser (no threads) it simply runs now."""
    if WEB:
        fn(*args)
    else:
        threading.Thread(target=fn, args=args, daemon=True).start()


def _storage():
    try:
        import platform as _pf        # pygbag's bridge to the page's JavaScript (window, localStorage)
        return _pf.window.localStorage
    except Exception:
        return None


def restore_save(path: str) -> None:
    """Before the save is read: bring it back from the browser's localStorage."""
    if not WEB:
        return
    store = _storage()
    try:
        text = store.getItem(SAVE_KEY) if store is not None else None
    except Exception:
        text = None
    if text:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(str(text))
        except OSError:
            pass


def persist_save(path: str) -> None:
    """After every save: keep a copy in localStorage so it survives closing the tab."""
    if not WEB:
        return
    store = _storage()
    if store is None:
        return
    try:
        with open(path, encoding="utf-8") as f:
            store.setItem(SAVE_KEY, f.read())
    except Exception:
        pass


class _Profiler:
    """Profiles frames 300-600 and prints the heaviest functions to the browser console."""

    def __init__(self):
        import cProfile
        self.p = cProfile.Profile()
        self.on = False

    def frame(self, i: int) -> None:
        if i == 300 and not self.on:
            self.on = True
            self.p.enable()
        elif i == 600 and self.on:
            self.p.disable()
            self.on = False
            import io
            import pstats
            out = io.StringIO()
            pstats.Stats(self.p, stream=out).sort_stats("tottime").print_stats(30)
            for line in out.getvalue().splitlines():
                trace("prof " + line)


def profiler():
    if not WEB:
        return None
    try:
        import platform as _pf
        where = str(_pf.window.location.href)
    except Exception:
        where = ""
    if "profile" not in sys.argv and "#profile" not in where:   # pygbag may move #profile to sys.argv
        return None
    try:
        return _Profiler()
    except Exception as e:
        trace(f"profiler unavailable: {type(e).__name__}: {e}")
        return None
