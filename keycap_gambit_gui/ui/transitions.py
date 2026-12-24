"""Scene transitions: never a hard cut.

* ``"keys"``: a wall of keycaps rains down column by column, lands with a bounce, and once the
  screen is covered the scene swaps under it and the caps fall away.
* ``"ink"``: an ink blot with a wobbly edge and a halftone rim spreads from ``origin``, then
  pulls back to reveal the new scene.
* ``"cut"``: immediate (used for the very first scene and debug jumps).

The App drives them: ``phase`` goes "cover" -> (swap) -> "reveal" -> "done".

``bounds`` is the whole window in canvas coordinates: when the window is not 16:9 (a 16:10 Mac
screen, a maximised window) it reaches past the 1280x720 canvas, and the transition covers the
margins too. ``draw(surf, off)`` draws with canvas point (x, y) at (x + off[0], y + off[1]).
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

    def __init__(self, origin=None, bounds=None):
        self.origin = origin or (C.W // 2, C.H // 2)
        self.bounds = pygame.Rect(bounds) if bounds is not None else pygame.Rect(0, 0, C.W, C.H)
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

    def draw(self, surf: pygame.Surface, off=(0, 0)) -> None:
        pass


GRAVITY = 3000.0        # px/s² of the falling caps (times each cap's own factor)
LIFT = 160.0            # small hop before the fall
REVEAL_STAGGER = 0.6


class KeyWipe(Transition):
    kind = "keys"
    cover_time = 0.50
    reveal_time = 0.62

    def __init__(self, origin=None, seed=None, bounds=None):
        super().__init__(origin, bounds)
        rng = random.Random(seed)
        b = self.bounds
        # the canvas grid (16 x 10 caps, the rows centred on 720) extended over the window margins
        gy = -(CAP * (C.H // CAP + 1) - C.H) // 2
        c0, c1 = math.floor(b.left / CAP), math.ceil(b.right / CAP)
        r0, r1 = math.floor((b.top - gy) / CAP), math.ceil((b.bottom - gy) / CAP)
        self.cols, self.rows = c1 - c0, r1 - r0
        self.floor = b.bottom
        ox = origin[0] if origin else rng.choice((b.left, b.right))
        faces = [C.PLUM, C.PLUM, C.LACQUER, C.PLUM, C.LACQUER, C.SMOKE]
        self.caps = []
        row_step = 0.108 / max(9, self.rows - 1)      # extra rows (a tall window) keep the same timing
        for r in range(r0, r1):
            for c in range(c0, c1):
                x = c * CAP
                y = gy + r * CAP
                dist = abs((x + CAP / 2) - ox) / b.width
                delay = dist * 0.24 + (r1 - 1 - r) * row_step + rng.uniform(0, 0.04)
                face = C.BRASS if rng.random() < 0.06 else rng.choice(faces)
                legend = rng.choice(LEGENDS)
                spin = rng.uniform(-40, 40)
                self.caps.append([x, y, delay, face, legend, spin, rng.uniform(0.8, 1.25)])
        self.sprites = {}
        # the reveal lasts until the last cap has fallen off screen (no hard pop at the end)
        exits = []
        for _x, y, delay, _f, _l, _s, g in self.caps:
            qa, qb, qc = GRAVITY * g, -LIFT, -(self.floor + 10 - y)
            p_exit = (-qb + math.sqrt(qb * qb - 4 * qa * qc)) / (2 * qa)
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

    def draw(self, surf, off=(0, 0)):
        land = 0.26
        dx, dy = off
        # ink under every cap that sits in its slot, so no light leaks between the caps
        for x, y, delay, *_ in self.caps:
            if self.phase == "cover":
                seated = (self.t - delay * (self.cover_time - land) / 0.3) / land >= 1.0
            else:
                seated = self.t - delay * REVEAL_STAGGER <= 0
            if seated:
                surf.fill(C.INK, (x + dx, y + dy, CAP, CAP))
        for x, y, delay, face, legend, spin, g in self.caps:
            img = self._sprite(face, legend)
            if self.phase == "cover":
                p = (self.t - delay * (self.cover_time - land) / 0.3) / land
                if p <= 0:
                    continue
                yy = y - (1 - ease("out_back", min(1.0, p))) * (C.H * 0.6 + (y - self.bounds.top) * 0.2)
                surf.blit(img, (x + dx, int(yy) + dy))
            elif self.phase == "reveal":
                p = self.t - delay * REVEAL_STAGGER
                if p <= 0:
                    surf.blit(img, (x + dx, y + dy))
                    continue
                yy = y + GRAVITY * g * p * p - LIFT * p
                if yy > self.floor + 10:
                    continue
                ang = spin * p * 3
                rot = pygame.transform.rotate(img, ang)
                surf.blit(rot, rot.get_rect(center=(x + CAP // 2 + dx, int(yy) + CAP // 2 + dy)))


class InkIris(Transition):
    kind = "ink"
    cover_time = 0.42
    reveal_time = 0.5

    def __init__(self, origin=None, seed=None, bounds=None):
        super().__init__(origin, bounds)
        rng = random.Random(seed)
        self.h = [(rng.uniform(0.04, 0.09), rng.randint(3, 7), rng.uniform(0, 6.28)) for _ in range(4)]
        self.max_r = math.hypot(self.bounds.width, self.bounds.height) * 1.05

    def _radius(self) -> float:
        if self.phase == "cover":
            return ease("in_cubic", self.t / self.cover_time) * self.max_r
        if self.phase == "reveal":
            return (1 - ease("out_cubic", self.t / self.reveal_time)) * self.max_r
        return 0.0

    def draw(self, surf, off=(0, 0)):
        r = self._radius()
        if r <= 1:
            return
        dx, dy = off
        cx, cy = self.origin if self.phase == "cover" else (C.W // 2, C.H // 2)
        cx, cy = cx + dx, cy + dy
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
        mx, my = C.W / 2 + dx, C.H / 2 + dy
        dist = math.hypot(cx - mx, cy - my)
        a = max(0.0, min(1.0, (r * 0.62 - dist - 60) / 160))
        size = int(ease("out_back", a) * 84) // 6 * 6
        if size >= 12:
            img = D.icons.icon_surface("knight", size, C.BRASS, outline=False, shadow=False)
            surf.blit(img, img.get_rect(center=(int(mx), int(my))))


def make(kind: str | None, origin=None, bounds=None):
    if kind == "ink":
        return InkIris(origin, bounds=bounds)
    if kind in (None, "keys"):
        return KeyWipe(origin, bounds=bounds)
    return None
