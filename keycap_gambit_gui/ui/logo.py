"""The KEYCAP GAMBIT logo: two staggered rows of keycaps, like the rows of a keyboard, with a
brass knight artisan key. Every cap can be pressed (springs), dropped in, or rippled.

    logo = Logo((64, 40), unit=58)
    logo.drop_in(delay=0.1)      # caps fall into place one by one (boot)
    logo.wave()                  # a press ripples across the letters
    logo.tap(3)                  # press one cap
    logo.update(dt); logo.draw(surf)
    logo.on_land = lambda i: audio.play_switch("blue")   # called when a dropped cap lands
"""

from __future__ import annotations

import random

import pygame

from .. import config as C
from . import draw as D
from .tween import Spring, ease

ROWS = ("KEYCAP♞", "GAMBIT")


class _Cap:
    __slots__ = ("ch", "x", "y", "face", "legend", "angle", "press", "drop", "drop_delay", "wave_at", "landed",
                 "w")


class Logo:
    def __init__(self, pos, unit: int = 58, rows=ROWS, seed: int = 4):
        rng = random.Random(seed)
        self.pos = pos
        self.unit = unit
        self.caps: list = []
        self.t = 0.0
        self.on_land = None
        gap = max(4, unit // 10)
        for r, word in enumerate(rows):
            x = r * (unit + gap) * 0.5 + (unit * 0.15 if r else 0)
            for ch in word:
                c = _Cap()
                c.ch = ch
                c.w = unit
                c.x = x
                c.y = r * (unit + gap + 4)
                if ch == "♞":
                    c.face, c.legend = C.BRASS, C.INK
                elif r == 1:
                    c.face, c.legend = C.PLUM, C.CREAM
                else:
                    c.face, c.legend = C.CREAM, C.INK
                c.angle = rng.uniform(-3.5, 3.5)
                c.press = Spring(0.0, 700, 22)
                c.drop = 1.0
                c.drop_delay = -1.0
                c.wave_at = -1.0
                c.landed = True
                self.caps.append(c)
                x += unit + gap
        # one plum cap in the first row becomes signal red: the "accent key" every board has
        self.caps[3].face, self.caps[3].legend = C.SIGNAL, C.CREAM
        self._cache: dict = {}

    @property
    def size(self) -> tuple:
        w = max(c.x + c.w for c in self.caps)
        h = max(c.y + c.w for c in self.caps)
        return int(w) + 8, int(h) + 8

    def rect(self) -> pygame.Rect:
        return pygame.Rect(self.pos, self.size)

    def drop_in(self, delay: float = 0.0, step: float = 0.075) -> None:
        for i, c in enumerate(self.caps):
            c.drop = 0.0
            c.drop_delay = delay + i * step
            c.landed = False

    def wave(self, delay: float = 0.0, step: float = 0.05) -> None:
        for i, c in enumerate(self.caps):
            c.wave_at = self.t + delay + i * step

    def tap(self, i: int, amount: float = 1.0) -> None:
        if 0 <= i < len(self.caps):
            self.caps[i].press.value = amount
            self.caps[i].press.target = 0.0

    def index_at(self, pos) -> int | None:
        x0, y0 = self.pos
        for i, c in enumerate(self.caps):
            if pygame.Rect(x0 + c.x, y0 + c.y, c.w, c.w).collidepoint(pos):
                return i
        return None

    @property
    def landed(self) -> bool:
        return all(c.landed for c in self.caps)

    def update(self, dt: float) -> None:
        self.t += dt
        for i, c in enumerate(self.caps):
            if not c.landed:
                c.drop_delay -= dt
                if c.drop_delay <= 0:
                    c.drop = min(1.0, c.drop + dt / 0.32)
                    if c.drop >= 1.0:
                        c.landed = True
                        c.press.value = 0.8
                        c.press.target = 0.0
                        if self.on_land:
                            self.on_land(i)
            if c.wave_at >= 0 and self.t >= c.wave_at:
                c.wave_at = -1.0
                c.press.value = 1.0
                c.press.target = 0.0
            c.press.update(dt)

    def _sprite(self, c, press: float) -> pygame.Surface:
        pq = round(max(0.0, min(1.0, press)) * 6) / 6
        key = (c.ch, c.face, c.angle, pq, c.w)
        s = self._cache.get(key)
        if s is None:
            knight = c.ch == "♞"
            base = D.keycap_surface(c.w, c.w, c.face, None if knight else c.ch, c.legend, depth=max(6, c.w // 7),
                                    press=pq, size=int(c.w * 0.56), kind="title", radius=max(6, c.w // 8),
                                    border=3, shadow=max(4, c.w // 11))
            if knight:
                base = base.copy()
                travel = int(round(max(6, c.w // 7) * 0.72 * pq))
                ic = D.icons.icon_surface("knight", int(c.w * 0.62), C.INK, outline=False, shadow=False)
                base.blit(ic, ic.get_rect(center=(c.w // 2, int(c.w * 0.44) + travel)))
            s = pygame.transform.rotozoom(base, c.angle, 1.0)
            self._cache[key] = s
        return s

    def draw(self, surf: pygame.Surface, offset=(0, 0)) -> None:
        x0, y0 = self.pos[0] + offset[0], self.pos[1] + offset[1]
        for c in self.caps:
            if c.drop <= 0:
                continue
            fall = (1 - ease("out_back", c.drop)) * -(220 + c.y)
            img = self._sprite(c, c.press.value)
            cx = x0 + c.x + c.w / 2
            cy = y0 + c.y + c.w / 2 + fall
            surf.blit(img, img.get_rect(center=(int(cx), int(cy))))
