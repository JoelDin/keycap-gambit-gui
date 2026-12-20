"""Procedural pictograms: little riso-printed stickers drawn with pygame.draw (no emoji, no clip-art).

    icon(surf, "coffee", center, 48)                 # default colours
    icon(surf, "switch", center, 40, color=C.SIGNAL)  # recolour the main ink
    icon_surface("piggy", 64)                         # cached Surface

Every icon is drawn in a unit square (x, y in 0..1, y down), 3x supersampled, then gets a
uniform ink outline and a small hard shadow, so the whole set looks printed by the same hand.

Add your own without touching this file::

    from keycap_gambit_gui.ui.icons import register_icon
    @register_icon("tourist")
    def _tourist(d, col):          # d: Pen, col: main colour (or the caller's override)
        d.circle(0.5, 0.5, 0.3, col)
"""

from __future__ import annotations

import math

import pygame

from .. import config as C

SS = 3
ICONS: dict = {}
_cache: dict = {}


class Pen:
    """Unit-square drawing on a supersampled surface. Fill colours, optional ink outline width."""

    def __init__(self, surf: pygame.Surface):
        self.s = surf
        self.W = surf.get_width()

    def P(self, x, y):
        return (x * self.W, y * self.W)

    def poly(self, pts, color, width=0.0):
        pygame.draw.polygon(self.s, color, [self.P(x, y) for x, y in pts], int(width * self.W))

    def circle(self, x, y, r, color, width=0.0):
        pygame.draw.circle(self.s, color, self.P(x, y), r * self.W, int(width * self.W))

    def ellipse(self, x, y, w, h, color, width=0.0):
        pygame.draw.ellipse(self.s, color, pygame.Rect(int(x * self.W), int(y * self.W), int(w * self.W),
                                                       int(h * self.W)), int(width * self.W))

    def rect(self, x, y, w, h, color, radius=0.0, width=0.0):
        pygame.draw.rect(self.s, color, pygame.Rect(int(x * self.W), int(y * self.W), int(w * self.W),
                                                    int(h * self.W)), int(width * self.W), int(radius * self.W))

    def line(self, pts, color, width=0.06, caps=True):
        w = max(1, int(width * self.W))
        pp = [self.P(x, y) for x, y in pts]
        pygame.draw.lines(self.s, color, False, pp, w)
        if caps:
            for p in pp:
                pygame.draw.circle(self.s, color, p, w / 2)

    def arc(self, x, y, r, a0, a1, color, width=0.06):
        """Arc around (x, y) from angle a0 to a1 (radians, y up like pygame.draw.arc)."""
        rr = pygame.Rect(int((x - r) * self.W), int((y - r) * self.W), int(2 * r * self.W), int(2 * r * self.W))
        pygame.draw.arc(self.s, color, rr, a0, a1, max(1, int(width * self.W)))

    def clear(self, x, y, r):
        pygame.draw.circle(self.s, (0, 0, 0, 0), self.P(x, y), r * self.W)


def register_icon(name: str):
    """Decorator: ``@register_icon("name") def f(pen, col): ...``"""
    def deco(fn):
        ICONS[name] = fn
        _cache.clear()
        return fn
    return deco


K = C.INK


def _star_pts(cx, cy, ro, ri, n=5, rot=-math.pi / 2):
    return [(cx + math.cos(rot + i * math.pi / n) * (ro if i % 2 == 0 else ri),
             cy + math.sin(rot + i * math.pi / n) * (ro if i % 2 == 0 else ri)) for i in range(2 * n)]


# ================================================================== menu
@register_icon("continue")
def _continue(d, col):
    col = col or C.BRASS
    d.arc(0.5, 0.52, 0.32, -0.6, 4.2, col, 0.16)
    d.poly([(0.66, 0.06), (0.92, 0.36), (0.56, 0.4)], col)
    d.poly([(0.42, 0.38), (0.66, 0.52), (0.42, 0.66)], C.CREAM)


