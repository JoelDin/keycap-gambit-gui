"""End of a run: game over and victory (the terminal's GameOverScreen / VictoryScreen)."""

from __future__ import annotations

import math

import pygame

from .. import config as C
from ..i18n import t
from ..ui import draw as D
from ..ui import fonts
from ..ui.particles import Particles
from ..ui.tween import Spring, ease
from . import run_common as R
from .base import Scene


def stats_rows(run) -> list:
    st = run.stats
    acc = st["acc_sum"] / st["hands"] * 100 if st["hands"] else 0
    return [(t("over.best_hand"), R.num(st["best_hand"])),
            (t("over.best_wpm"), f"{st['best_wpm']:.0f} {t('play.wpm')}"),
            (t("over.hands"), str(st["hands"])),
            (t("over.acc"), f"{acc:.1f}%"),
            (t("over.words"), str(st["words"]))]


def draw_stats(surf, run, rect, age, fill=C.CREAM, ink=C.INK) -> None:
    r = pygame.Rect(rect)
    r.h = max(r.h, 22 + 5 * 42 + 16)
    D.panel(surf, r, fill=fill, shadow=7, radius=5, ticket=True)
    for i, (label, val) in enumerate(stats_rows(run)):
        k = ease("out_back", (age - 0.4 - i * 0.12) / 0.3)
        if k <= 0:
            continue
        y = r.y + 22 + i * 42
        fonts.draw(surf, label, (r.x + 30, y), 28, C.shade(C.PLUM, 1.3) if fill == C.CREAM else C.SMOKE, "ui")
        img = fonts.text(val, 28, ink, "title")
        if k < 1:
            img = pygame.transform.rotozoom(img, 0, max(0.2, k))
        surf.blit(img, img.get_rect(topright=(r.right - 30, y)))
        if i < 4:
            D.dashed_line(surf, C.shade(fill, 0.8), (r.x + 24, y + 36), (r.right - 24, y + 36), 4, 4, 1)


