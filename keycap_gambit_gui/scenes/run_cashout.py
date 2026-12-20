"""Cash out (the terminal's CashOutScreen): a receipt prints line by line, coins clink, and the
total stamps in. Enter skips the printing, then goes to the shop (or to the victory)."""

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


class CashOutScene(Scene):
    palette = "cashout"
    music = "shop"

    def __init__(self, app):
        super().__init__(app)
        self.lines = app.run.cash_out()
        self.shown = 0
        self.next_t = 0.55
        self.line_t: list = []
        for kb_id in app.save.record_progress(app.run):
            app.toast(t("over.unlocked", name=t("kb." + kb_id)), "money", 4)
        app.checkpoint("shop")
        self.ledger = R.Ledger(app)
        self.ledger.money_shown = float(app.run.money - sum(v for _, v in self.lines))
        self.ledger.money_last = app.run.money
        self.ledger.money_target = self.ledger.money_shown
        self.fx = Particles(300)
        self.press = Spring(0.0, 700, 26)
        self.btn = pygame.Rect(0, 0, 360, 68)
        self.total_t = None
        self._down = False

    @property
    def done(self) -> bool:
        return self.shown > len(self.lines)

    def paper(self) -> pygame.Rect:
        h = 150 + 46 * len(self.lines) + 90
        r = pygame.Rect(0, 0, 520, h)
        r.midtop = (R.SIDEBAR.right + (C.W - R.SIDEBAR.right) // 2, 70)
        return r

    def _line_y(self, i) -> int:
        return self.paper().y + 120 + i * 46

    def _show_next(self):
        self.shown += 1
        self.line_t.append(self.age)
        p = self.paper()
        if self.shown <= len(self.lines):
            label, amount = self.lines[self.shown - 1]
            self.app.audio.play("coin")
            # coins spit out of the printer slot, above the paper (never over the figures)
            self.fx.burst((p.right - 40, p.y - 14), 4 + min(8, amount), "coin", speed=(140, 320),
                          angle=(-150, -30), size=(14, 20), gravity=900)
            self.ledger.money_target += amount
        else:
            self.total_t = self.age
            self.app.audio.play("money")
            self.app.fx.impact(0.35)
            self.ledger.money_target = None
            for x in (p.x + 40, p.right - 40):
                self.fx.burst((x, p.y - 14), 11, "coin", speed=(180, 420), angle=(-160, -20), size=(14, 22),
                              gravity=900)

    def update(self, dt):
        if self.app.run is None:
            return
        if not self.done and self.age >= self.next_t:
            self._show_next()
            self.next_t = self.age + 0.38
        self.press.update(dt)
        self.fx.update(dt)
        self.ledger.update(dt)

    def go(self):
        if not self.done:
            while not self.done:
                self._show_next()
            return
        self.app.audio.play("confirm")
        run = self.app.run
        if run.won and not run.endless:
            from .run_end import VictoryScene
            self.app.goto(VictoryScene(self.app), "ink")
        else:
            from .run_shop import ShopScene
            self.app.goto(ShopScene(self.app), "keys")

    def on_key(self, key, mods):
        if key == "ENTER":
            self.go()
        elif key == "ESC":
            from .run_pause import PauseOverlay
            self.app.push(PauseOverlay(self.app))

    def on_text(self, ch):
        if ch == " ":
            self.go()

    def on_mouse(self, kind, pos, button):
        if kind == "down" and button == 1:
            self._down = True
            if self.btn.collidepoint(pos):
                self.press.target = 1.0
        elif kind == "up" and button == 1 and self._down:
            self._down = False
            self.press.target = 0.0
            if not self.done or self.btn.collidepoint(pos):
                self.go()

    def save_point(self):
        self.app.checkpoint("shop")

    def draw(self, surf):
        if self.app.run is None:
            return
        self.ledger.draw(surf)
        p = self.paper()
        # the slot the receipt comes out of
        slot = pygame.Rect(p.x - 30, p.y - 26, p.w + 60, 30)
        D.panel(surf, slot, fill=C.PLUM, shadow=5, radius=6)
        pygame.draw.rect(surf, C.INK, (slot.x + 20, slot.bottom - 10, slot.w - 40, 6), 0, 3)
        visible = p.h if self.done else 120 + 46 * min(self.shown, len(self.lines))
        k = ease("out_cubic", min(1.0, (self.age - (self.line_t[-1] if self.line_t else 0)) / 0.25))
        prev = 120 + 46 * max(0, min(self.shown, len(self.lines)) - 1) if self.shown else 112
        head = 112   # title + rule: out of the slot before the first line prints
        vis_h = int(prev + (visible - prev) * k) if self.shown else int(head * ease("out_cubic", min(1, self.age / 0.4)))
        vis_h = min(p.h, max(24, vis_h))
        img = pygame.Surface((p.w + 12, vis_h + 12), pygame.SRCALPHA)
        r = pygame.Rect(2, 0, p.w, vis_h)
        D.panel(img, r, fill=C.CREAM, shadow=6, radius=3, ticket=False)
        # torn bottom edge
        teeth = [(r.x + i * 16, r.bottom - (8 if i % 2 else 0)) for i in range(p.w // 16 + 2)]
        pygame.draw.polygon(img, (0, 0, 0, 0), [(r.x - 2, r.bottom + 12)] + teeth + [(r.right + 12, r.bottom + 12)])
        fonts.draw(img, t("cash.title"), (r.centerx, r.y + 30 - (head - min(head, vis_h))), 34, C.INK, "title",
                   "midtop")
        D.dashed_line(img, C.shade(C.CREAM, 0.6), (r.x + 24, r.y + 92), (r.right - 24, r.y + 92), 6, 5, 2)
        for i, (label, amount) in enumerate(self.lines[:self.shown]):
            y = 120 + i * 46
            fonts.draw(img, label, (r.x + 30, y), 28, C.INK, "ui")
            if amount <= 8:
                for c in range(amount):
                    D.icon(img, "coin", (r.right - 34 - c * 22, y + 14), 26)
            else:
                fonts.draw(img, f"${amount}", (r.right - 30, y), 30, C.shade(C.BRASS, 0.7), "title", "topright")
        if self.done:
            y = 120 + 46 * len(self.lines) + 6
            D.dashed_line(img, C.INK, (r.x + 24, y), (r.right - 24, y), 10, 4, 2)
            total = sum(a for _, a in self.lines)
            fonts.draw(img, t("cash.total"), (r.x + 30, y + 20), 32, C.INK, "title")
            fonts.draw(img, f"+${total}", (r.right - 30, y + 16), 40, C.shade(C.BRASS, 0.62), "title", "topright")
        surf.blit(img, (p.x - 2, p.y))
        if self.done:
            kk = min(1.0, (self.age - (self.total_t or self.age)) / 0.3)
            R.stamp(surf, "$" + str(self.app.run.money), (p.right - 20, p.bottom - 6), 30, C.BRASS, angle=-12, k=kk)
            self.btn.midtop = (p.centerx, p.y + vis_h + 34)
            key, text = (R.split_hint(t("cash.continue")) or [("Enter", "")])[0]
            pulse = 1 + 0.025 * math.sin(self.age * 5)
            rr = self.btn.inflate(int(self.btn.w * (pulse - 1)), int(self.btn.h * (pulse - 1)))
            D.keycap(surf, rr, C.BRASS, text.upper(), C.INK, depth=9, press=self.press.value, shadow=6, size=26,
                     kind="title", sub=key)
        self.fx.draw(surf)


def _debug(app):
    from .run_select import _debug_run
    run = _debug_run(app, gadgets=("piggy", "plant"), money=17)
    run.start_blind()
    run.hands_left = 2
    return CashOutScene(app)


DEBUG_SCENES = {"run_cashout": _debug}

__all__ = ["CashOutScene", "DEBUG_SCENES"]