@register_icon("play")
def _play(d, col):
    col = col or C.CREAM
    d.rect(0.12, 0.2, 0.5, 0.7, C.shade(C.CREAM, 0.8), 0.06)
    d.rect(0.12, 0.2, 0.5, 0.7, K, 0.06, 0.035)
    # front card
    d.rect(0.34, 0.08, 0.52, 0.74, col, 0.06)
    d.rect(0.34, 0.08, 0.52, 0.74, K, 0.06, 0.035)
    pts = []
    for i in range(30):
        t = 2 * math.pi * i / 30
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((0.6 + x * 0.0085, 0.4 + y * 0.0085))
    d.poly(pts, K)
    d.poly([(0.6, 0.42), (0.68, 0.6), (0.52, 0.6)], K)


@register_icon("learn")
def _learn(d, col):
    col = col or C.BRASS
    # a pencil, diagonal
    body = [(0.18, 0.7), (0.66, 0.22), (0.8, 0.36), (0.32, 0.84)]
    d.poly(body, col)
    d.poly([(0.66, 0.22), (0.74, 0.14), (0.88, 0.28), (0.8, 0.36)], C.mix(C.SIGNAL, C.CREAM, 0.35))
    d.poly([(0.18, 0.7), (0.32, 0.84), (0.1, 0.92)], C.CREAM)
    d.poly([(0.13, 0.86), (0.16, 0.89), (0.1, 0.92)], K)
    d.line([(0.25, 0.77), (0.73, 0.29)], C.shade(col, 0.7), 0.03)
    d.poly(body, K, 0.03)


@register_icon("free")
def _free(d, col):
    col = col or C.TEAL
    for i, y in enumerate((0.3, 0.5, 0.7)):
        pts = [(0.08 + 0.84 * k / 20, y + 0.07 * math.sin(k / 20 * 2 * math.pi * 1.5 + i)) for k in range(21)]
        d.line(pts, col if i != 1 else C.MINT, 0.1)


@register_icon("kb")
def _kb(d, col):
    col = col or C.CREAM
    d.rect(0.04, 0.28, 0.92, 0.5, C.PLUM, 0.08)
    for r in range(2):
        for k in range(6):
            d.rect(0.11 + k * 0.135, 0.34 + r * 0.14, 0.11, 0.11, col, 0.025)
    d.rect(0.27, 0.62, 0.46, 0.1, col, 0.025)
    d.rect(0.78, 0.62, 0.11, 0.1, C.BRASS, 0.025)


@register_icon("howto")
def _howto(d, col):
    col = col or C.CREAM
    d.poly([(0.06, 0.2), (0.5, 0.28), (0.5, 0.9), (0.06, 0.82)], col)
    d.poly([(0.94, 0.2), (0.5, 0.28), (0.5, 0.9), (0.94, 0.82)], C.shade(col, 0.85))
    d.line([(0.5, 0.28), (0.5, 0.9)], K, 0.04)
    for y in (0.42, 0.54, 0.66):
        d.line([(0.14, y), (0.42, y + 0.03)], C.SMOKE, 0.03)
    d.arc(0.72, 0.44, 0.1, -1.0, 3.3, C.SIGNAL, 0.06)
    d.line([(0.72, 0.56), (0.72, 0.62)], C.SIGNAL, 0.06)
    d.circle(0.72, 0.74, 0.04, C.SIGNAL)


@register_icon("stats")
def _stats(d, col):
    col = col or C.TEAL
    d.line([(0.08, 0.1), (0.08, 0.9), (0.94, 0.9)], K, 0.05)
    for i, (h, c) in enumerate(((0.3, C.SMOKE), (0.5, col), (0.72, C.BRASS))):
        d.rect(0.18 + i * 0.25, 0.86 - h, 0.18, h, c, 0.02)
    d.line([(0.2, 0.5), (0.45, 0.38), (0.7, 0.2), (0.9, 0.1)], C.SIGNAL, 0.05)


@register_icon("options")
def _options(d, col):
    col = col or C.SMOKE
    # a rotary knob, like the one on a 75 % board
    for i in range(16):
        a = i * math.pi / 8
        d.line([(0.5 + math.cos(a) * 0.4, 0.5 + math.sin(a) * 0.4), (0.5 + math.cos(a) * 0.46,
                                                                        0.5 + math.sin(a) * 0.46)], C.CREAM, 0.05)
    d.circle(0.5, 0.5, 0.34, col)
    d.circle(0.5, 0.5, 0.24, C.shade(col, 1.25))
    d.line([(0.5, 0.5), (0.66, 0.3)], K, 0.07)


