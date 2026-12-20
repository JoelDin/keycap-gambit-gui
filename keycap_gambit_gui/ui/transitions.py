"""Scene transitions: never a hard cut.

* ``"keys"``: a wall of keycaps rains down column by column, lands with a bounce, and once the
  screen is covered the scene swaps under it and the caps fall away.
* ``"ink"``: an ink blot with a wobbly edge and a halftone rim spreads from ``origin``, then
  pulls back to reveal the new scene.
* ``"cut"``: immediate (used for the very first scene and debug jumps).

The App drives them: ``phase`` goes "cover" -> (swap) -> "reveal" -> "done".
"""

from __future__ import annotations

import math
import random

import pygame

from .. import config as C
from . import draw as D
from .tween import ease

CAP = 80
LEGENDS = "KEYCAPGAMBIT$♠♥♦♣QWERTYASDF"


class Transition:
    kind = "cut"
    cover_time = 0.0
    reveal_time = 0.0

    def __init__(self, origin=None):
        self.origin = origin or (C.W // 2, C.H // 2)
        self.t = 0.0
        self.phase = "cover"
        self.swapped = False

    @property
    def covering(self) -> bool:
        return self.phase == "cover"

    def update(self, dt: float) -> bool:
        """Advance. Returns True on the frame the screen is fully covered (swap now)."""
        self.t += dt
        if self.phase == "cover" and self.t >= self.cover_time:
            self.phase = "reveal"
            self.t = 0.0
            return True
        if self.phase == "reveal" and self.t >= self.reveal_time:
            self.phase = "done"
        return False

    def draw(self, surf: pygame.Surface) -> None:
        pass


GRAVITY = 3000.0        # px/s² of the falling caps (times each cap's own factor)
LIFT = 160.0            # small hop before the fall
REVEAL_STAGGER = 0.6


class KeyWipe(Transition):
    kind = "keys"
    cover_time = 0.50
    reveal_time = 0.62

    def __init__(self, origin=None, seed=None):
        super().__init__(origin)
        rng = random.Random(seed)
        self.cols = C.W // CAP
        self.rows = C.H // CAP + 1
        ox = origin[0] if origin else rng.choice((0, C.W))
        faces = [C.PLUM, C.PLUM, C.LACQUER, C.PLUM, C.LACQUER, C.SMOKE]
        self.caps = []
        for r in range(self.rows):
            for c in range(self.cols):
                x = c * CAP
                y = r * CAP - (CAP * self.rows - C.H) // 2
                dist = abs((x + CAP / 2) - ox) / C.W
                delay = dist * 0.24 + (self.rows - 1 - r) * 0.012 + rng.uniform(0, 0.04)
                face = C.BRASS if rng.random() < 0.06 else rng.choice(faces)
                legend = rng.choice(LEGENDS)
                spin = rng.uniform(-40, 40)
                self.caps.append([x, y, delay, face, legend, spin, rng.uniform(0.8, 1.25)])
        self.sprites = {}
        # the reveal lasts until the last cap has fallen off screen (no hard pop at the end)
        exits = []
        for _x, y, delay, _f, _l, _s, g in self.caps:
            a, b, c = GRAVITY * g, -LIFT, -(C.H + 10 - y)
            p_exit = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
            exits.append(delay * REVEAL_STAGGER + p_exit)
        self.reveal_time = max(exits) + 0.02

    def _sprite(self, face, legend):
        key = (face, legend)
        s = self.sprites.get(key)
        if s is None:
            lc = C.INK if C.luma(face) > 0.5 else C.CREAM
            s = D.keycap_surface(CAP, CAP, face, legend, lc, depth=10, size=34, kind="title", radius=8, border=3)
            self.sprites[key] = s
        return s

    def draw(self, surf):
        land = 0.26
        # ink under every cap that sits in its slot, so no light leaks between the caps
        for x, y, delay, *_ in self.caps:
            if self.phase == "cover":
                seated = (self.t - delay * (self.cover_time - land) / 0.3) / land >= 1.0
            else:
                seated = self.t - delay * REVEAL_STAGGER <= 0
            if seated:
                surf.fill(C.INK, (x, y, CAP, CAP))
        for x, y, delay, face, legend, spin, g in self.caps:
            img = self._sprite(face, legend)
            if self.phase == "cover":
                p = (self.t - delay * (self.cover_time - land) / 0.3) / land
                if p <= 0:
                    continue
                yy = y - (1 - ease("out_back", min(1.0, p))) * (C.H * 0.6 + y * 0.2)
                surf.blit(img, (x, int(yy)))
            elif self.phase == "reveal":
                p = self.t - delay * REVEAL_STAGGER
                if p <= 0:
                    surf.blit(img, (x, y))
                    continue
                yy = y + GRAVITY * g * p * p - LIFT * p
                if yy > C.H + 10:
                    continue
                ang = spin * p * 3
                rot = pygame.transform.rotate(img, ang)
                surf.blit(rot, rot.get_rect(center=(x + CAP // 2, int(yy) + CAP // 2)))


class InkIris(Transition):
    kind = "ink"
    cover_time = 0.42
    reveal_time = 0.5

    def __init__(self, origin=None, seed=None):
        super().__init__(origin)
        rng = random.Random(seed)
        self.h = [(rng.uniform(0.04, 0.09), rng.randint(3, 7), rng.uniform(0, 6.28)) for _ in range(4)]
        self.max_r = math.hypot(C.W, C.H) * 1.05

    def _radius(self) -> float:
        if self.phase == "cover":
            return ease("in_cubic", self.t / self.cover_time) * self.max_r
        if self.phase == "reveal":
            return (1 - ease("out_cubic", self.t / self.reveal_time)) * self.max_r
        return 0.0

    def draw(self, surf):
        r = self._radius()
        if r <= 1:
            return
        cx, cy = self.origin if self.phase == "cover" else (C.W // 2, C.H // 2)
        tt = self.t * 3
        pts = []
        n = 72
        for i in range(n):
            a = i * 2 * math.pi / n
            k = 1.0
            for amp, freq, ph in self.h:
                k += amp * math.sin(a * freq + ph + tt)
            pts.append((cx + math.cos(a) * r * k, cy + math.sin(a) * r * k))
        if r >= self.max_r * 0.98:
            surf.fill(C.INK)
        else:
            # two misregistered rims (brass, plum) under the ink, like a sloppy second print pass
            pygame.draw.polygon(surf, C.BRASS, [(cx + (x - cx) * 1.075, cy + (y - cy) * 1.075) for x, y in pts])
            pygame.draw.polygon(surf, C.PLUM, [(cx + (x - cx) * 1.04, cy + (y - cy) * 1.04) for x, y in pts])
            pygame.draw.polygon(surf, C.INK, pts)
        # the knight seal, stamped in the middle of the ink (only where the ink surely covers)
        dist = math.hypot(cx - C.W / 2, cy - C.H / 2)
        a = max(0.0, min(1.0, (r * 0.62 - dist - 60) / 160))
        size = int(ease("out_back", a) * 84) // 6 * 6
        if size >= 12:
            img = D.icons.icon_surface("knight", size, C.BRASS, outline=False, shadow=False)
            surf.blit(img, img.get_rect(center=(C.W // 2, C.H // 2)))


def make(kind: str | None, origin=None):
    if kind == "ink":
        return InkIris(origin)
    if kind in (None, "keys"):
        return KeyWipe(origin)
    return None