def draw_unlocks(surf, new, y, age) -> None:
    """Unlocked keyboards as brass stickers in a row (at most four)."""
    new = list(new)[:4]
    if not new:
        return
    w = min(300, (C.W - 80) // len(new) - 16)
    x0 = C.W // 2 - (len(new) * (w + 16) - 16) // 2
    for i, kb_id in enumerate(new):
        k = ease("out_back", (age - 1.0 - i * 0.2) / 0.4)
        if k > 0:
            r = pygame.Rect(x0 + i * (w + 16), y - 26, w, 52)
            D.sticker(surf, r, fill=C.BRASS, angle=(-3 + (i % 2) * 6) * k, text=t("over.unlocked", name=t("kb." + kb_id)),
                      size=20, color=C.INK)


class GameOverScene(Scene):
    palette = "gameover"
    music = ""

    def __init__(self, app):
        super().__init__(app)
        run = app.run
        self.run = run
        self.killer = run.boss_name(run.boss_for(run.ante)) if run.blind_kind == "boss" else \
            R.blind_label(run.blind_idx)
        self.new = app.end_run()
        self.press = Spring(0.0, 700, 26)
        self.btn = pygame.Rect(0, 0, 380, 66)
        self.btn.midbottom = (C.W // 2, C.H - 40)
        self.fx = Particles(300)
        self.fx.burst((C.W // 2, 150), 40, "cap", letters="KEYCAPGAMBIT", colors=[C.CREAM, C.PLUM, C.SIGNAL],
                      speed=(200, 600), angle=(-170, -10), gravity=900, life=(1.5, 2.5), size=(18, 30))
        self._down = False

    def leave_to_menu(self):
        if self.age <= 0.6:
            return
        from . import go_menu
        self.app.audio.play("confirm")
        self.app.run = None
        go_menu(self.app, "play", "ink")

    def on_key(self, key, mods):
        if self.age < 0.6:
            return
        if key in ("ENTER", "ESC"):
            self.leave_to_menu()

    def on_mouse(self, kind, pos, button):
        if self.age < 0.6:
            return
        if kind == "down" and button == 1 and self.btn.collidepoint(pos):
            self._down = True
            self.press.target = 1.0
        elif kind == "up" and button == 1:
            self.press.target = 0.0
            if self._down and self.btn.collidepoint(pos):
                self.leave_to_menu()
            self._down = False

    def update(self, dt):
        self.press.update(dt)
        self.fx.update(dt)

    def draw(self, surf):
        run = self.run
        k = min(1.0, self.age / 0.35)
        R.stamp(surf, t("over.title"), (C.W // 2, 92), 54, C.SIGNAL, angle=-4, k=k)
        fonts.draw(surf, t("over.reached", a=run.ante, r=run.round), (C.W // 2, 168), 30, C.CREAM, "ui", "midtop")
        D.icon(surf, "skull", (C.W // 2 - 200, 222), 40, angle=math.sin(self.age * 2) * 8)
        fonts.draw(surf, t("over.killer", name=self.killer), (C.W // 2, 208), 28, C.BRASS, "ui", "midtop")
        draw_stats(surf, run, pygame.Rect(C.W // 2 - 260, 258, 520, 248), self.age)
        draw_unlocks(surf, self.new, 548, self.age)
        if self.age > 0.6:
            key, text = (R.split_hint(t("over.continue")) or [("Enter", "")])[0]
            D.keycap(surf, self.btn, C.CREAM, text, C.INK, depth=9, press=self.press.value, shadow=6, size=26,
                     sub=key)
        self.fx.draw(surf)


class VictoryScene(Scene):
    palette = "victory"
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        app.audio.play("fanfare")
        self.new = app.record_win()
        self.fx = Particles(900)
        self.press = {"endless": Spring(0.0, 700, 26), "menu": Spring(0.0, 700, 26)}
        self.btns = {"endless": pygame.Rect(C.W // 2 - 390, C.H - 110, 380, 70),
                     "menu": pygame.Rect(C.W // 2 + 10, C.H - 110, 380, 70)}
        self._down = None
        self._confetti = 0.0

    def save_point(self):
        self.app.checkpoint("victory")

    def endless(self):
        from .run_shop import ShopScene
        self.app.run.endless = True
        self.app.audio.play("confirm")
        self.app.goto(ShopScene(self.app), "keys")

    def to_menu(self):
        from . import go_menu
        self.app.end_run()
        self.app.run = None
        self.app.audio.play("back")
        go_menu(self.app, "play", "ink")

    def on_key(self, key, mods):
        if self.age < 0.8:
            return
        if key == "ENTER":
            self.endless()
        elif key == "ESC":
            self.to_menu()

    def on_mouse(self, kind, pos, button):
        if kind == "down" and button == 1:
            for k, r in self.btns.items():
                if r.collidepoint(pos):
                    self._down = k
                    self.press[k].target = 1.0
        elif kind == "up" and button == 1:
            was, self._down = self._down, None
            for s in self.press.values():
                s.target = 0.0
            if was and self.btns[was].collidepoint(pos) and self.age >= 0.8:
                self.endless() if was == "endless" else self.to_menu()

    def update(self, dt):
        for s in self.press.values():
            s.update(dt)
        self._confetti -= dt
        if self._confetti <= 0:
            self._confetti = 0.12
            import random
            x = random.uniform(0, C.W)
            self.fx.burst((x, -10), 4, "scrap", colors=[C.BRASS, C.CREAM, C.SIGNAL, C.TEAL, C.MINT],
                          speed=(40, 140), angle=(60, 120), gravity=160, life=(3.0, 4.5), drag=0.3)
            if random.random() < 0.3:
                self.fx.burst((x, -10), 1, "chip", speed=(40, 120), angle=(70, 110), gravity=300, life=(2.5, 3.5))
        self.fx.update(dt)

    def draw(self, surf):
        run = self.app.run
        self.fx.draw(surf)
        D.icon(surf, "trophy", (C.W // 2, 90), 100, angle=math.sin(self.age * 1.5) * 6)
        k = min(1.0, max(0.0, (self.age - 0.2) / 0.35))
        R.stamp(surf, t("win.title"), (C.W // 2, 196), 54, C.BRASS, angle=-3, k=k)
        fonts.draw(surf, t("win.sub"), (C.W // 2, 254), 28, C.CREAM, "ui", "midtop")
        if run:
            draw_stats(surf, run, pygame.Rect(C.W // 2 - 260, 290, 520, 248), self.age)
        draw_unlocks(surf, self.new, 572, self.age)
        parts = R.split_hint(t("win.endless"))
        labels = {"endless": parts[0] if parts else ("Enter", ""), "menu": parts[1] if len(parts) > 1 else ("Esc", "")}
        for k2, r in self.btns.items():
            key, text = labels[k2]
            D.keycap(surf, r, C.BRASS if k2 == "endless" else C.CREAM, text, C.INK, depth=9,
                     press=self.press[k2].value, shadow=6, size=26, sub=key)


def _debug(app, which):
    from .run_select import _debug_run
    run = _debug_run(app, gadgets=("coffee",), ante=4 if which == "over" else 9)
    run.stats.update({"hands": 14, "words": 190, "best_hand": 4120, "best_wpm": 81.4, "acc_sum": 13.2,
                      "max_ante": run.ante})
    if which == "over":
        run.blind_idx = 2
        run.start_blind()
        return GameOverScene(app)
    run.won = True
    return VictoryScene(app)


DEBUG_SCENES = {"run_gameover": lambda app: _debug(app, "over"), "run_victory": lambda app: _debug(app, "win")}

__all__ = ["GameOverScene", "VictoryScene", "DEBUG_SCENES"]