@register_icon("quit")
def _quit(d, col):
    col = col or C.OXBLOOD
    d.rect(0.12, 0.08, 0.46, 0.84, col, 0.03)
    d.poly([(0.58, 0.08), (0.36, 0.16), (0.36, 0.98), (0.58, 0.92)], C.shade(col, 0.7))
    d.circle(0.43, 0.55, 0.035, C.BRASS)
    d.line([(0.62, 0.5), (0.92, 0.5)], C.CREAM, 0.08)
    d.poly([(0.98, 0.5), (0.8, 0.34), (0.8, 0.66)], C.CREAM)


@register_icon("back")
def _back(d, col):
    col = col or C.CREAM
    d.line([(0.86, 0.5), (0.28, 0.5)], col, 0.14)
    d.poly([(0.06, 0.5), (0.4, 0.2), (0.4, 0.8)], col)


# ================================================================== gadgets
@register_icon("coffee")
def _coffee(d, col):
    col = col or C.CREAM
    for x in (0.34, 0.5, 0.66):
        d.line([(x, 0.3), (x - 0.04, 0.2), (x + 0.03, 0.1)], C.SMOKE, 0.04)
    d.arc(0.78, 0.58, 0.14, -1.6, 1.6, col, 0.07)
    d.rect(0.18, 0.36, 0.6, 0.52, col, 0.08)
    d.rect(0.18, 0.44, 0.6, 0.1, C.SIGNAL)
    d.ellipse(0.22, 0.36, 0.52, 0.08, C.shade(C.OXBLOOD, 0.8))


@register_icon("wristrest")
def _wristrest(d, col):
    col = col or C.PLUM
    d.rect(0.04, 0.38, 0.92, 0.34, col, 0.17)
    d.rect(0.1, 0.42, 0.8, 0.1, C.shade(col, 1.3), 0.05)
    for x in (0.22, 0.36, 0.5, 0.64, 0.78):
        d.circle(x, 0.62, 0.02, C.shade(col, 0.7))


@register_icon("rgb")
def _rgb(d, col):
    d.circle(0.5, 0.36, 0.26, (255, 77, 61))
    d.circle(0.34, 0.62, 0.26, (124, 242, 176))
    d.circle(0.66, 0.62, 0.26, (61, 123, 255))
    d.circle(0.5, 0.54, 0.1, C.CREAM)


@register_icon("duck")
def _duck(d, col):
    col = col or (255, 211, 77)
    d.ellipse(0.12, 0.44, 0.78, 0.44, col)
    d.circle(0.38, 0.34, 0.2, col)
    d.poly([(0.16, 0.34), (0.02, 0.4), (0.16, 0.44)], C.TANGERINE)
    d.circle(0.34, 0.3, 0.035, K)
    d.poly([(0.52, 0.56), (0.8, 0.5), (0.66, 0.7)], C.shade(col, 0.85))


@register_icon("metronome")
def _metronome(d, col):
    col = col or C.OXBLOOD
    d.poly([(0.36, 0.06), (0.64, 0.06), (0.86, 0.92), (0.14, 0.92)], col)
    d.poly([(0.42, 0.18), (0.58, 0.18), (0.68, 0.7), (0.32, 0.7)], C.CREAM)
    d.line([(0.5, 0.74), (0.66, 0.2)], K, 0.05)
    d.rect(0.58, 0.32, 0.1, 0.07, C.BRASS)
    d.rect(0.14, 0.78, 0.72, 0.14, C.shade(col, 0.7))


@register_icon("coil")
def _coil(d, col):
    col = col or C.TANGERINE
    pts = [(0.12 + 0.76 * i / 80 + 0.1 * math.cos(i / 80 * 6 * 2 * math.pi), 0.5 + 0.22 * math.sin(i / 80 * 6 * 2 *
                                                                                                    math.pi))
           for i in range(81)]
    d.line(pts, col, 0.07)
    d.rect(0.02, 0.44, 0.12, 0.12, C.SMOKE, 0.02)
    d.rect(0.86, 0.42, 0.12, 0.16, C.SMOKE, 0.02)


