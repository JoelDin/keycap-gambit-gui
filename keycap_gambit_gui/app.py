"""The App: window + renderer, main loop, scene stack, transitions, input translation, toasts.

What scenes get (DESIGN.md §5)::

    app.goto(scene, transition="keys" | "ink" | "cut", origin=(x, y))
    app.push(overlay); app.pop()
    app.save            # keycap_gambit.save.Save: the SAME file as the terminal edition
    app.audio           # audio.Audio (play, play_switch, music, keys)
    app.run             # current engine.Run or None
    app.fx              # gfx.fx.FX: shake / flash / aberration / pulse / impact / hitstop
    app.toast(text, kind="info" | "good" | "bad" | "money", dur=2.2)
    app.time            # seconds since start; app.dt the last frame's dt
    app.mouse           # mouse position on the canvas (logical px)
    app.gui_pref(key) / app.set_gui_pref(key, value)   # save["gui"]: fullscreen, fx_quality, crt, shake
    app.typing_lang, app.music_scale_game()
    app.checkpoint(phase, shop=None, hand=None), app.save_and_leave(), app.end_run(),
    app.record_win(), app.load_saved_run(), app.discard_saved_run(), app.resume_run()

Global keys handled here: F11 / Alt+Enter toggle fullscreen.
"""

from __future__ import annotations

import locale
import os
import sys
import time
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

