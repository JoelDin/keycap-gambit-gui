"""The App: window + renderer, main loop, scene stack, transitions, input translation, toasts.

What scenes get (DESIGN.md §5)::

    app.goto(scene, transition="keys" | "ink" | "cut", origin=(x, y))
    app.push(overlay); app.pop()
    app.save            # keycap_gambit.save.Save: the SAME file as the terminal edition
    app.audio           # audio.Audio (play, play_switch, music, keys)
    app.run             # current engine.Run or None
    app.fx              # gfx.fx.FX: shake / flash / aberration / pulse / impact / hitstop
    app.toast(text, kind="info" | "good" | "bad" | "money", dur=2.2)
    app.time            # seconds since start (animation clock, slow frames clamped); app.dt the last dt
    app.now             # UNCLAMPED seconds since start: the clock for typing sessions (WPM, timed tests)
    app.mouse           # mouse position on the canvas (logical px)
    app.gui_pref(key) / app.set_gui_pref(key, value)   # save["gui"]: fullscreen, fx_quality, crt, shake
    app.typing_lang, app.music_scale_game()
    app.checkpoint(phase, shop=None, hand=None), app.save_and_leave(), app.end_run(),
    app.record_win(), app.load_saved_run(), app.discard_saved_run(), app.resume_run()

Global keys handled here: F11 / Alt+Enter toggle fullscreen.
"""

from __future__ import annotations

import locale
import math
import os
import sys
import time
import traceback
from collections import namedtuple

import pygame

from . import __version__
from . import audio as A
from . import config as C
from . import gfx
from .i18n import UI_LANGS, get_lang, set_lang, tg

Mods = namedtuple("Mods", "ctrl shift alt meta")

KEYNAMES = {
    pygame.K_ESCAPE: "ESC", pygame.K_RETURN: "ENTER", pygame.K_KP_ENTER: "ENTER",
    pygame.K_BACKSPACE: "BACKSPACE", pygame.K_TAB: "TAB", pygame.K_UP: "UP", pygame.K_DOWN: "DOWN",
    pygame.K_LEFT: "LEFT", pygame.K_RIGHT: "RIGHT", pygame.K_PAGEUP: "PGUP", pygame.K_PAGEDOWN: "PGDN",
    pygame.K_HOME: "HOME", pygame.K_END: "END", pygame.K_DELETE: "DELETE", pygame.K_INSERT: "INSERT",
}
for _i in range(1, 13):
    KEYNAMES[getattr(pygame, f"K_F{_i}")] = f"F{_i}"

# SDL scancodes (USB HID usage ids) -> physical key codes (KeyboardEvent.code, as keysound/kbdesign use)
SCANCODES = {**{4 + i: "Key" + chr(65 + i) for i in range(26)},
             **{30 + i: f"Digit{(i + 1) % 10}" for i in range(10)},
             40: "Enter", 41: "Escape", 42: "Backspace", 43: "Tab", 44: "Space", 45: "Minus", 46: "Equal",
             47: "BracketLeft", 48: "BracketRight", 49: "Backslash", 50: "Backslash", 51: "Semicolon",
             52: "Quote", 53: "Backquote", 54: "Comma", 55: "Period", 56: "Slash", 57: "CapsLock",
             **{58 + i: f"F{i + 1}" for i in range(12)},
             70: "PrintScreen", 71: "ScrollLock", 72: "Pause", 73: "Insert", 74: "Home", 75: "PageUp",
             76: "Delete", 77: "End", 78: "PageDown", 79: "ArrowRight", 80: "ArrowLeft", 81: "ArrowDown",
             82: "ArrowUp", 83: "NumLock", 84: "NumpadDivide", 85: "NumpadMultiply", 86: "NumpadSubtract",
             87: "NumpadAdd", 88: "NumpadEnter", **{89 + i: f"Numpad{i + 1}" for i in range(9)}, 98: "Numpad0",
             99: "NumpadDecimal", 100: "IntlBackslash", 101: "ContextMenu", 135: "IntlRo",
             224: "ControlLeft", 225: "ShiftLeft", 226: "AltLeft", 227: "MetaLeft", 228: "ControlRight",
             229: "ShiftRight", 230: "AltRight", 231: "MetaRight"}
CODE_TO_SCANCODE = {v: k for k, v in SCANCODES.items() if k != 50}

GUI_DEFAULTS = {"fullscreen": False, "fx_quality": "high", "crt": False, "shake": True,
                "renderer": "auto",      # "auto" (OpenGL when it works and is fast) | "soft"
                "gl_probe": None,        # "pending" while an OpenGL start is unproven (see _gl_guard)
                "gl_slow": 0}            # slow OpenGL starts in a row (the 2nd one switches to "soft")