@register_icon("plant")
def _plant(d, col):
    col = col or C.TEAL
    for a, l in ((-0.5, 0.42), (0.0, 0.5), (0.5, 0.42), (-0.9, 0.3), (0.9, 0.3)):
        x1, y1 = 0.5 + math.sin(a) * l, 0.6 - math.cos(a) * l
        d.poly([(0.5, 0.6), ((0.5 + x1) / 2 + 0.08, (0.6 + y1) / 2), (x1, y1), ((0.5 + x1) / 2 - 0.08, (0.6 + y1) / 2)],
               col if a <= 0 else C.MINT)
    d.poly([(0.26, 0.58), (0.74, 0.58), (0.66, 0.94), (0.34, 0.94)], C.TANGERINE)
    d.rect(0.22, 0.56, 0.56, 0.08, C.shade(C.TANGERINE, 0.8))


@register_icon("dictionary")
def _dictionary(d, col):
    col = col or C.COBALT
    d.rect(0.16, 0.08, 0.66, 0.84, col, 0.05)
    d.rect(0.72, 0.12, 0.14, 0.76, C.CREAM, 0.02)
    d.rect(0.26, 0.24, 0.4, 0.14, C.BRASS, 0.02)
    d.line([(0.3, 0.56), (0.62, 0.56)], C.shade(col, 1.4), 0.04)
    d.line([(0.3, 0.66), (0.56, 0.66)], C.shade(col, 1.4), 0.04)


@register_icon("postit")
def _postit(d, col):
    col = col or (255, 222, 89)
    d.poly([(0.1, 0.1), (0.9, 0.1), (0.9, 0.66), (0.66, 0.9), (0.1, 0.9)], col)
    d.poly([(0.9, 0.66), (0.66, 0.66), (0.66, 0.9)], C.shade(col, 0.8))
    for y in (0.3, 0.44, 0.58):
        d.line([(0.22, y), (0.7 if y < 0.5 else 0.52, y)], C.shade(col, 0.6), 0.035)


@register_icon("bin")
def _bin(d, col):
    col = col or C.SMOKE
    d.poly([(0.2, 0.26), (0.8, 0.26), (0.72, 0.92), (0.28, 0.92)], col)
    d.rect(0.12, 0.16, 0.76, 0.1, C.shade(col, 1.2), 0.03)
    d.rect(0.4, 0.08, 0.2, 0.08, C.shade(col, 1.2), 0.02)
    for x in (0.38, 0.5, 0.62):
        d.line([(x, 0.36), (x - 0.01 if x < 0.5 else x + 0.01 if x > 0.5 else x, 0.82)], C.shade(col, 0.7), 0.035)


@register_icon("headphones")
def _headphones(d, col):
    col = col or C.SIGNAL
    d.arc(0.5, 0.56, 0.36, 0.0, math.pi, C.INK if col == C.INK else C.SMOKE, 0.09)
    d.rect(0.08, 0.5, 0.2, 0.36, col, 0.08)
    d.rect(0.72, 0.5, 0.2, 0.36, col, 0.08)


@register_icon("piggy")
def _piggy(d, col):
    col = col or (242, 155, 182)
    d.ellipse(0.1, 0.28, 0.8, 0.56, col)
    d.poly([(0.26, 0.34), (0.3, 0.14), (0.44, 0.3)], col)
    d.ellipse(0.78, 0.46, 0.16, 0.18, C.shade(col, 0.85))
    d.rect(0.2, 0.76, 0.12, 0.16, col)
    d.rect(0.62, 0.76, 0.12, 0.16, col)
    d.rect(0.42, 0.26, 0.2, 0.05, K, 0.02)
    d.circle(0.68, 0.44, 0.03, K)
    d.circle(0.52, 0.14, 0.1, C.BRASS)


