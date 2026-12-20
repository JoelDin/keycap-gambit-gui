"""Overlays of a run (the terminal's PauseOverlay, HandsOverlay and KeyboardOverlay)."""

from __future__ import annotations

import pygame

from keycap_gambit import content as KC
from keycap_gambit import words as W

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save, layout_of
from ..ui.tween import Spring
from ..ui.widgets import Menu
from . import run_common as R
from .base import Overlay

ITEMS = ("resume", "hands", "keyboard", "options", "menu", "abandon")


class PauseOverlay(Overlay):
    """Resume · Hand types · View keyboard · Options · Save & go to menu · Abandon (asks first)."""

    def __init__(self, app):
        super().__init__(app)
        self.k = Spring(0.0, 420, 22)
        self.k.target = 1.0
        self.confirm = False
        self.box = pygame.Rect(0, 0, 520, 540)
        self.box.center = (C.W // 2, C.H // 2)
        self.menu = Menu(self._items(), (self.box.x + 60, self.box.y + 64), width=400, item_h=56, gap=12, audio=app.audio,
                         align="left", size=28, nudge=10, wrap=True)

    def _items(self):
        icons = {"resume": "play", "hands": "manual", "keyboard": "kb", "options": "options", "menu": "continue",
                 "abandon": "skull"}
        out = []
        for i in ITEMS:
            label = t("pause." + i)
            opts = {"icon": icons[i]}
            if i == "abandon":
                opts["hot_face"] = C.SIGNAL
                if self.confirm:
                    label = tg("run.sure")
                    opts["face"] = C.SIGNAL
            out.append((i, label, opts))
        return out

    def _refresh(self):
        idx = self.menu.index
        self.menu.set_items(self._items())
        self.menu.index = idx

    def act(self, choice):
        app = self.app
        if choice != "abandon" and self.confirm:
            self.confirm = False
            self._refresh()
        if choice == "resume":
            app.pop()
        elif choice == "hands":
            app.push(HandsOverlay(app))
        elif choice == "keyboard":
            app.push(KeyboardOverlay(app))
        elif choice == "options":
            from . import open_options
            open_options(app)
        elif choice == "menu":
            app.audio.play("back")
            app.save_and_leave()
            app.toast(tg("gui.saved"), "good")
        elif choice == "abandon":
            if not self.confirm:
                self.confirm = True
                app.audio.play("error", 0.6)
                self._refresh()
                return
            from . import go_menu
            app.end_run()
            app.run = None
            app.audio.play("back")
            go_menu(app, "play", "ink")

    def on_key(self, key, mods):
        if key == "ESC":
            self.app.audio.play("back")
            self.app.pop()
            return
        prev = self.menu.index
        act = self.menu.handle_key(key)
        if self.menu.index != prev and self.confirm:
            self.confirm = False
            self._refresh()
        if act:
            self.act(act)

    def on_text(self, ch):
        act = self.menu.handle_text(ch)
        if act:
            self.act(act)

    def on_mouse(self, kind, pos, button):
        prev = self.menu.index
        act = self.menu.handle_mouse(kind, pos, button)
        if self.menu.index != prev and self.confirm:
            self.confirm = False
            self._refresh()
        if act:
            self.act(act)
        elif kind == "up" and button == 3:
            self.app.pop()

    def update(self, dt):
        self.k.update(dt)
        self.menu.update(dt)

    def draw(self, surf):
        self.draw_backdrop(surf)
        ovs = getattr(self.app, "overlays", [])
        if getattr(self, "covered", bool(ovs) and ovs[-1] is not self):
            return   # Hands / Keyboard / Options is open on top: only the veil stays
        k = self.k.value
        r = self.box.move(0, int((1 - k) * 80))
        D.panel(surf, r, fill=C.LACQUER, shadow=8, radius=8, header=t("pause.title"))
        run = self.app.run
        if run:
            fonts.draw(surf, f"Ante {R.ante_text(run)} · {t('play.round')} {run.round} · ${run.money}",
                       (r.right - 16, r.y + 20), 22, C.SMOKE, "ui", "midright")
        if k > 0.97:
            self.menu.draw(surf)
        items = [(key, lab) for key, lab in R.split_hint(t("menu.hint")) if key and lab]
        R.hint(surf, items + [("Esc", t("pause.resume"))], (C.W // 2, r.bottom - 14))


class HandsOverlay(Overlay):
    """The six hand types with their level, chips × mult and what each needs."""

    def __init__(self, app):
        super().__init__(app)
        self.k = Spring(0.0, 420, 22)
        self.k.target = 1.0

    def on_key(self, key, mods):
        if key in ("ESC", "ENTER"):
            self.app.audio.play("back")
            self.app.pop()

    def on_mouse(self, kind, pos, button):
        if kind == "up":
            self.app.audio.play("back")
            self.app.pop()

    def update(self, dt):
        self.k.update(dt)

    def draw(self, surf):
        self.draw_backdrop(surf, 238)
        run = self.app.run
        r = pygame.Rect(0, 0, 680, 540)
        r.center = (C.W // 2, C.H // 2 + int((1 - self.k.value) * 80))
        D.panel(surf, r, fill=C.LACQUER, shadow=8, radius=8, header=t("hands.title"))
        for n, hid in enumerate(KC.HAND_ORDER):
            R.draw_hand_row(surf, run, hid, (r.x + 30, r.y + 64 + n * 74, r.w - 60, 60))
        R.hint(surf, t("back"), (C.W // 2, r.bottom + 34))


class KeyboardOverlay(Overlay):
    """Your keyboard with the run's switches; type to hear them."""

    def __init__(self, app):
        super().__init__(app)
        self.k = Spring(0.0, 420, 22)
        self.k.target = 1.0
        self.layout = layout_of(app.save)
        run = app.run
        if R.design_in_game(app):
            self.board = KeyboardView(design_from_save(app.save, self.layout), pygame.Rect(170, 130, 940, 380))
        else:
            self.board = R.ClassicBoard(pygame.Rect(240, 150, 800, 330), self.layout)
        self.board.set_colors(R.board_colors(app, run.switches, dim=False))

    def on_key(self, key, mods):
        if key in ("ESC", "ENTER"):
            self.app.audio.play("back")
            self.app.pop()

    def on_text(self, ch):
        run = self.app.run
        R.click(self.app, run.sound_for(ch), space=ch == " ")
        code = "Space" if ch == " " else code_for(W.strip_accents(ch), self.layout)
        if code and code not in self.app.held_codes:
            self.board.tap(code)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.board.press(code)
            if R.real_sound_in_game(self.app):
                self.app.audio.keys.down(code)
        else:
            self.board.release(code)

    def on_mouse(self, kind, pos, button):
        if kind == "up" and button == 3:
            self.app.pop()
        elif kind == "down" and button == 1:
            code = self.board.code_at(pos)
            if code:
                self.board.tap(code)
                self.app.audio.play_switch(self.app.run.kb.sound)
            else:
                self.app.audio.play("back")
                self.app.pop()

    def update(self, dt):
        self.k.update(dt)
        self.board.update(dt)

    def draw(self, surf):
        self.draw_backdrop(surf, 238)
        run = self.app.run
        oy = int((1 - self.k.value) * 60)
        R.title(surf, t("kb." + run.kb.id).upper(), (C.W // 2, 40 + oy), 40, R.deck_color(run.kb.id), "midtop")
        self.board.draw(surf)
        used = sorted(set(run.switches.values()))
        y = 540
        x = 180
        for sid in used:
            keys = " ".join(k.upper() for k, s in sorted(run.switches.items()) if s == sid)
            D.keycap(surf, pygame.Rect(x, y, 34, 34), R.switch_rgb(sid), None, depth=6, radius=4)
            fonts.draw(surf, f"{t('sw.' + sid)}: {keys}", (x + 46, y + 4), 24, C.CREAM, "ui")
            x += 310
            if x > 1000:
                x, y = 180, y + 44
        R.hint(surf, t("back"), (C.W // 2, C.H - 10))


def _debug(app, which):
    from .run_play import _debug as play
    scene = play(app, gadgets=("coffee",), switches={"s": "blue", "o": "panda", "e": "red"})
    cls = {"pause": PauseOverlay, "hands": HandsOverlay, "kb": KeyboardOverlay}[which]
    orig = scene.enter

    def enter():
        orig()
        scene.paused_at = app.time
        app.push(PauseOverlay(app))
        if which != "pause":
            app.push(cls(app))
    scene.enter = enter
    return scene


DEBUG_SCENES = {
    "run_pause": lambda app: _debug(app, "pause"),
    "run_hands": lambda app: _debug(app, "hands"),
    "run_kbview": lambda app: _debug(app, "kb"),
}

__all__ = ["PauseOverlay", "HandsOverlay", "KeyboardOverlay", "DEBUG_SCENES"]