MIN_WINDOW = (960, 540)
WATCH_FRAMES = 240          # frames the slow-GPU watchdog measures after a start / resize / fullscreen


def strict() -> bool:
    """Tests, smoke and KG_GUI_DEBUG re-raise errors that a player's session would only log."""
    return bool(os.environ.get("KG_GUI_DEBUG") or os.environ.get("KG_GUI_STRICT"))


def crash_log_path() -> str:
    from keycap_gambit.save import app_dir
    return os.path.join(app_dir(), "gui-crash.log")


def log_error(where: str) -> None:
    """Print the current exception and append it to the crash log (never raises)."""
    text = f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} v{__version__} · {where}\n{traceback.format_exc()}"
    try:
        print(text, file=sys.stderr)
    except Exception:
        pass
    try:
        path = crash_log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass

_LOCALE_NAMES = {"spanish": "es", "english": "en", "portuguese": "pt", "french": "fr", "galician": "gl"}


def system_lang() -> str:
    """Best guess of the OS language among the UI languages (env vars, then the locale)."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(var)
        if v:
            code = v.split(":")[0].split("_")[0].split(".")[0].lower()
            if code in UI_LANGS:
                return code
    try:
        loc = (locale.getlocale()[0] or "").lower()
    except (ValueError, TypeError):
        loc = ""
    code = loc.split("_")[0].split("-")[0]
    if code in UI_LANGS:
        return code
    for name, c in _LOCALE_NAMES.items():
        if loc.startswith(name):
            return c
    return "en"


class Toast:
    __slots__ = ("text", "kind", "t", "dur")

    def __init__(self, text, kind, dur):
        self.text, self.kind, self.t, self.dur = text, kind, 0.0, dur


TOAST_COLORS = {"info": (C.CREAM, C.INK), "good": (C.MINT, C.INK), "bad": (C.SIGNAL, C.CREAM),
                "error": (C.SIGNAL, C.CREAM), "money": (C.BRASS, C.INK), "accent": (C.BRASS, C.INK)}


class App:
    def __init__(self, args, *, headless: bool = False, size: tuple | None = None, prefer: str | None = None):
        from keycap_gambit import content as KC
        from keycap_gambit.save import Save

        self.args = args
        for name, default in (("unlock_all", False), ("mute", False), ("seed", None), ("lang", None),
                              ("debug_scene", None), ("soft", False), ("fullscreen", None)):
            if not hasattr(args, name):
                setattr(args, name, default)
        self.headless = headless
        A.init_mixer()
        pygame.init()
        from . import web
        from keycap_gambit.save import data_path
        web.restore_save(data_path())
        self.save = Save()
        web.trace("save loaded")
        if not headless and not web.WEB:          # after `pipx upgrade`: bring the app shortcuts up to date
            from . import shortcut
            web.spawn(shortcut.refresh_if_stale)
        if web.WEB:                                # in a web page: mirror every save to localStorage
            _write = self.save.write

            def _write_and_keep(_w=_write, _s=self.save):
                _w()
                web.persist_save(_s.path)
            self.save.write = _write_and_keep
        try:
            from .savefix import sanitize
            repaired = sanitize(self.save)
            if repaired:
                print(f"[save] repaired: {', '.join(sorted(set(repaired)))}", file=sys.stderr)
        except Exception:
            log_error("save sanitize")
            if strict():
                raise
        web.trace("save checked")
        gui = self.save.data.get("gui")
        if not isinstance(gui, dict):
            gui = {}
        for k, v in GUI_DEFAULTS.items():
            gui.setdefault(k, v)
        self.save["gui"] = gui
        if args.lang:
            self.save["ui_lang"] = args.lang
        bl = web.browser_lang()
        set_lang(self.save["ui_lang"] or (bl if bl in UI_LANGS else None) or system_lang())
        if args.unlock_all:
            self.save["unlocked"] = [k.id for k in KC.KEYBOARDS]

        web.trace("language set")
        # ---------------------------------------------------------- window / renderer
        self.fullscreen = False
        self.focused = True
        self.minimized = False
        self.bg_phase = 0.0
        self._watch = {"left": 0, "ema": 0.0, "stage": 0, "since_low": 0}
        self._gl_proven = True
        self._gl_frames0 = 0
        notice = None
        asked = prefer or ("soft" if args.soft else "auto")
        prefer = asked
        if headless:
            if pygame.display.get_surface() is None:
                pygame.display.set_mode(size or C.SIZE)
            self.renderer = gfx.create(size or C.SIZE, headless=True, prefer=prefer)
        else:
            if prefer != "soft" and gui.get("renderer") == "soft":
                prefer = "soft"
            elif prefer != "soft" and gui.get("gl_probe") == "pending":
                prefer = "soft"                # the last start died inside the OpenGL driver
                gui["renderer"] = "soft"
                gui["gl_probe"] = None
                notice = tg("gui.gl_failed")
            if prefer != "soft":               # guard: if the driver crashes the process, next start is soft
                gui["gl_probe"] = "pending"
                self.save.write()
            pygame.display.set_icon(_window_icon())
            web.trace("icon drawn")
            self.renderer = gfx.create(self._initial_window_size(), headless=False, prefer=prefer,
                                       title="Keycap Gambit", icon=_window_icon())
            if self.renderer.kind == "gl":
                self._gl_proven = False
                self._watch["left"] = WATCH_FRAMES
            elif gui.get("gl_probe") == "pending":
                gui["gl_probe"] = None
                self.save.write()
            web.trace("window open")
            if not web.WEB:                    # a web page has no window to size or make fullscreen
                self._set_min_size()
                want_full = gui["fullscreen"] if args.fullscreen is None else args.fullscreen
                if want_full:
                    self._apply_fullscreen(True)
            pygame.key.set_repeat(380, 38)
            web.trace("key repeat set")
            pygame.key.start_text_input()
            web.trace("text input on")
        self.renderer.set_quality(gui["fx_quality"])
        self.canvas = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        self.cover = None              # transition layer over the whole window (when it has margins)
        self.draws_direct = False
        web.trace("renderer ready")

        # ---------------------------------------------------------- systems
        self.audio = A.Audio(enabled=self.save["sound"] and not args.mute, sfx_vol=self.save["sfx_vol"],
                             music_vol=self.save["music_vol"],
                             render_music=os.environ.get("KG_NO_MUSIC_RENDER") != "1")
        self.fx = gfx.FX()
        self.fx.shake_scale = 1.0 if gui["shake"] else 0.0
        self.palette = gfx.PaletteBlend("boot")
        web.trace("audio ready")
        self.frame = gfx.Frame()
        self.run = None
        self.scene = None
        self.overlays: list = []
        self.transition = None
        self._pending = None
        self.toasts: list = []
        self.time = 0.0
        self.now = 0.0        # UNCLAMPED seconds since start: use it for typing clocks (WPM, timed tests)
        self.dt = 1 / 60
        self.frames = 0
        self.running = True
        self.mouse = (C.W // 2, C.H // 2)
        self.held_codes: set = set()
        self._injected: list = []
        self.clock = pygame.time.Clock()
        self.perf = {"update": 0.0, "draw": 0.0, "present": 0.0}
        if notice:
            self.toast(notice, "info", 4.5)
        elif self.renderer.kind == "soft" and prefer != "soft" and not headless:
            self.toast(tg("gui.soft"), "info", 3.5)

        from .ui import fonts
        fonts.prewarm()                       # once per process: no glyph hitch on first frames
        web.trace("fonts ready")
        from . import scenes
        start = scenes.first_scene(self, args.debug_scene)
        self._activate(start, first=True)
        # startup garbage out of the way: no long gen-2 collection in the first frames
        import gc
        gc.collect()
        if hasattr(gc, "freeze"):
            gc.freeze()

    # ================================================================ properties
    @property
    def top(self):
        return self.overlays[-1] if self.overlays else self.scene

    @property
    def keyplayer(self):
        """Compatibility with logic helpers written for the terminal App (``practice.keys_of``)."""
        return self.audio.keys

    @keyplayer.setter
    def keyplayer(self, value):
        pass

    @property
    def typing_lang(self) -> str:
        return self.save["typing_lang"] or get_lang()

    def music_scale_game(self) -> float:
        return 0.55 if self.save["music_in_game"] else 0.0

    def gui_pref(self, key: str):
        return self.save["gui"].get(key, GUI_DEFAULTS.get(key))

    def set_gui_pref(self, key: str, value) -> None:
        """Change a desktop-only setting and apply it right away (saved on ``save.write()``)."""
        self.save["gui"][key] = value
        if key == "fullscreen" and bool(value) != self.fullscreen:
            self.toggle_fullscreen()
        elif key == "fx_quality":
            self.renderer.set_quality(value)
        elif key == "shake":
            self.fx.shake_scale = 1.0 if value else 0.0
        elif key == "renderer":
            self.save["gui"]["gl_slow"] = 0
            if value != "soft":
                self.save["gui"]["gl_probe"] = None    # "auto" again: OpenGL is retried
            self._switch_renderer("soft" if value == "soft" else "auto")
            if value != "soft" and self.renderer.kind != "gl":
                self.save["gui"]["renderer"] = "soft"  # no usable OpenGL here: keep the switch honest
                self.toast(tg("gui.soft"), "info", 3.0)

    # ================================================================ navigation
    def goto(self, scene, transition: str | None = "keys", origin=None) -> None:
        """Replace the current scene (and overlays) with ``scene`` behind a transition."""
        from .ui import transitions
        if transition == "cut" or self.headless and transition == "none":
            self._swap(scene)
            return
        if self.transition is not None and self.transition.covering:
            self._pending = scene          # still covering: just change where we're going
            return
        self.transition = transitions.make(transition, origin, self.window_bounds())
        if self.transition is None:
            self._swap(scene)
            return
        self._pending = scene
        if self.transition.kind == "keys":
            self.audio.play("discard", 0.7)

    def window_bounds(self) -> pygame.Rect:
        """The whole window in canvas coordinates: the canvas itself, plus the margins a window
        that is not 16:9 leaves around it (a 16:10 screen, a maximised window)."""
        full = pygame.Rect(0, 0, C.W, C.H)
        if sys.platform == "emscripten":         # a web page: the canvas is the whole page
            return full
        try:
            cr, (w, h) = self.renderer.canvas, self.renderer.size
        except Exception:
            return full
        s = cr.width / C.W
        if s <= 0:
            return full
        left, top = math.ceil(cr.x / s), math.ceil(cr.y / s)
        right, bottom = math.ceil((w - cr.right) / s), math.ceil((h - cr.bottom) / s)
        return pygame.Rect(-left, -top, C.W + left + right, C.H + top + bottom)

    def _swap(self, scene) -> None:
        for o in reversed(self.overlays):
            o.leave()
        self.overlays.clear()
        if self.scene is not None:
            self.scene.leave()
        self._activate(scene)

    def _activate(self, scene, first: bool = False) -> None:
        self.scene = scene
        scene.age = 0.0
        scene.covered = False
        if scene.palette:
            self.palette.set(scene.palette, instant=first)
        self._apply_music(scene)
        scene.enter()

    def _apply_music(self, scene) -> None:
        if scene.music is None:
            return
        self.audio.music(scene.music or None, scene.music_scale)

    def push(self, overlay) -> None:
        below = self.top
        if below is not None:
            below.covered = True
        overlay.covered = False
        self.overlays.append(overlay)
        overlay.age = 0.0
        if overlay.palette:
            self.palette.set(overlay.palette)
        if overlay.music is not None:
            self._apply_music(overlay)
        overlay.enter()

    def pop(self) -> None:
        popped = None
        if self.overlays:
            popped = self.overlays.pop()
            popped.leave()
        top = self.top
        if top is not None:
            top.covered = False
            if popped is not None and popped.music is not None:
                below = next((o for o in reversed(self.overlays) if o.music is not None), self.scene)
                if below is not None:
                    self._apply_music(below)
            if top.palette:
                self.palette.set(top.palette)
            elif self.scene is not None and self.scene.palette:
                self.palette.set(self.scene.palette)
            if hasattr(top, "resumed"):
                top.resumed()

    def toast(self, text: str, kind: str = "info", dur: float = 2.2) -> None:
        self.toasts = [t for t in self.toasts if t.text != text][-2:]
        self.toasts.append(Toast(text, kind, dur))

    def quit(self) -> None:
        """Leave the game (saving the run in progress exactly where it is)."""
        self._save_on_exit()
        self.running = False

    # ================================================================ runs (same as the terminal App)
    def checkpoint(self, phase: str, shop=None, hand: dict | None = None) -> None:
        """Save the run in progress so it can be continued after closing the game."""
        if self.run:
            self.save.store_run({"phase": phase, "run": self.run.to_dict(),
                                 "shop": shop.to_dict() if shop else None, "hand": hand})

    def save_and_leave(self) -> None:
        """Keep the run exactly where it is and go back to the home menu."""
        if self.scene is not None and hasattr(self.scene, "save_point"):
            self.scene.save_point()
        self.run = None
        from . import scenes
        scenes.go_menu(self, select="continue")

    def end_run(self) -> list:
        """The run is over (lost or abandoned): count it and forget the saved copy."""
        run = self.run
        if not run:
            return []
        new = self.save.record_run(run, run.won, count=not run.recorded)
        run.recorded = True
        self.save.store_run(None)
        return new

    def record_win(self) -> list:
        run = self.run
        new = self.save.record_run(run, True, count=not run.recorded)
        run.recorded = True
        self.checkpoint("victory")
        return new

    def load_saved_run(self):
        from keycap_gambit.engine import Run
        snap = self.save.saved_run()
        if not snap:
            return None
        try:
            return Run.from_dict(snap["run"])
        except (KeyError, TypeError, ValueError):
            self.save.store_run(None)
            return None

    def discard_saved_run(self) -> None:
        """Starting a new run abandons the saved one (it still counts as played)."""
        old = self.load_saved_run()
        if old is not None:
            self.save.record_run(old, old.won, count=not old.recorded)
        self.save.store_run(None)

    def resume_run(self) -> None:
        from . import scenes
        scenes.continue_run(self)

    def _save_on_exit(self) -> None:
        try:
            if self.run and self.scene is not None and hasattr(self.scene, "save_point"):
                self.scene.save_point()
        except Exception:
            log_error("save_point on exit")
            if strict():
                self._mark_gl_ok()
                self.save.write()
                raise
        self._mark_gl_ok()
        self.save.write()

    def _mark_gl_ok(self) -> None:
        """A clean exit (or a Python error) is not a driver crash: clear the pending probe."""
        if not self._gl_proven:
            self._gl_proven = True
            if self.save["gui"].get("gl_probe") == "pending":
                self.save["gui"]["gl_probe"] = "ok"

    # ================================================================ window
    def _initial_window_size(self) -> tuple:
        if sys.platform == "emscripten":
            return C.SIZE                  # a web page: the canvas is 1280x720 and the page scales it
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError):
            return C.SIZE
        s = min((dw * 0.85) / C.W, (dh * 0.85) / C.H)       # the canvas scales: no 1.0 cap (HiDPI)
        s = max(s, min(1.0, MIN_WINDOW[0] / C.W))
        return (int(C.W * s), int(C.H * s))

    @staticmethod
    def _window():
        if sys.platform == "emscripten":
            return None
        try:
            return pygame.Window.from_display_module()
        except Exception:
            return None

    def _set_min_size(self) -> None:
        win = self._window()
        if win is not None:
            try:
                win.minimum_size = MIN_WINDOW
            except Exception:
                pass

    def _apply_fullscreen(self, want: bool) -> None:
        """Desktop fullscreen through pygame.Window (works for OpenGL and software windows on
        Windows, macOS, X11 and Wayland, without recreating the GL context); toggle_fullscreen last."""
        win = self._window()
        done = False
        if win is not None:
            try:
                if want:
                    win.set_fullscreen(desktop=True)
                else:
                    win.set_windowed()
                done = True
            except Exception:
                done = False
        if not done:
            try:
                if bool(pygame.display.is_fullscreen()) != want:
                    pygame.display.toggle_fullscreen()
            except (pygame.error, AttributeError):
                return
        try:
            self.fullscreen = bool(pygame.display.is_fullscreen())
        except (pygame.error, AttributeError):
            self.fullscreen = want
        self._sync_size()

    def toggle_fullscreen(self, remember: bool = True) -> None:
        if self.headless:
            return
        self._apply_fullscreen(not self.fullscreen)
        if remember:
            self.save["gui"]["fullscreen"] = self.fullscreen
            self.save.write()

    def _sync_size(self) -> None:
        if self.headless:
            return
        try:
            w, h = pygame.display.get_window_size()
        except pygame.error:
            return
        if (w, h) != tuple(self.renderer.size) and self.renderer.kind == "gl":
            self._watch["left"] = max(self._watch["left"], WATCH_FRAMES // 2)
        self.renderer.resize(w, h)

    def to_canvas(self, pos) -> tuple:
        """Window px -> logical canvas px."""
        cr = self.renderer.canvas
        s = cr.width / C.W
        return ((pos[0] - cr.x) / s, (pos[1] - cr.y) / s)

    # ================================================================ input
    def inject(self, event: pygame.event.Event) -> None:
        """Queue a synthetic event (used by the shots harness and tests)."""
        self._injected.append(event)

    def _mods(self, raw: int) -> Mods:
        return Mods(bool(raw & pygame.KMOD_CTRL), bool(raw & pygame.KMOD_SHIFT), bool(raw & pygame.KMOD_ALT),
                    bool(raw & pygame.KMOD_GUI))

    def handle_event(self, ev) -> None:
        et = ev.type
        if et == pygame.QUIT:
            self.quit()
            return
        if et in (pygame.VIDEORESIZE, getattr(pygame, "WINDOWRESIZED", -1), getattr(pygame, "WINDOWSIZECHANGED", -2)):
            self._sync_size()
            return
        blocked = self.transition is not None and self.transition.covering
        top = self.top
        if et == pygame.KEYDOWN:
            raw = getattr(ev, "mod", 0)
            mods = self._mods(raw)
            if ev.key == pygame.K_F11 or (ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and mods.alt):
                self.toggle_fullscreen()
                self.toast(tg("gui.fullscreen") if self.fullscreen else tg("gui.windowed"), "info", 1.2)
                return
            code = SCANCODES.get(getattr(ev, "scancode", -1))
            if code is not None and code not in self.held_codes:
                self.held_codes.add(code)
                if not blocked and top is not None:
                    if getattr(top, "key_sounds", False):
                        self.audio.keys.down(code)
                    top.on_key_event("down", code)
            if blocked or top is None:
                return
            name = self._keyname(ev, mods)
            if name:
                top.on_key(name, mods)
        elif et == pygame.KEYUP:
            code = SCANCODES.get(getattr(ev, "scancode", -1))
            if code is not None and code in self.held_codes:
                self.held_codes.discard(code)
                if code in self.audio.keys.held:
                    self.audio.keys.up(code)
                if top is not None:
                    top.on_key_event("up", code)
        elif et == pygame.TEXTINPUT:
            if blocked or top is None:
                return
            for ch in ev.text:
                if ch.isprintable() or ch == " ":
                    top.on_text(ch)
        elif et in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            self.mouse = self.to_canvas(ev.pos)
            if blocked or top is None:
                return
            if et == pygame.MOUSEMOTION:
                top.on_mouse("move", self.mouse, 0)
            elif ev.button in (1, 2, 3):
                top.on_mouse("down" if et == pygame.MOUSEBUTTONDOWN else "up", self.mouse, ev.button)
        elif et == pygame.MOUSEWHEEL:
            if not blocked and top is not None:
                top.on_mouse("wheel", self.mouse, ev.y)
        elif et == getattr(pygame, "WINDOWFOCUSLOST", -3):
            self._set_focus(False)
        elif et == getattr(pygame, "WINDOWFOCUSGAINED", -4):
            self._set_focus(True)
        elif et == getattr(pygame, "WINDOWMINIMIZED", -5):
            self.minimized = True
            self._set_focus(False)
        elif et in (getattr(pygame, "WINDOWRESTORED", -6), getattr(pygame, "WINDOWSHOWN", -7),
                    getattr(pygame, "WINDOWEXPOSED", -8)):
            self.minimized = False

    def _set_focus(self, focused: bool) -> None:
        """Window focus changed: release every held key and tell the scenes (``on_focus``)."""
        if not focused:
            top = self.top
            for code in list(self.held_codes):
                self.held_codes.discard(code)
                if code in self.audio.keys.held:
                    self.audio.keys.up(code)
                if top is not None:
                    top.on_key_event("up", code)
        if focused == self.focused:
            return
        self.focused = focused
        for sc in [self.scene] + list(self.overlays):
            if sc is not None and hasattr(sc, "on_focus"):
                sc.on_focus(focused)

    @staticmethod
    def _keyname(ev, mods: Mods) -> str | None:
        k = ev.key
        if k == pygame.K_BACKSPACE and (mods.ctrl or mods.alt):
            return "CTRL_W"
        if k == pygame.K_TAB and mods.shift:
            return "BTAB"
        name = KEYNAMES.get(k)
        if name:
            return name
        if mods.ctrl and not mods.alt and pygame.K_a <= k <= pygame.K_z:
            return "CTRL_" + chr(k).upper()
        return None

    # ================================================================ frame
    def step(self, dt: float, real_dt: float | None = None) -> None:
        """One frame: events, update, draw, present.

        ``dt`` drives animation (the main loop clamps it to 1/20 s); ``real_dt`` is the true
        elapsed time (defaults to ``dt``) and advances ``app.now``, the clock typing sessions use,
        so slow frames, window drags or GC pauses never shrink typing time."""
        t0 = time.perf_counter()
        self.now += max(0.0, dt if real_dt is None else real_dt)
        self.dt = dt
        events = pygame.event.get()
        if self._injected:
            events = events + self._injected
            self._injected = []
        for ev in events:
            self.handle_event(ev)
            if not self.running:
                return
        self.time += dt
        self.frames += 1
        self.fx.update(dt)
        sdt = self.fx.consume_hitstop(dt)
        self.palette.update(dt)
        self.audio.update(dt)
        if self.transition is not None:
            if self.transition.update(dt) and self._pending is not None:
                scene, self._pending = self._pending, None
                self._swap(scene)
            if self.transition.phase == "done":
                self.transition = None
        if self.scene is not None:
            self.scene.age += sdt
            self.scene.update(sdt)
        for o in list(self.overlays):
            o.age += sdt
            o.update(sdt)
        for t in self.toasts:
            t.t += dt
        self.toasts = [t for t in self.toasts if t.t < t.dur + 0.4]
        # the marbling phase is accumulated (speed follows the energy): it never jumps
        self.bg_phase += dt * (1.0 + 1.33 * self.fx.intensity)
        t1 = time.perf_counter()
        if self.minimized and not self.headless:
            return                                   # nothing to show: skip draw and present
        self.draws_direct = getattr(self.renderer, "direct", False) and self.renderer.size == C.SIZE
        first = 0
        if self.draws_direct:
            # web page: draw straight onto the screen. An overlay holding a fresh cached backdrop
            # repaints everything below it, so the scene and lower overlays are not drawn at all.
            fresh = [i for i, o in enumerate(self.overlays) if o.backdrop_fresh()]
            first = fresh[-1] if fresh else 0
            surf = self.renderer.begin(self.frame, dt) if not fresh else pygame.display.get_surface()
        else:
            surf = self.canvas
            surf.fill((0, 0, 0, 0))
        if self.scene is not None and not (self.draws_direct and fresh):
            self.scene.draw(surf)
        for o in self.overlays[first:]:
            o.draw(surf)
        cover = None
        if self.transition is not None:
            b = self.transition.bounds
            if b.size == C.SIZE or self.draws_direct:
                self.transition.draw(surf)
            else:                                    # the window has margins: cover them too
                if self.cover is None or self.cover.get_size() != b.size:
                    self.cover = pygame.Surface(b.size, pygame.SRCALPHA)
                self.cover.fill((0, 0, 0, 0))
                self.transition.draw(self.cover, (-b.x, -b.y))
                cover = (self.cover, b)
        elif self.cover is not None:
            self.cover = None
        self._draw_toasts(surf)
        t2 = time.perf_counter()
        fr = self.frame
        fr.time = self.time
        fr.phase = self.bg_phase
        fr.palette = self.palette.floats()
        fr.energy = self.fx.intensity
        fr.shake = self.fx.offset
        fr.flash = self.fx.flash_amt if self.gui_pref("shake") else min(self.fx.flash_amt, 0.35)
        fr.flash_color = self.fx.flash_color
        fr.aberr = self.fx.aberr if self.gui_pref("shake") else min(self.fx.aberr, 1.5)
        fr.aberr_dir = self.fx.aberr_dir
        fr.crt = bool(self.gui_pref("crt"))
        fr.quality = self.gui_pref("fx_quality")
        watching = self.renderer.kind == "gl" and not self.headless and self._watch["left"] > 0
        try:
            if self.renderer.kind == "soft":
                self.renderer.present(surf, fr, dt=dt, cover=cover)
            else:
                self.renderer.present(surf, fr, sync=watching, cover=cover)
        except Exception as e:                       # a driver hiccup mid-game: go software
            if self.renderer.kind == "soft":
                raise
            gfx._log(f"GL present failed, switching to software: {e}")
            self._fallback_soft()
        if watching:
            self._watchdog()
        if not self._gl_proven and self.renderer.kind == "gl" and self.frames - self._gl_frames0 >= 120:
            self._mark_gl_ok()
            self.save.write()
        t3 = time.perf_counter()
        k = 0.05
        self.perf["update"] += ((t1 - t0) * 1000 - self.perf["update"]) * k
        self.perf["draw"] += ((t2 - t1) * 1000 - self.perf["draw"]) * k
        self.perf["present"] += ((t3 - t2) * 1000 - self.perf["present"]) * k

    def _watchdog(self) -> None:
        """Slow GPU (VM, remote desktop, software GL that slipped through): lower the quality,
        then switch to the software renderer and remember it."""
        w = self._watch
        ms = getattr(self.renderer, "last_ms", 0.0)
        w["ema"] = ms if w["ema"] == 0.0 else w["ema"] + (ms - w["ema"]) * 0.08
        w["left"] -= 1
        if self.frames - self._gl_frames0 < 10:
            return                                   # shader warm-up
        audio = getattr(self, "audio", None)
        busy = audio is not None and not (audio.ready_sfx.is_set() and audio.ready_music.is_set())
        if busy or not self.focused or self.minimized:
            # sounds still being synthesised, or the window hidden: those frames say nothing about the GPU
            w["ema"], w["left"] = 0.0, max(w["left"], 60)
            return
        if w["stage"] == 0 and w["ema"] > 14.0 and self.renderer.quality != "low":
            self.renderer.set_quality("low")
            w["stage"], w["since_low"], w["ema"] = 1, 0, 0.0
            w["left"] = max(w["left"], 130)
        elif w["stage"] == 1:
            w["since_low"] += 1
            if w["since_low"] >= 120 and w["ema"] > 22.0:
                # one slow start can be a busy machine: only the second one in a row sticks
                gui = self.save["gui"]
                n = gui.get("gl_slow")
                gui["gl_slow"] = (n if isinstance(n, int) else 0) + 1
                if gui["gl_slow"] >= 2:
                    gui["renderer"] = "soft"
                self._mark_gl_ok()
                self.save.write()
                self._fallback_soft()
                w["left"] = 0
        if w["left"] <= 0 and self.renderer.kind == "gl" and self.save["gui"].get("gl_slow"):
            self.save["gui"]["gl_slow"] = 0          # it ran fine this time

    def _fallback_soft(self) -> None:
        self._switch_renderer("soft")
        self.toast(tg("gui.soft"), "info", 3.0)

    def _switch_renderer(self, prefer: str) -> None:
        """Reopen the window with another renderer ("soft" or "auto"), keeping size and fullscreen."""
        if (prefer == "soft") == (self.renderer.kind == "soft"):
            return
        size = self.renderer.size
        try:
            self.renderer.close()
        except Exception:
            pass
        if self.headless:
            self.renderer = gfx.create(size, headless=True, prefer=prefer)
        else:
            was_full = self.fullscreen
            pygame.display.quit()
            pygame.display.init()
            pygame.display.set_icon(_window_icon())
            self.renderer = gfx.create(size, headless=False, prefer=prefer, title="Keycap Gambit")
            self._set_min_size()
            self.fullscreen = False
            if was_full:
                self._apply_fullscreen(True)
            pygame.key.set_repeat(380, 38)
            pygame.key.start_text_input()
        self._mark_gl_ok()
        self.renderer.set_quality(self.gui_pref("fx_quality"))
        if self.renderer.kind == "gl" and not self.headless:
            self._watch = {"left": WATCH_FRAMES, "ema": 0.0, "stage": 0, "since_low": 0}
            self._gl_proven = False            # same crash guard as a start: proven after 120 frames
            self._gl_frames0 = self.frames
            self.save["gui"]["gl_probe"] = "pending"
            self.save.write()

    def _draw_toasts(self, surf) -> None:
        if not self.toasts:
            return
        from .ui import draw as D
        from .ui import fonts
        from .ui.tween import ease
        y = C.H - 70
        for t in reversed(self.toasts):
            face, ink = TOAST_COLORS.get(t.kind, TOAST_COLORS["info"])
            tw, th = fonts.measure(t.text, 26, "ui")
            w, h = tw + 56, 46
            if t.t < 0.35:
                k = ease("out_back", t.t / 0.35)
            elif t.t > t.dur:
                k = 1 - ease("in_cubic", (t.t - t.dur) / 0.4)
            else:
                k = 1.0
            yy = int(y + (1 - k) * 120)
            r = pygame.Rect(C.W // 2 - w // 2, yy - h, w, h)
            D.panel(surf, r, fill=face, shadow=5, radius=5, ticket=True, highlight=False)
            fonts.draw(surf, t.text, r.center, 26, ink, "ui", "center")
            y -= h + 14

    async def main_loop_async(self) -> int:
        """The browser's main loop: one frame, then hand control back to the page."""
        import asyncio

        from . import web
        n, acc = 0, 0.0
        prof = web.profiler()                            # page URL ending in #profile: where frames go
        try:
            while self.running:
                dt = self.clock.tick() / 1000.0          # the page paces the frames (requestAnimationFrame)
                if prof is not None:
                    prof.frame(self.frames)
                self.step(min(dt, 1 / 20), dt)
                n, acc = n + 1, acc + dt
                if acc >= 3.0:
                    pf = self.perf
                    web.trace(f"{n / acc:.0f} fps · {type(self.top).__name__ if self.top else '-'} · update "
                              f"{pf['update']:.1f} draw {pf['draw']:.1f} present {pf['present']:.1f} ms")
                    n, acc = 0, 0.0
                await asyncio.sleep(0)
        except Exception:
            log_error("main loop")
            try:
                self._save_on_exit()
            except Exception:
                pass
            raise
        return 0

    def main_loop(self) -> int:
        """Run until quit. (Not called ``run``: ``app.run`` is the engine Run.)"""
        vsync = False
        try:
            vsync = self.renderer.kind == "gl" and bool(pygame.display.is_vsync())
        except Exception:
            vsync = False
        try:
            while self.running:
                if self.minimized:
                    dt = self.clock.tick(10) / 1000.0
                else:                                # with vsync the swap paces us: only a safety cap
                    dt = self.clock.tick(240 if vsync else C.FPS) / 1000.0
                self.step(min(dt, 1 / 20), dt)
        except KeyboardInterrupt:
            self._save_on_exit()
        except Exception:
            log_error("main loop")
            try:
                self._save_on_exit()
            except Exception:
                pass
            raise
        finally:
            self.close()
        return 0

    def snapshot(self) -> pygame.Surface:
        return self.renderer.snapshot()

    def close(self) -> None:
        try:
            self.audio.close()
        except Exception:
            pass
        try:
            self.renderer.close()
        except Exception:
            pass


def _window_icon() -> pygame.Surface:
    """A brass keycap with a knight (the gambit) as the window icon."""
    s = pygame.Surface((64, 64), pygame.SRCALPHA)
    try:
        from .ui import draw as D
        D.keycap(s, pygame.Rect(4, 4, 56, 56), C.BRASS, "♞", C.INK, depth=10, size=40, radius=9, border=3)
    except Exception:
        s.fill(C.BRASS)
    return s


def version_line() -> str:
    return f"v{__version__} · Python {sys.version_info.major}.{sys.version_info.minor} · pygame-ce {pygame.version.ver}"