@register_icon("corrector")
def _corrector(d, col):
    col = col or C.CREAM
    d.poly([(0.2, 0.86), (0.7, 0.2), (0.86, 0.32), (0.36, 0.96)], col)
    d.poly([(0.7, 0.2), (0.78, 0.08), (0.94, 0.2), (0.86, 0.32)], C.COBALT)
    d.poly([(0.2, 0.86), (0.36, 0.96), (0.14, 0.98)], C.SMOKE)


@register_icon("energy")
def _energy(d, col):
    col = col or C.MINT
    d.rect(0.26, 0.1, 0.48, 0.82, col, 0.08)
    d.rect(0.3, 0.04, 0.4, 0.08, C.SMOKE, 0.03)
    d.poly([(0.56, 0.24), (0.36, 0.54), (0.5, 0.54), (0.42, 0.8), (0.66, 0.46), (0.52, 0.46), (0.6, 0.24)], K)


@register_icon("cat")
def _cat(d, col):
    col = col or C.TANGERINE
    d.poly([(0.14, 0.12), (0.42, 0.34), (0.2, 0.5)], col)
    d.poly([(0.86, 0.12), (0.58, 0.34), (0.8, 0.5)], col)
    d.ellipse(0.12, 0.28, 0.76, 0.62, col)
    d.circle(0.36, 0.56, 0.06, K)
    d.circle(0.64, 0.56, 0.06, K)
    d.poly([(0.46, 0.68), (0.54, 0.68), (0.5, 0.74)], (242, 155, 182))
    for s in (-1, 1):
        d.line([(0.5 + s * 0.14, 0.72), (0.5 + s * 0.4, 0.68)], C.CREAM, 0.02)


@register_icon("chair")
def _chair(d, col):
    col = col or C.PLUM
    d.rect(0.28, 0.06, 0.44, 0.48, col, 0.1)
    d.rect(0.2, 0.52, 0.6, 0.14, C.shade(col, 1.3), 0.06)
    d.line([(0.5, 0.66), (0.5, 0.82)], C.SMOKE, 0.06)
    d.line([(0.18, 0.92), (0.5, 0.82), (0.82, 0.92)], C.SMOKE, 0.05)
    for x in (0.18, 0.82):
        d.circle(x, 0.93, 0.05, K)


# ================================================================== game things
@register_icon("switch")
def _switch(d, col):
    col = col or C.SIGNAL
    d.rect(0.1, 0.42, 0.8, 0.46, C.shade(C.SMOKE, 0.7), 0.06)
    d.rect(0.18, 0.3, 0.64, 0.2, C.shade(C.SMOKE, 0.9), 0.04)
    d.rect(0.42, 0.06, 0.16, 0.34, col)
    d.rect(0.3, 0.16, 0.4, 0.12, col)
    d.rect(0.18, 0.7, 0.64, 0.06, C.shade(C.SMOKE, 0.5))


@register_icon("manual")
def _manual(d, col):
    col = col or C.TEAL
    d.rect(0.14, 0.08, 0.72, 0.84, col, 0.04)
    d.rect(0.14, 0.08, 0.12, 0.84, C.shade(col, 0.7), 0.0)
    d.rect(0.36, 0.2, 0.4, 0.22, C.CREAM, 0.02)
    d.poly(_star_pts(0.56, 0.31, 0.08, 0.035), C.BRASS)
    d.line([(0.36, 0.58), (0.76, 0.58)], C.shade(col, 1.4), 0.04)
    d.line([(0.36, 0.7), (0.66, 0.7)], C.shade(col, 1.4), 0.04)


@register_icon("coin")
def _coin(d, col):
    col = col or C.BRASS
    d.circle(0.5, 0.5, 0.42, C.shade(col, 0.75))
    d.circle(0.5, 0.46, 0.4, col)
    d.circle(0.5, 0.46, 0.3, C.shade(col, 1.15), 0.03)
    d.line([(0.5, 0.24), (0.5, 0.68)], C.shade(col, 0.6), 0.05)
    d.arc(0.5, 0.38, 0.1, 0.2, 3.6, C.shade(col, 0.6), 0.05)
    d.arc(0.5, 0.56, 0.1, 3.4, 6.6, C.shade(col, 0.6), 0.05)