GUI_DEFAULTS = {"fullscreen": False, "fx_quality": "high", "crt": False, "shake": True}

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
        self.save = Save()
        gui = self.save.data.get("gui")
        if not isinstance(gui, dict):
            gui = {}
        for k, v in GUI_DEFAULTS.items():
            gui.setdefault(k, v)
        self.save["gui"] = gui
        if args.lang:
            self.save["ui_lang"] = args.lang
        set_lang(self.save["ui_lang"] or system_lang())
        if args.unlock_all:
            self.save["unlocked"] = [k.id for k in KC.KEYBOARDS]

        # ---------------------------------------------------------- window / renderer
        self.fullscreen = False
        prefer = prefer or ("soft" if args.soft else "auto")
        if headless:
            if pygame.display.get_surface() is None:
                pygame.display.set_mode(size or C.SIZE)
            self.renderer = gfx.create(size or C.SIZE, headless=True, prefer=prefer)
        else:
            pygame.display.set_icon(_window_icon())
            self.renderer = gfx.create(self._initial_window_size(), headless=False, prefer=prefer,
                                       title="Keycap Gambit")
            want_full = gui["fullscreen"] if args.fullscreen is None else args.fullscreen
            if want_full:
                self.toggle_fullscreen(remember=False)
            pygame.key.set_repeat(380, 38)
            pygame.key.start_text_input()
        self.renderer.set_quality(gui["fx_quality"])
        self.canvas = pygame.Surface(C.SIZE, pygame.SRCALPHA)

        # ---------------------------------------------------------- systems
        self.audio = A.Audio(enabled=self.save["sound"] and not args.mute, sfx_vol=self.save["sfx_vol"],
                             music_vol=self.save["music_vol"],
                             render_music=os.environ.get("KG_NO_MUSIC_RENDER") != "1")
        self.fx = gfx.FX()
        self.fx.shake_scale = 1.0 if gui["shake"] else 0.0
        self.palette = gfx.PaletteBlend("boot")
        self.frame = gfx.Frame()
        self.run = None
        self.scene = None
        self.overlays: list = []
        self.transition = None
        self._pending = None
        self.toasts: list = []
        self.time = 0.0
        self.dt = 1 / 60
        self.frames = 0
        self.running = True
        self.mouse = (C.W // 2, C.H // 2)
        self.held_codes: set = set()
        self._injected: list = []
        self.clock = pygame.time.Clock()
        self.perf = {"update": 0.0, "draw": 0.0, "present": 0.0}
        if self.renderer.kind == "soft" and prefer != "soft" and not headless:
            self.toast(tg("gui.soft"), "info", 3.5)

        from . import scenes
        start = scenes.first_scene(self, args.debug_scene)
        self._activate(start, first=True)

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
        self.transition = transitions.make(transition, origin)
        if self.transition is None:
            self._swap(scene)
            return
        self._pending = scene
        if self.transition.kind == "keys":
            self.audio.play("discard", 0.7)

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
        if scene.palette:
            self.palette.set(scene.palette, instant=first)
        self._apply_music(scene)
        scene.enter()

    def _apply_music(self, scene) -> None:
        if scene.music is None:
            return
        self.audio.music(scene.music or None, scene.music_scale)

    def push(self, overlay) -> None:
        self.overlays.append(overlay)
        overlay.age = 0.0
        if overlay.palette:
            self.palette.set(overlay.palette)
        if overlay.music is not None:
            self._apply_music(overlay)
        overlay.enter()

    def pop(self) -> None:
        if self.overlays:
            self.overlays.pop().leave()
        top = self.top
        if top is not None:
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
            pass
        self.save.write()

    # ================================================================ window
    def _initial_window_size(self) -> tuple:
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError):
            return C.SIZE
        s = min(1.0, (dw * 0.9) / C.W, (dh * 0.86) / C.H)
        if dw >= 2400 and dh >= 1400:
            s = 1.5
        return (int(C.W * s), int(C.H * s))

    def toggle_fullscreen(self, remember: bool = True) -> None:
        if self.headless:
            return
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            return
        try:
            self.fullscreen = bool(pygame.display.is_fullscreen())
        except (pygame.error, AttributeError):
            self.fullscreen = not self.fullscreen
        self._sync_size()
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
            for code in list(self.held_codes):
                self.held_codes.discard(code)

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
    def step(self, dt: float) -> None:
        """One frame: events, update, draw, present."""
        t0 = time.perf_counter()
        self.dt = dt
        events = pygame.event.get() if not self.headless else pygame.event.get()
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
        t1 = time.perf_counter()
        surf = self.canvas
        surf.fill((0, 0, 0, 0))
        if self.scene is not None:
            self.scene.draw(surf)
        for o in self.overlays:
            o.draw(surf)
        if self.transition is not None:
            self.transition.draw(surf)
        self._draw_toasts(surf)
        t2 = time.perf_counter()
        fr = self.frame
        fr.time = self.time
        fr.palette = self.palette.floats()
        fr.energy = self.fx.intensity
        fr.shake = self.fx.offset
        fr.flash = self.fx.flash_amt
        fr.flash_color = self.fx.flash_color
        fr.aberr = self.fx.aberr
        fr.aberr_dir = self.fx.aberr_dir
        fr.crt = bool(self.gui_pref("crt"))
        fr.quality = self.gui_pref("fx_quality")
        try:
            if self.renderer.kind == "soft":
                self.renderer.present(surf, fr, dt=dt)
            else:
                self.renderer.present(surf, fr)
        except Exception as e:                       # a driver hiccup mid-game: go software
            if self.renderer.kind == "soft":
                raise
            gfx._log(f"GL present failed, switching to software: {e}")
            self._fallback_soft()
        t3 = time.perf_counter()
        k = 0.05
        self.perf["update"] += ((t1 - t0) * 1000 - self.perf["update"]) * k
        self.perf["draw"] += ((t2 - t1) * 1000 - self.perf["draw"]) * k
        self.perf["present"] += ((t3 - t2) * 1000 - self.perf["present"]) * k

    def _fallback_soft(self) -> None:
        size = self.renderer.size
        try:
            self.renderer.close()
        except Exception:
            pass
        if self.headless:
            self.renderer = gfx.create(size, headless=True, prefer="soft")
        else:
            pygame.display.quit()
            pygame.display.init()
            self.renderer = gfx.create(size, headless=False, prefer="soft", title="Keycap Gambit")
            pygame.key.start_text_input()
        self.toast(tg("gui.soft"), "info", 3.0)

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

    def main_loop(self) -> int:
        """Run until quit. (Not called ``run``: ``app.run`` is the engine Run.)"""
        try:
            while self.running:
                dt = self.clock.tick(C.FPS) / 1000.0
                self.step(min(dt, 1 / 20))
        except KeyboardInterrupt:
            self._save_on_exit()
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
