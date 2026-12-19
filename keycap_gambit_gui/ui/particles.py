"""Particles that belong to this game: tiny keycaps, stamped letters, casino chips, paper scraps.

    self.fx = Particles()
    self.fx.burst((x, y), 14, "cap", letters="ASDF")             # keycaps fly off
    self.fx.burst((x, y), 20, "chip", colors=[C.COBALT, C.SIGNAL])
    self.fx.burst((x, y), 8, "letter", letters="+5", colors=[C.MINT], gravity=-200, speed=(40, 90))
    self.fx.burst((x, y), 30, "scrap", colors=[C.BRASS, C.CREAM])  # confetti of cut paper
    self.fx.update(dt); self.fx.draw(surf)

Sprites are cached and rotated in 15° steps, so hundreds of particles stay cheap.
"""

from __future__ import annotations

import math
import random

import pygame

from .. import config as C
from . import draw as D
from . import fonts

_sprites: dict = {}
_rot: dict = {}
ANGLE_STEP = 15


def _sprite(kind: str, size: int, color: tuple, letter: str) -> pygame.Surface:
    key = (kind, size, color, letter)
    s = _sprites.get(key)
    if s is not None:
        return s
    if kind == "cap":
        lc = C.INK if C.luma(color) > 0.55 else C.CREAM
        s = D.keycap_surface(size, size, color, letter or None, lc, depth=max(3, size // 5),
                             size=int(size * 0.55), radius=max(2, size // 6), border=2 if size > 14 else 1)
    elif kind == "chip":
        s = pygame.Surface((size + 2, size + 2), pygame.SRCALPHA)
        c = (size // 2 + 1, size // 2 + 1)
        r = size // 2
        pygame.draw.circle(s, C.INK, c, r + 1)
        pygame.draw.circle(s, color, c, r - 1)
        for i in range(6):                               # the edge spots of a casino chip
            a = i * math.pi / 3
            p = (c[0] + math.cos(a) * (r - 3), c[1] + math.sin(a) * (r - 3))
            pygame.draw.circle(s, C.CREAM, p, max(1, r // 5))
        pygame.draw.circle(s, C.shade(color, 0.75), c, max(2, r // 2))
        pygame.draw.circle(s, C.CREAM, c, max(2, r // 2), 1)
    elif kind == "letter":
        s = fonts.text_outline(letter or "A", size, color, C.INK, 2, "title")
    elif kind == "coin":
        s = pygame.Surface((size + 2, size + 2), pygame.SRCALPHA)
        c = (size // 2 + 1, size // 2 + 1)
        pygame.draw.circle(s, C.INK, c, size // 2 + 1)
        pygame.draw.circle(s, color, c, size // 2 - 1)
        fonts.draw(s, "$", c, int(size * 0.8), C.shade(color, 0.5), "title", "center")
    else:  # scrap of cut paper
        w, h = size, max(3, int(size * 0.45))
        s = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
        pygame.draw.rect(s, C.INK, (0, 0, w + 2, h + 2))
        pygame.draw.rect(s, color, (1, 1, w, h))
    if pygame.display.get_surface() is not None:
        s = s.convert_alpha()
    _sprites[key] = s
    if len(_sprites) > 600:
        _sprites.clear()
        _rot.clear()
    return s


def _rotated(base: pygame.Surface, key, angle: float) -> pygame.Surface:
    step = int(round(angle / ANGLE_STEP)) % (360 // ANGLE_STEP)
    k = (key, step)
    s = _rot.get(k)
    if s is None:
        s = pygame.transform.rotate(base, step * ANGLE_STEP) if step else base
        _rot[k] = s
        if len(_rot) > 4000:
            _rot.clear()
    return s


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "ang", "spin", "life", "age", "g", "drag", "key", "base", "shrink")


class Particles:
    def __init__(self, limit: int = 700):
        self.items: list = []
        self.limit = limit
        self.rng = random.Random()

    def __len__(self) -> int:
        return len(self.items)

    def clear(self) -> None:
        self.items.clear()

    def burst(self, pos, n: int = 12, kind: str = "cap", *, colors=None, letters: str = "",
              speed=(140, 420), angle=(0, 360), gravity: float = 1100.0, life=(0.6, 1.2), size=(14, 22),
              spin=(-540, 540), drag: float = 0.6, shrink: bool = True) -> None:
        """Spawn ``n`` particles at ``pos``. ``angle`` in degrees (0 = right, -90 = up)."""
        rng = self.rng
        colors = colors or {"cap": [C.CREAM, C.BRASS, C.PLUM], "chip": [C.COBALT, C.SIGNAL, C.BRASS],
                            "letter": [C.CREAM], "coin": [C.BRASS], "scrap": [C.BRASS, C.CREAM, C.SIGNAL,
                                                                            C.TEAL]}.get(kind, [C.CREAM])
        for _ in range(n):
            if len(self.items) >= self.limit:
                self.items.pop(0)
            p = Particle()
            a = math.radians(rng.uniform(*angle))
            v = rng.uniform(*speed)
            p.x, p.y = float(pos[0]), float(pos[1])
            p.vx, p.vy = math.cos(a) * v, math.sin(a) * v
            p.ang = rng.uniform(0, 360) if kind in ("scrap", "chip") else rng.uniform(-20, 20)
            p.spin = rng.uniform(*spin)
            p.life = rng.uniform(*life)
            p.age = 0.0
            p.g = gravity
            p.drag = drag
            p.shrink = shrink
            sz = int(rng.uniform(*size))
            col = tuple(rng.choice(colors))
            letter = rng.choice(letters) if letters else ""
            p.key = (kind, sz, col, letter)
            p.base = _sprite(kind, sz, col, letter)
            self.items.append(p)

    def update(self, dt: float) -> None:
        if not self.items:
            return
        keep = []
        for p in self.items:
            p.age += dt
            if p.age >= p.life:
                continue
            k = math.exp(-p.drag * dt)
            p.vx *= k
            p.vy = p.vy * k + p.g * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.ang += p.spin * dt
            if -80 < p.x < C.W + 80 and p.y < C.H + 80:
                keep.append(p)
        self.items = keep

    def draw(self, surf: pygame.Surface) -> None:
        for p in self.items:
            img = _rotated(p.base, p.key, p.ang)
            left = 1.0 - p.age / p.life
            if p.shrink and left < 0.3:
                sc = max(0.15, left / 0.3)
                w, h = img.get_size()
                img = pygame.transform.scale(img, (max(1, int(w * sc)), max(1, int(h * sc))))
            surf.blit(img, (int(p.x - img.get_width() / 2), int(p.y - img.get_height() / 2)))