@register_icon("chip")
def _chip(d, col):
    col = col or C.COBALT
    d.circle(0.5, 0.5, 0.44, col)
    for i in range(8):
        a = i * math.pi / 4
        d.poly([(0.5 + math.cos(a - 0.17) * 0.44, 0.5 + math.sin(a - 0.17) * 0.44),
                (0.5 + math.cos(a + 0.17) * 0.44, 0.5 + math.sin(a + 0.17) * 0.44),
                (0.5 + math.cos(a + 0.15) * 0.3, 0.5 + math.sin(a + 0.15) * 0.3),
                (0.5 + math.cos(a - 0.15) * 0.3, 0.5 + math.sin(a - 0.15) * 0.3)], C.CREAM)
    d.circle(0.5, 0.5, 0.26, C.shade(col, 0.8))
    d.circle(0.5, 0.5, 0.2, col)


@register_icon("lock")
def _lock(d, col):
    col = col or C.BRASS
    d.arc(0.5, 0.42, 0.2, 0.0, math.pi, C.SMOKE, 0.09)
    d.line([(0.3, 0.42), (0.3, 0.5)], C.SMOKE, 0.09, False)
    d.line([(0.7, 0.42), (0.7, 0.5)], C.SMOKE, 0.09, False)
    d.rect(0.18, 0.46, 0.64, 0.46, col, 0.08)
    d.circle(0.5, 0.64, 0.06, K)
    d.rect(0.47, 0.66, 0.06, 0.14, K)


@register_icon("star")
def _star(d, col):
    d.poly(_star_pts(0.5, 0.54, 0.46, 0.2), col or C.BRASS)


@register_icon("clock")
def _clock(d, col):
    col = col or C.CREAM
    d.circle(0.5, 0.54, 0.4, col)
    d.circle(0.5, 0.54, 0.4, K, 0.05)
    d.rect(0.42, 0.04, 0.16, 0.1, C.SIGNAL)
    d.line([(0.5, 0.54), (0.5, 0.3)], K, 0.06)
    d.line([(0.5, 0.54), (0.68, 0.62)], C.SIGNAL, 0.05)


@register_icon("skull")
def _skull(d, col):
    col = col or C.CREAM
    d.circle(0.5, 0.42, 0.36, col)
    d.rect(0.3, 0.6, 0.4, 0.3, col, 0.06)
    d.circle(0.36, 0.44, 0.1, K)
    d.circle(0.64, 0.44, 0.1, K)
    d.poly([(0.5, 0.56), (0.45, 0.66), (0.55, 0.66)], K)
    for x in (0.4, 0.5, 0.6):
        d.line([(x, 0.76), (x, 0.9)], K, 0.03)


@register_icon("flame")
def _flame(d, col):
    # three tongues of uneven height (the middle one tallest, leaning), round base, core low
    col = col or C.TANGERINE
    d.poly([(0.5, 0.96), (0.3, 0.92), (0.16, 0.8), (0.12, 0.63), (0.17, 0.47), (0.25, 0.3), (0.31, 0.45),
            (0.36, 0.42), (0.42, 0.26), (0.52, 0.13), (0.6, 0.02), (0.63, 0.18), (0.66, 0.33), (0.72, 0.44),
            (0.81, 0.36), (0.87, 0.54), (0.87, 0.72), (0.78, 0.88), (0.64, 0.95)], col)
    d.poly([(0.5, 0.92), (0.37, 0.88), (0.3, 0.77), (0.33, 0.64), (0.42, 0.55), (0.5, 0.42), (0.55, 0.56),
            (0.64, 0.64), (0.69, 0.76), (0.63, 0.88)], (255, 211, 77))


@register_icon("check")
def _check(d, col):
    d.line([(0.12, 0.54), (0.4, 0.82), (0.9, 0.2)], col or C.MINT, 0.16)


@register_icon("cross")
def _cross(d, col):
    col = col or C.SIGNAL
    d.line([(0.18, 0.18), (0.82, 0.82)], col, 0.16)
    d.line([(0.82, 0.18), (0.18, 0.82)], col, 0.16)


