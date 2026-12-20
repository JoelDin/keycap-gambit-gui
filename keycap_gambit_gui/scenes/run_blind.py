"""Blind select (the terminal's BlindSelectScreen): the three blinds of the ante as cards, the
boss of this ante and what it does. Enter plays the current blind, Esc pauses."""

from __future__ import annotations

import math

import pygame

from keycap_gambit import content as KC

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.particles import Particles
from ..ui.tween import Spring, wobble
from . import run_common as R
from .base import Scene

CARD_W, CARD_H, CARD_GAP = 276, 396, 28
MAIN_X = R.SIDEBAR.right + 20
MAIN_W = C.W - MAIN_X - 14


class BlindSelectScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        run = app.run
        self.palette = "boss" if run.blind_idx == 2 else "blind"
        self.ledger = R.Ledger(app)
        x0 = MAIN_X + (MAIN_W - (3 * CARD_W + 2 * CARD_GAP)) // 2
        self.cards = [pygame.Rect(x0 + i * (CARD_W + CARD_GAP), 124, CARD_W, CARD_H) for i in range(3)]
        self.lifts = [Spring(0.0, 300, 16) for _ in range(3)]
        self.press = Spring(0.0, 700, 26)
        self.pause_press = Spring(0.0, 700, 26)
        self.pause_rect = pygame.Rect(C.W - 150, C.H - 66, 130, 50)
        self.hover = None
        self.fx = Particles(200)
        self._down = None
        self.boss = run.boss_for(run.ante)

    def enter(self):
        self.app.checkpoint("blind")
        if self.app.run.blind_idx == 2:
            self.app.fx.pulse(0.6)

    def save_point(self):
        self.app.checkpoint("blind")

    @property
    def play_rect(self) -> pygame.Rect:
        r = self.cards[self.app.run.blind_idx]
        return pygame.Rect(r.x + 26, r.bottom - 84, r.w - 52, 64)

    # ------------------------------------------------------------ input
    def play(self) -> None:
        from .run_play import PlayScene
        self.app.audio.play("confirm")
        self.press.value = 1.0
        r = self.cards[self.app.run.blind_idx]
        self.fx.burst(r.center, 16, "chip", colors=[R.BLIND_COLORS[self.app.run.blind_idx], C.CREAM])
        self.app.goto(PlayScene(self.app), "ink", r.center)

    def pause(self) -> None:
        from .run_pause import PauseOverlay
        self.app.audio.play("select")
        self.app.push(PauseOverlay(self.app))

    def on_key(self, key, mods):
        if key == "ENTER":
            self.play()
        elif key == "ESC":
            self.pause()

    def on_text(self, ch):
        if ch == " ":
            self.play()

    def on_mouse(self, kind, pos, button):
        cur = self.app.run.blind_idx
        if kind == "move":
            self.hover = next((i for i, r in enumerate(self.cards) if r.collidepoint(pos)), None)
        elif kind == "down" and button == 1:
            if self.cards[cur].collidepoint(pos):
                self._down = "play"
                self.press.target = 1.0
            elif self.pause_rect.collidepoint(pos):
                self._down = "pause"
                self.pause_press.target = 1.0
        elif kind == "up" and button == 1:
            was, self._down = self._down, None
            self.press.target = 0.0
            self.pause_press.target = 0.0
            if was == "play" and self.cards[cur].collidepoint(pos):
                self.play()
            elif was == "pause" and self.pause_rect.collidepoint(pos):
                self.pause()
        elif kind == "up" and button == 3:
            self.pause()

    # ------------------------------------------------------------ frame
    def update(self, dt):
        if self.app.run is None:
            return
        cur = self.app.run.blind_idx
        for i in range(3):
            self.lifts[i].target = 1.0 if i == cur else (0.35 if i == self.hover and i > cur else 0.0)
            self.lifts[i].update(dt)
        self.press.update(dt)
        self.pause_press.update(dt)
        self.ledger.update(dt)
        self.fx.update(dt)

    def draw(self, surf):
        if self.app.run is None:
            return
        run = self.app.run
        self.ledger.draw(surf)
        tr = R.title(surf, f"ANTE {R.ante_text(run)}", (MAIN_X + 10, 14), 40, C.BRASS)
        fonts.draw(surf, f"{t('play.round')} {run.round}", (tr.right + 16, tr.bottom - 6), 26, C.SMOKE, "ui",
                   "bottomleft")
        D.keycap(surf, self.pause_rect, C.shade(C.CREAM, 0.92), tg("run.pause"), C.INK, depth=7,
                 press=self.pause_press.value, shadow=4, size=22, sub="Esc")
        for i in range(3):
            self._draw_card(surf, i)
        self._draw_boss(surf)
        self.fx.draw(surf)
        R.hint(surf, t("blind.hint"), (MAIN_X + MAIN_W // 2, C.H - 8))

    def _draw_card(self, surf, i):
        run = self.app.run
        cur = run.blind_idx
        done = i < cur
        base = self.cards[i]
        col = R.BLIND_COLORS[i]
        lift = self.lifts[i].value
        w, h = base.size
        img = pygame.Surface((w + 14, h + 14), pygame.SRCALPHA)
        r = pygame.Rect(2, 2, w, h)
        D.panel(img, r, fill=C.CREAM if not done else C.shade(C.CREAM, 0.78), shadow=7, radius=8)
        band = pygame.Rect(r.x, r.y, r.w, 50)
        D.rrect(img, col, band, 8)
        pygame.draw.rect(img, col, (band.x, band.y + 20, band.w, band.h - 20))
        pygame.draw.line(img, C.INK, (band.x, band.bottom), (band.right - 1, band.bottom), 2)
        D.rrect(img, C.INK, r, 8, 2)
        ink = C.INK if C.luma(col) > 0.5 else C.CREAM
        fonts.draw(img, R.blind_label(i).upper(), (band.centerx, band.centery + 1), 22, ink, "title", "center")
        D.icon(img, R.BLIND_ICONS[i], (r.centerx, r.y + 100), 82, angle=wobble(self.age, i, 0.8) * 4)
        y = r.y + 148
        if i == 2:
            name = run.boss_name(self.boss)
            fs = fonts.fit_size(name, 24, r.w - 30, "title")
            fonts.draw(img, name, (r.centerx, y), fs, C.OXBLOOD, "title", "midtop")
            y += 34
        else:
            y += 14
        fonts.draw(img, t("blind.target").upper(), (r.centerx, y), 18, C.shade(C.PLUM, 1.3), "title", "midtop")
        fonts.draw(img, R.num(run.target(i)), (r.centerx, y + 22), 40, C.INK, "title", "midtop")
        y += 74
        rew = run.reward(i)
        fonts.draw(img, t("blind.reward"), (r.x + 26, y + 14), 24, C.shade(C.PLUM, 1.2), "ui", "midleft")
        for k in range(rew):
            D.icon(img, "coin", (r.right - 30 - k * 24, y + 14), 28)
        if done:
            pass
        elif i == cur:
            pr = pygame.Rect(26, r.bottom - 84, r.w - 52, 64)
            D.keycap(img, pr, C.BRASS, t("home.play").upper(), C.INK, depth=9, press=self.press.value, shadow=4,
                     size=28, kind="title", sub="Enter")
        else:
            fonts.draw(img, t("blind.next"), (r.centerx, r.bottom - 52), 24, C.SMOKE, "title", "center")
        ang = (wobble(self.age, i * 2.3, 0.6) * 1.3 * lift) if i == cur else (-2.5 if done else 0)
        if abs(ang) > 0.05:
            img = pygame.transform.rotozoom(img, ang, 1.0)
        if i > cur:
            img.set_alpha(225)
        pos = (base.centerx + 5, base.centery + 5 - int(18 * lift) + (10 if done else 0))
        surf.blit(img, img.get_rect(center=pos))
        if done:
            R.stamp(surf, t("blind.done"), (base.centerx, base.centery + 20), 30, C.MINT, angle=12)
        elif i == cur:
            # a brass tab clipped to the top of the card
            lab = t("blind.current").upper()
            tw = fonts.measure(lab, 20, "title")[0] + 28
            tab = pygame.Rect(0, 0, tw, 32)
            tab.midbottom = (base.centerx + 5, base.y + 12 - int(18 * lift))
            D.sticker(surf, tab, fill=C.BRASS, angle=-3, text=lab, size=20, color=C.INK)

    def _draw_boss(self, surf):
        run = self.app.run
        lines = run.boss_desc_lines(self.boss)
        r = pygame.Rect(MAIN_X + 30, 542, MAIN_W - 60, 54 + 30 * len(lines))
        if r.bottom > self.pause_rect.y - 8:   # long boss text: keep clear of the pause key
            r.w = self.pause_rect.x - 16 - r.x
        D.panel(surf, r, fill=C.OXBLOOD if run.blind_idx == 2 else C.LACQUER, shadow=6, radius=6)
        D.icon(surf, "skull", (r.x + 44, r.y + 44), 58, angle=math.sin(self.age * 2) * 5)
        fonts.draw(surf, run.boss_name(self.boss).upper(), (r.x + 88, r.y + 14), 26, C.BRASS, "title",
                   shadow=C.INK, shadow_offset=(0, 2))
        for j, ln in enumerate(lines):
            fonts.draw(surf, fonts.clip(ln, 26, r.w - 110), (r.x + 88, r.y + 50 + j * 30), 26, C.CREAM, "ui")


def _debug(app, **kw):
    from .run_select import _debug_run
    _debug_run(app, **kw)
    return BlindSelectScene(app)


DEBUG_SCENES = {
    "run_blind": lambda app: _debug(app, gadgets=("coffee", "duck"), money=12),
    "run_blind_boss": lambda app: _debug(app, gadgets=("coffee", "rgb", "plant"), blind=2, ante=3, money=21),
}

__all__ = ["BlindSelectScene", "DEBUG_SCENES", "KC"]
