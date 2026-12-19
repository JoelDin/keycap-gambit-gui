"""Scene registry: the one place where the home menu finds every other screen.

Teams plug in by creating their module with the expected function; nothing else to edit:

    hook        module (in this package)   function          owner
    play        run_select.py              open_play(app)    run
    continue    run_select.py              continue_run(app) run   (resume the saved run)
    learn       learn.py                   open_learn(app)   school
    free        free.py                    open_free(app)    school
    stats       stats.py                   open_stats(app)   school
    workshop    workshop.py                open_workshop(app) workshop
    options     options.py                 open_options(app) workshop (push an overlay)
    howto       howto.py                   open_howto(app)   workshop

Until a module exists its menu item opens the "coming soon" placeholder. (If you prefer other
module names, edit ``HOOKS``.) An exception inside your module is NOT swallowed.

For the screenshot harness (``--scene NAME``) any module here may define
``DEBUG_SCENES = {"shop": lambda app: ShopScene(app, ...)}``; they are discovered automatically.
"""

from __future__ import annotations

import importlib
import importlib.util
import pkgutil

HOOKS = {
    "play": ("run_select", "open_play"),
    "continue": ("run_select", "continue_run"),
    "learn": ("learn", "open_learn"),
    "free": ("free", "open_free"),
    "stats": ("stats", "open_stats"),
    "workshop": ("workshop", "open_workshop"),
    "options": ("options", "open_options"),
    "howto": ("howto", "open_howto"),
}

SOON_TITLES = {"play": "home.play", "continue": "menu.continue", "learn": "home.learn", "free": "home.free",
               "stats": "menu.stats", "workshop": "home.kb", "options": "menu.options", "howto": "menu.howto"}
MENU_ITEM = {"workshop": "kb"}


def _hook(name: str):
    mod, fn = HOOKS[name]
    full = f"{__name__}.{mod}"
    try:
        spec = importlib.util.find_spec(full)
    except (ImportError, ValueError):
        spec = None
    if spec is None:
        return None
    return getattr(importlib.import_module(full), fn, None)


def _open(name: str, app) -> None:
    f = _hook(name)
    if f is not None:
        f(app)
        return
    from .placeholder import SoonScene
    if name == "options":
        from .placeholder import SoonOverlay
        app.push(SoonOverlay(app, SOON_TITLES[name]))
        return
    app.goto(SoonScene(app, SOON_TITLES[name], MENU_ITEM.get(name, name)))


def open_play(app) -> None:
    _open("play", app)


def continue_run(app) -> None:
    _open("continue", app)


def open_learn(app) -> None:
    _open("learn", app)


def open_free(app) -> None:
    _open("free", app)


def open_stats(app) -> None:
    _open("stats", app)


def open_workshop(app) -> None:
    _open("workshop", app)


def open_options(app) -> None:
    _open("options", app)


def open_howto(app) -> None:
    _open("howto", app)


def go_menu(app, select: str | None = None, transition: str = "keys") -> None:
    """Back to the home menu (``select`` = item to highlight: "continue", "play", "learn"...)."""
    from .menu import MenuScene
    app.goto(MenuScene(app, select), transition)


# ------------------------------------------------------------------ first scene / debug
def _core_debug() -> dict:
    from .boot import BootScene, LangScene
    from .kbdemo import KeyboardDemo
    from .menu import MenuScene
    from .placeholder import SoonScene
    return {
        "boot": BootScene,
        "lang": LangScene,
        "menu": MenuScene,
        "kbdemo": KeyboardDemo,
        "soon": lambda app: SoonScene(app, "home.play", "play"),
    }


def debug_scenes() -> dict:
    """Every scene the harness can open by name (core + DEBUG_SCENES of team modules)."""
    out = dict(_core_debug())
    for info in pkgutil.iter_modules(__path__):
        if info.name in ("base", "boot", "menu", "placeholder", "kbdemo"):
            continue
        try:
            mod = importlib.import_module(f"{__name__}.{info.name}")
        except Exception as e:  # a broken team module must not hide the others in the harness
            print(f"[scenes] could not import {info.name}: {type(e).__name__}: {e}")
            continue
        extra = getattr(mod, "DEBUG_SCENES", None)
        if isinstance(extra, dict):
            out.update(extra)
    return out


def first_scene(app, debug: str | None = None):
    """Boot (which asks for the language on first launch), or a named scene for testing."""
    if debug:
        scenes = debug_scenes()
        if debug not in scenes:
            raise SystemExit(f"unknown scene {debug!r}; known: {', '.join(sorted(scenes))}")
        return scenes[debug](app)
    from .boot import BootScene
    return BootScene(app)
