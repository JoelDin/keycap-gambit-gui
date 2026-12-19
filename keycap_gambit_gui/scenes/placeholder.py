"""'Coming soon': what a menu item opens until its team plugs the real screen in."""

from __future__ import annotations

import math

import pygame

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.tween import Spring
from .base import Overlay, Scene


class SoonScene(Scene):
    palette = "options"
    music = "menu"

    def __init__(self, app, title_key: str, menu_item: str | None = None):
        super().__init__(app)
        self.title_key = title_key
        self.menu_item = menu_item
        self.swing = Spring(0.0, 60, 3.5)
        self.swing.push(160)

    def back(self) -> None:
        from . import go_menu
        self.app.audio.play("back")
        go_menu(self.app, self.menu_item, "ink")

    def on_key(self, key, mods):
        if key in ("ESC", "ENTER", "BACKSPACE"):
            self.back()

    def on_text(self, ch):
        if ch == " ":
            self.back()

    def on_mouse(self, kind, pos, button):
        if kind == "down":
            self.swing.push(120 if pos[0] < C.W / 2 else -120)
        if kind == "up" and button == 3:
            self.back()

    def update(self, dt):
        self.swing.update(dt)

    def draw(self, surf):
        cx = C.W // 2
        title = t(self.title_key).upper()
        fonts.draw(surf, title, (cx, 92), 52, C.BRASS, "title", "midtop", shadow=C.INK, shadow_offset=(0, 4))
        # a hanging "closed" sign that swings on its nail
        ang = self.swing.value * 0.18 + math.sin(self.age * 1.3) * 1.2
        sign = pygame.Surface((560, 300), pygame.SRCALPHA)
        r = pygame.Rect(20, 50, 520, 230)
        D.panel(sign, r, fill=C.CREAM, shadow=7, radius=6)
        D.hatch(sign, pygame.Rect(r.x + 10, r.y + 10, r.w - 20, 14), C.shade(C.CREAM, 0.8), 6, 2)
        fonts.draw(sign, tg("gui.soon"), (r.centerx, r.y + 52), 30, C.OXBLOOD, "title", "midtop")
        lines = fonts.wrap(tg("gui.soon.d"), 28, r.w - 70)
        for n, ln in enumerate(lines):
            fonts.draw(sign, ln, (r.centerx, r.y + 112 + n * 30), 28, C.INK, "ui", "midtop")
        D.icon(sign, "lock", (r.right - 46, r.bottom - 42), 44)
        pygame.draw.line(sign, C.INK, (r.x + 120, r.y + 2), (280, 8), 3)
        pygame.draw.line(sign, C.INK, (r.right - 120, r.y + 2), (280, 8), 3)
        rot = pygame.transform.rotozoom(sign, ang, 1.0)
        nail = (cx, 214)
        surf.blit(rot, rot.get_rect(center=(nail[0], nail[1] + 140)))
        pygame.draw.circle(surf, C.INK, (nail[0], nail[1] - 4), 9)
        pygame.draw.circle(surf, C.BRASS, (nail[0], nail[1] - 4), 6)
        D.hint_row(surf, (cx, C.H - 34), [("Esc", t("back").split(" ", 1)[-1])], size=24)


class SoonOverlay(Overlay):
    """The same note as an overlay (for items that push, like Options)."""

    def __init__(self, app, title_key: str):
        super().__init__(app)
        self.title_key = title_key
        self.k = Spring(0.0, 380, 20)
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
        self.draw_backdrop(surf)
        w, h = 560, 250
        y = int(C.H / 2 - h / 2 + (1 - self.k.value) * 60)
        r = pygame.Rect(C.W // 2 - w // 2, y, w, h)
        D.panel(surf, r, fill=C.CREAM, shadow=7, header=t(self.title_key).upper(), header_fill=C.PLUM)
        fonts.draw(surf, tg("gui.soon"), (r.centerx, r.y + 70), 26, C.OXBLOOD, "title", "midtop")
        for n, ln in enumerate(fonts.wrap(tg("gui.soon.d"), 26, w - 60)):
            fonts.draw(surf, ln, (r.centerx, r.y + 120 + n * 28), 26, C.INK, "ui", "midtop")
