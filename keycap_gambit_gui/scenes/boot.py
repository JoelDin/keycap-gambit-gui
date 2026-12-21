"""Boot splash (the logo keys drop in and get typed in a wave) and the first-launch language pick."""

from __future__ import annotations

import math
import random

import pygame

from .. import config as C
from ..i18n import NATIVE_NAMES, UI_LANGS, set_lang, t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.logo import Logo
from ..ui.particles import Particles
from ..ui.tween import Spring, ease
from .base import Scene

SWITCHES = ("blue", "brown", "red", "panda", "blue", "glass", "brown")


class BootScene(Scene):
    palette = "boot"
    music = "loading"

    def __init__(self, app):
        super().__init__(app)
        unit = 74
        self.logo = Logo((0, 0), unit=unit)
        w, h = self.logo.size
        self.logo.pos = (C.W // 2 - w // 2, 168)
        self.logo.drop_in(delay=0.1, step=0.05)
        self.logo.on_land = self._landed
        self.parts = Particles()
        self.waved = False
        self.done = False
        self.steps = [t("loading.tune"), t("loading.lube"), t("loading.shuffle"), t("loading.music")]
        self.tip = t(f"tip.{random.randint(1, 10)}")

    def _landed(self, i: int) -> None:
        self.app.audio.play_switch(SWITCHES[i % len(SWITCHES)], gain=0.9, pan=(i - 6) / 8)
        c = self.logo.caps[i]
        x0, y0 = self.logo.pos
        self.parts.burst((x0 + c.x + c.w / 2, y0 + c.y + c.w), 5, "scrap", colors=[C.BRASS, C.CREAM, C.PLUM],
                         speed=(80, 220), angle=(200, 340), gravity=900, life=(0.4, 0.8), size=(6, 10))

    @property
    def progress(self) -> float:
        return min(1.0, self.age / 1.5)

    def finish(self) -> None:
        if self.done:
            return
        self.done = True
        if self.app.save["ui_lang"] is None:
            self.app.goto(LangScene(self.app), "ink", (C.W // 2, C.H // 2))
        else:
            from . import go_menu
            go_menu(self.app)

    def on_key(self, key, mods):
        if self.age > 0.25:
            self.finish()

    def on_text(self, ch):
        if self.age > 0.25:
            self.finish()

    def on_mouse(self, kind, pos, button):
        if kind == "down" and self.age > 0.25:
            self.finish()

    def update(self, dt):
        self.logo.update(dt)
        self.parts.update(dt)
        if self.logo.landed and not self.waved:
            self.waved = True
            self.logo.wave(0.12, 0.045)
            self.app.fx.pulse(0.5)
            for i in range(len(self.logo.caps)):
                self.app.audio.after(0.12 + i * 0.045, lambda i=i: self.app.audio.play(f"tick{min(11, i)}", 0.5))
        music_ok = self.app.audio.ready_music.is_set() or self.age > 6.0
        if self.progress >= 1.0 and music_ok:
            self.finish()

    def draw(self, surf):
        self.logo.draw(surf)
        self.parts.draw(surf)
        lw = self.logo.size[0]
        k = ease("out_cubic", (self.age - 0.7) / 0.4)
        if k > 0:
            fonts.draw(surf, tg("gui.tagline"), (C.W // 2, 352 + int((1 - k) * 10)), 30, C.SMOKE, "ui", "midtop",
                       alpha=int(255 * k))
        # progress: a row of tiny keys being "typed"
        p = self.progress
        n = 24
        bw = min(lw, 620)
        x0 = C.W // 2 - bw // 2
        cw = bw / n
        for i in range(n):
            on = i < int(p * n + 0.001)
            face = C.BRASS if on else C.shade(C.PLUM, 0.9)
            r = pygame.Rect(int(x0 + i * cw) + 2, 430 + (2 if on else 0), int(cw) - 4, 18 - (2 if on else 0))
            D.rrect(surf, C.INK, r.move(0, 3), 3)
            D.rrect(surf, face, r, 3)
        step = self.steps[min(len(self.steps) - 1, int(p * len(self.steps)))]
        fonts.draw(surf, step, (C.W // 2, 464), 26, C.CREAM, "ui", "midtop")
        # the tip on a little card
        tw = 640
        lines = fonts.wrap(self.tip, 26, tw - 60)
        h = 56 + 28 * len(lines)
        r = pygame.Rect(C.W // 2 - tw // 2, 530, tw, h)
        D.panel(surf, r, fill=C.LACQUER, shadow=5)
        fonts.draw(surf, t("loading.tip"), (r.x + 20, r.y + 12), 18, C.BRASS, "title")
        for i, ln in enumerate(lines):
            fonts.draw(surf, ln, (r.x + 20, r.y + 42 + i * 28), 26, C.CREAM, "ui")
        if self.age > 0.25:
            a = int(140 + 100 * (0.5 + 0.5 * math.sin(self.age * 4)))
            fonts.draw(surf, tg("gui.press_any"), (C.W // 2, C.H - 26), 22, C.SMOKE, "ui", "midbottom", alpha=a)


class LangScene(Scene):
    """First launch: pick the interface language (five big keycaps)."""

    palette = "lang"
    music = "menu"
    TITLES = ("es", "en", "pt", "fr", "gl")

    def __init__(self, app):
        super().__init__(app)
        from ..app import system_lang
        cur = app.save["ui_lang"] or system_lang()
        self.i = UI_LANGS.index(cur) if cur in UI_LANGS else 1
        self.logo = Logo((0, 0), unit=46)
        w, _h = self.logo.size
        self.logo.pos = (C.W // 2 - w // 2, 56)
        self.lifts = [Spring(1.0 if n == self.i else 0.0, 420, 20) for n in range(len(UI_LANGS))]
        self.press = [Spring(0.0, 700, 24) for _ in UI_LANGS]
        self.chosen = False
        self.parts = Particles()

    def rect(self, n: int) -> pygame.Rect:
        w, gap = 188, 24
        total = len(UI_LANGS) * w + (len(UI_LANGS) - 1) * gap
        return pygame.Rect(C.W // 2 - total // 2 + n * (w + gap), 340, w, 150)

    def move(self, d: int) -> None:
        self.i = (self.i + d) % len(UI_LANGS)
        self.app.audio.play("select")
        set_lang(UI_LANGS[self.i])

    def choose(self) -> None:
        if self.chosen:
            return
        self.chosen = True
        lang = UI_LANGS[self.i]
        set_lang(lang)
        self.app.save["ui_lang"] = lang
        self.app.save.write()
        self.app.audio.play("confirm")
        self.press[self.i].value = 1.0
        r = self.rect(self.i)
        self.parts.burst(r.center, 22, "cap", letters=lang.upper(), colors=[C.BRASS, C.CREAM, C.PLUM])
        self.app.fx.impact(0.35)
        from . import go_menu
        go_menu(self.app, transition="keys")

    def on_key(self, key, mods):
        if key in ("LEFT", "UP"):
            self.move(-1)
        elif key in ("RIGHT", "DOWN", "TAB"):
            self.move(1)
        elif key == "ENTER":
            self.choose()

    def on_text(self, ch):
        if ch == " ":
            self.choose()

    def on_mouse(self, kind, pos, button):
        for n in range(len(UI_LANGS)):
            if self.rect(n).collidepoint(pos):
                if kind == "move" and n != self.i:
                    self.i = n
                    set_lang(UI_LANGS[n])
                    self.app.audio.play("select", 0.6)
                elif kind == "up" and button == 1:
                    self.i = n
                    self.choose()

    def update(self, dt):
        self.logo.update(dt)
        self.parts.update(dt)
        for n, s in enumerate(self.lifts):
            s.target = 1.0 if n == self.i else 0.0
            s.update(dt)
            self.press[n].update(dt)

    def draw(self, surf):
        self.logo.draw(surf)
        # the title in every language, the current one in brass
        y = 236
        fonts.draw(surf, tg("gui.lang.title"), (C.W // 2, y), 44, C.BRASS, "title", "midtop", shadow=C.INK)
        others = [tg_in(code) for code in UI_LANGS if code != UI_LANGS[self.i]]
        fonts.draw(surf, " · ".join(others), (C.W // 2, y + 56), 24, C.SMOKE, "ui", "midtop")
        for n, code in enumerate(UI_LANGS):
            r = self.rect(n)
            k = self.lifts[n].value
            rr = r.move(0, -int(10 * k))
            face = C.mix(C.CREAM, C.BRASS, k)
            D.keycap(surf, rr, face, code.upper(), C.INK, depth=12, press=self.press[n].value, shadow=6 + int(3 * k),
                     size=56, kind="title", sub=NATIVE_NAMES[code], sub_color=C.PLUM, radius=9)
        self.parts.draw(surf)
        hint = tg("gui.lang.hint")
        items = [(p.split(" ", 1)[0], p.split(" ", 1)[1] if " " in p else "") for p in hint.split(" · ")]
        D.hint_row(surf, (C.W // 2, C.H - 40), items, size=24)


def tg_in(lang: str) -> str:
    """The language-pick title in another language (without switching the UI language)."""
    from ..i18n import G
    i = UI_LANGS.index(lang)
    return G["gui.lang.title"][i]