@register_icon("speaker")
def _speaker(d, col):
    col = col or C.CREAM
    d.poly([(0.08, 0.36), (0.3, 0.36), (0.56, 0.12), (0.56, 0.88), (0.3, 0.64), (0.08, 0.64)], col)
    d.arc(0.56, 0.5, 0.18, -0.9, 0.9, col, 0.06)
    d.arc(0.56, 0.5, 0.32, -0.9, 0.9, col, 0.06)


@register_icon("note")
def _note(d, col):
    col = col or C.CREAM
    d.circle(0.28, 0.76, 0.14, col)
    d.circle(0.76, 0.66, 0.14, col)
    d.rect(0.36, 0.14, 0.07, 0.64, col)
    d.rect(0.84, 0.06, 0.07, 0.62, col)
    d.poly([(0.36, 0.14), (0.91, 0.04), (0.91, 0.18), (0.36, 0.28)], col)


@register_icon("globe")
def _globe(d, col):
    col = col or C.TEAL
    d.circle(0.5, 0.5, 0.42, col)
    d.ellipse(0.32, 0.08, 0.36, 0.84, C.CREAM, 0.035)
    d.line([(0.08, 0.5), (0.92, 0.5)], C.CREAM, 0.035, False)
    d.line([(0.16, 0.3), (0.84, 0.3)], C.CREAM, 0.03, False)
    d.line([(0.16, 0.7), (0.84, 0.7)], C.CREAM, 0.03, False)


@register_icon("trophy")
def _trophy(d, col):
    col = col or C.BRASS
    d.arc(0.24, 0.32, 0.14, 1.2, 4.8, col, 0.06)
    d.arc(0.76, 0.32, 0.14, -1.7, 1.9, col, 0.06)
    d.poly([(0.24, 0.1), (0.76, 0.1), (0.7, 0.44), (0.56, 0.56), (0.44, 0.56), (0.3, 0.44)], col)
    d.rect(0.44, 0.54, 0.12, 0.2, C.shade(col, 0.8))
    d.rect(0.28, 0.74, 0.44, 0.16, C.shade(col, 0.7), 0.03)


@register_icon("crown")
def _crown(d, col):
    col = col or C.BRASS
    d.poly([(0.1, 0.78), (0.08, 0.26), (0.32, 0.5), (0.5, 0.16), (0.68, 0.5), (0.92, 0.26), (0.9, 0.78)], col)
    d.rect(0.1, 0.72, 0.8, 0.14, C.shade(col, 0.8))
    for x, c in ((0.3, C.SIGNAL), (0.5, C.COBALT), (0.7, C.MINT)):
        d.circle(x, 0.79, 0.04, c)


@register_icon("dice")
def _dice(d, col):
    col = col or C.CREAM
    d.rect(0.12, 0.12, 0.76, 0.76, col, 0.14)
    for x, y in ((0.32, 0.32), (0.5, 0.5), (0.68, 0.68), (0.68, 0.32), (0.32, 0.68)):
        d.circle(x, y, 0.07, C.SIGNAL if (x, y) == (0.5, 0.5) else K)


@register_icon("boss")
def _boss(d, col):
    # the house boss: a red keycap wearing a brass crown (no faces: DESIGN §3)
    col = col or C.SIGNAL
    d.poly([(0.22, 0.36), (0.2, 0.1), (0.36, 0.23), (0.5, 0.04), (0.64, 0.23), (0.8, 0.1), (0.78, 0.36)], C.BRASS)
    d.circle(0.5, 0.06, 0.05, C.BRASS)
    d.rect(0.1, 0.34, 0.8, 0.6, C.shade(col, 0.62), 0.1)
    d.rect(0.19, 0.36, 0.62, 0.44, col, 0.08)
    d.line([(0.28, 0.45), (0.56, 0.45)], C.shade(col, 1.35), 0.05)
    d.poly([(0.5, 0.5), (0.6, 0.6), (0.5, 0.7), (0.4, 0.6)], K)        # a suit diamond as the legend


@register_icon("arrow_up")
def _arrow_up(d, col):
    col = col or C.MINT
    d.poly([(0.5, 0.06), (0.92, 0.5), (0.66, 0.5), (0.66, 0.94), (0.34, 0.94), (0.34, 0.5), (0.08, 0.5)], col)


@register_icon("knight")
def _knight(d, col):
    from .symbols import KNIGHT, KNIGHT_EYE
    col = col or C.BRASS
    d.poly([(0.1 + x * 0.8, 0.06 + y * 0.88) for x, y in KNIGHT], col)
    d.poly([(0.1 + x * 0.8, 0.06 + y * 0.88) for x, y in KNIGHT[4:9]] + [(0.62, 0.5)], C.shade(col, 0.8))
    d.circle(0.1 + KNIGHT_EYE[0] * 0.8, 0.06 + KNIGHT_EYE[1] * 0.88, KNIGHT_EYE[2], K)
    d.rect(0.12, 0.88, 0.76, 0.1, C.shade(col, 0.7), 0.02)


@register_icon("blind_small")
def _blind_small(d, col):
    col = col or C.COBALT
    d.circle(0.5, 0.5, 0.42, col)
    d.circle(0.5, 0.5, 0.3, C.shade(col, 1.3), 0.05)


@register_icon("blind_big")
def _blind_big(d, col):
    col = col or C.TANGERINE
    d.circle(0.5, 0.5, 0.44, col)
    d.poly(_star_pts(0.5, 0.52, 0.28, 0.12), C.CREAM)


# ================================================================== rendering
def _outline_and_shadow(src: pygame.Surface, ow: int, shadow: int) -> pygame.Surface:
    mask = pygame.mask.from_surface(src, 16)
    sil = mask.to_surface(setcolor=C.INK + (255,), unsetcolor=(0, 0, 0, 0))
    w, h = src.get_size()
    pad = ow + shadow
    out = pygame.Surface((w + 2 * pad, h + 2 * pad), pygame.SRCALPHA)
    offs = [(dx, dy) for dx in range(-ow, ow + 1) for dy in range(-ow, ow + 1) if dx * dx + dy * dy <= ow * ow + 1]
    if shadow:
        for dx, dy in offs:
            out.blit(sil, (pad + dx + shadow, pad + dy + shadow))
    for dx, dy in offs:
        out.blit(sil, (pad + dx, pad + dy))
    out.blit(src, (pad, pad))
    return out


def icon_surface(name: str, size: int, color: tuple | None = None, outline: bool = True,
                 shadow: bool = True) -> pygame.Surface:
    """A cached pictogram surface about ``size`` px wide (plus outline/shadow margin)."""
    size = max(8, int(size))
    key = (name, size, tuple(color) if color else None, outline, shadow)
    s = _cache.get(key)
    if s is not None:
        return s
    fn = ICONS.get(name)
    big = pygame.Surface((size * SS, size * SS), pygame.SRCALPHA)
    if fn is not None:
        fn(Pen(big), tuple(color[:3]) if color else None)
    else:
        Pen(big).circle(0.5, 0.5, 0.3, color or C.SMOKE)
    small = pygame.transform.smoothscale(big, (size, size))
    if outline:
        ow = max(1, round(size / 26))
        small = _outline_and_shadow(small, ow, max(1, round(size / 18)) if shadow else 0)
    if len(_cache) > 600:
        _cache.clear()
    _cache[key] = small
    return small


def icon(surf: pygame.Surface, name: str, center: tuple, size: int, color: tuple | None = None,
         outline: bool = True, shadow: bool = True, angle: float = 0.0, alpha: int = 255) -> pygame.Rect:
    """Draw a pictogram centred at ``center``. Unknown names draw a neutral dot."""
    img = icon_surface(name, size, color, outline, shadow)
    if angle:
        img = pygame.transform.rotozoom(img, angle, 1.0)
    r = img.get_rect(center=(int(center[0]), int(center[1])))
    if alpha < 255:
        img.set_alpha(max(0, int(alpha)))
        surf.blit(img, r)
        img.set_alpha(255)
    else:
        surf.blit(img, r)
    return r
