"""Hand-drawn stand-ins for symbols our three fonts lack (★ ✓ ⏎ ⌫ ⇧ ♠ ♞ ✿ ...).

Each glyph is drawn with pygame.draw in a unit square, 4x supersampled and scaled down, so it
looks the same on every OS (no dependency on system emoji/symbol fonts). Used automatically by
``fonts.text``; you can also call ``render(ch, size, color, font)`` directly.
"""

from __future__ import annotations

import math

import pygame

SS = 4  # supersampling


# a chess knight (the "gambit"), facing left, in a unit square
KNIGHT = [(0.14, 1.0), (0.88, 1.0), (0.86, 0.87), (0.75, 0.83), (0.79, 0.62), (0.84, 0.4), (0.78, 0.22),
          (0.64, 0.08), (0.55, 0.0), (0.48, 0.1), (0.37, 0.12), (0.22, 0.23), (0.09, 0.42), (0.04, 0.53),
          (0.1, 0.61), (0.25, 0.59), (0.37, 0.53), (0.45, 0.57), (0.33, 0.72), (0.27, 0.83), (0.16, 0.87)]
KNIGHT_EYE = (0.38, 0.29, 0.05)


def _star(cx, cy, r_out, r_in, n=5, rot=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def _heart(cx, cy, s, steps=40):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 34, cy - y * s / 34 - s * 0.05))
    return pts


def _arrow_up(cx, top, bottom, half_w, head_h, stem_w):
    return [(cx, top), (cx + half_w, top + head_h), (cx + stem_w, top + head_h), (cx + stem_w, bottom),
            (cx - stem_w, bottom), (cx - stem_w, top + head_h), (cx - half_w, top + head_h)]


def _draw(ch: str, s: pygame.Surface, c: tuple) -> bool:
    """Draw glyph ``ch`` filling the square surface ``s``. Returns False if unknown."""
    W = s.get_width()

    def P(x, y):
        return (x * W, y * W)

    def poly(pts, width=0):
        pygame.draw.polygon(s, c, [P(x, y) for x, y in pts], int(width * W) if width else 0)

    def line(pts, width):
        w = max(1, int(width * W))
        pts = [P(x, y) for x, y in pts]
        pygame.draw.lines(s, c, False, pts, w)
        for p in pts:
            pygame.draw.circle(s, c, p, w / 2)

    def circle(x, y, r, width=0):
        pygame.draw.circle(s, c, P(x, y), r * W, int(width * W) if width else 0)

    def clear_circle(x, y, r):
        pygame.draw.circle(s, (0, 0, 0, 0), P(x, y), r * W)

    def rect(x, y, w, h, width=0, radius=0):
        pygame.draw.rect(s, c, pygame.Rect(int(x * W), int(y * W), int(w * W), int(h * W)),
                         int(width * W) if width else 0, int(radius * W))

    if ch == "★":
        poly(_star(0.5, 0.54, 0.5, 0.21))
    elif ch == "☆":
        poly(_star(0.5, 0.54, 0.5, 0.21), 0.09)
    elif ch in "✓✔":
        line([(0.1, 0.55), (0.38, 0.82), (0.92, 0.18)], 0.15)
    elif ch in "✗✕✘":
        line([(0.15, 0.15), (0.85, 0.85)], 0.15)
        line([(0.85, 0.15), (0.15, 0.85)], 0.15)
    elif ch == "⏎":
        line([(0.85, 0.12), (0.85, 0.62), (0.18, 0.62)], 0.11)
        poly([(0.05, 0.62), (0.32, 0.4), (0.32, 0.84)])
    elif ch == "⌫":
        poly([(0.02, 0.5), (0.3, 0.18), (0.98, 0.18), (0.98, 0.82), (0.3, 0.82)], 0.08)
        line([(0.48, 0.36), (0.76, 0.64)], 0.08)
        line([(0.76, 0.36), (0.48, 0.64)], 0.08)
    elif ch == "⇧":
        poly(_arrow_up(0.5, 0.06, 0.94, 0.45, 0.45, 0.2), 0.08)
    elif ch == "⇪":
        poly(_arrow_up(0.5, 0.04, 0.68, 0.45, 0.38, 0.2), 0.08)
        rect(0.3, 0.8, 0.4, 0.14)
    elif ch == "⇥":
        line([(0.05, 0.5), (0.72, 0.5)], 0.11)
        poly([(0.82, 0.5), (0.52, 0.25), (0.52, 0.75)])
        rect(0.86, 0.2, 0.1, 0.6)
    elif ch == "❖":
        for dx, dy in ((0, -0.26), (0.26, 0), (0, 0.26), (-0.26, 0)):
            x, y = 0.5 + dx, 0.5 + dy
            poly([(x, y - 0.2), (x + 0.2, y), (x, y + 0.2), (x - 0.2, y)])
    elif ch == "♥":
        poly(_heart(0.5, 0.55, 1.0))
    elif ch == "♦":
        poly([(0.5, 0.02), (0.86, 0.5), (0.5, 0.98), (0.14, 0.5)])
    elif ch == "♠":
        poly([(x, 1.08 - y) for x, y in _heart(0.5, 0.5, 0.95)])
        poly([(0.5, 0.6), (0.68, 1.0), (0.32, 1.0)])
    elif ch == "♣":
        circle(0.5, 0.28, 0.22)
        circle(0.27, 0.58, 0.22)
        circle(0.73, 0.58, 0.22)
        poly([(0.5, 0.45), (0.68, 1.0), (0.32, 1.0)])
    elif ch == "♞":
        poly([(0.08 + x * 0.84, y) for x, y in KNIGHT])
        clear_circle(0.08 + KNIGHT_EYE[0] * 0.84, KNIGHT_EYE[1], KNIGHT_EYE[2])
    elif ch == "✿":
        for i in range(5):
            a = -math.pi / 2 + i * 2 * math.pi / 5
            circle(0.5 + math.cos(a) * 0.27, 0.5 + math.sin(a) * 0.27, 0.22)
        clear_circle(0.5, 0.5, 0.1)
    elif ch == "☼":
        circle(0.5, 0.5, 0.2, 0.08)
        for i in range(8):
            a = i * math.pi / 4
            line([(0.5 + math.cos(a) * 0.32, 0.5 + math.sin(a) * 0.32),
                  (0.5 + math.cos(a) * 0.46, 0.5 + math.sin(a) * 0.46)], 0.08)
    elif ch in "☾☽":
        circle(0.5, 0.5, 0.42)
        clear_circle(0.68, 0.4, 0.36)
    elif ch == "❦":
        poly(_heart(0.42, 0.55, 0.8))
        line([(0.62, 0.78), (0.82, 0.92), (0.95, 0.7)], 0.07)
    elif ch in "⇱⇲":
        flip = ch == "⇲"

        def F(x, y):
            return (1 - x, 1 - y) if flip else (x, y)
        line([F(0.08, 0.08), F(0.92, 0.08)], 0.08)
        line([F(0.92, 0.92), F(0.3, 0.3)], 0.1)
        poly([F(0.2, 0.2), F(0.58, 0.24), F(0.24, 0.58)])
    elif ch in "⇞⇟":
        down = ch == "⇟"

        def F(x, y):
            return (x, 1 - y) if down else (x, y)
        poly([F(0.5, 0.02), F(0.9, 0.4), F(0.1, 0.4)])
        poly([F(0.5, 0.36), F(0.9, 0.74), F(0.1, 0.74)])
        line([F(0.5, 0.7), F(0.5, 0.98)], 0.1)
    elif ch == "◉":
        circle(0.5, 0.5, 0.46, 0.08)
        circle(0.5, 0.5, 0.22)
    elif ch in "◼■":
        rect(0.12, 0.12, 0.76, 0.76)
    elif ch == "□":
        rect(0.12, 0.12, 0.76, 0.76, 0.08)
    elif ch == "▮":
        rect(0.25, 0.04, 0.5, 0.92)
    elif ch == "▯":
        rect(0.25, 0.04, 0.5, 0.92, 0.08)
    elif ch == "↻":
        pygame.draw.arc(s, c, pygame.Rect(int(0.12 * W), int(0.14 * W), int(0.76 * W), int(0.76 * W)),
                        -math.pi * 0.25, math.pi * 1.35, max(1, int(0.11 * W)))
        poly([(0.78, 0.04), (0.96, 0.38), (0.6, 0.36)])
    elif ch == "⌨":
        rect(0.02, 0.22, 0.96, 0.6, 0.07, 0.08)
        for r in range(2):
            for k in range(5):
                rect(0.14 + k * 0.15, 0.33 + r * 0.15, 0.09, 0.08)
        rect(0.28, 0.63, 0.44, 0.07)
    elif ch == "♩":
        circle(0.4, 0.78, 0.17)
        rect(0.51, 0.04, 0.08, 0.76)
    elif ch == "♫":
        circle(0.24, 0.8, 0.15)
        circle(0.74, 0.7, 0.15)
        rect(0.33, 0.12, 0.08, 0.7)
        rect(0.83, 0.04, 0.08, 0.68)
        poly([(0.33, 0.12), (0.91, 0.02), (0.91, 0.18), (0.33, 0.28)])
    elif ch == "ϟ":
        poly([(0.6, 0.0), (0.2, 0.55), (0.46, 0.55), (0.34, 1.0), (0.82, 0.4), (0.55, 0.4), (0.7, 0.0)])
    elif ch in "▶▸":
        poly([(0.15, 0.1), (0.9, 0.5), (0.15, 0.9)])
    elif ch in "◀◂":
        poly([(0.85, 0.1), (0.1, 0.5), (0.85, 0.9)])
    elif ch == "●":
        circle(0.5, 0.5, 0.4)
    elif ch == "◆":
        poly([(0.5, 0.05), (0.92, 0.5), (0.5, 0.95), (0.08, 0.5)])
    elif ch == "◇":
        poly([(0.5, 0.05), (0.92, 0.5), (0.5, 0.95), (0.08, 0.5)], 0.08)
    elif ch == "⏻":
        pygame.draw.arc(s, c, pygame.Rect(int(0.1 * W), int(0.14 * W), int(0.8 * W), int(0.8 * W)),
                        math.pi * 0.65, math.pi * 2.35, max(1, int(0.1 * W)))
        rect(0.45, 0.02, 0.1, 0.46)
    elif ch == "≡":
        for y in (0.2, 0.46, 0.72):
            rect(0.08, y, 0.84, 0.1)
    else:
        return False
    return True


_KNOWN = set("★☆✓✔✗✕✘⏎⌫⇧⇪⇥❖♥♦♠♣♞✿☼☾☽❦⇱⇲⇞⇟◉◼■□▮▯↻⌨♩♫ϟ▶▸◀◂●◆◇⏻≡")


def has(ch: str) -> bool:
    return ch in _KNOWN


def render(ch: str, size: int, color: tuple, font: pygame.font.Font | None = None) -> pygame.Surface:
    """The glyph as a surface as tall as ``font``'s lines, sitting on the cap height."""
    if font is not None:
        h = font.get_height()
        asc = font.get_ascent()
    else:
        h, asc = int(size * 1.2), int(size * 0.95)
    g = max(4, int(round(size * 0.62)))
    big = pygame.Surface((g * SS, g * SS), pygame.SRCALPHA)
    if not _draw(ch, big, tuple(color[:3]) + (255,)):
        return pygame.Surface((1, h), pygame.SRCALPHA)
    small = pygame.transform.smoothscale(big, (g, g))
    pad = max(1, g // 7)
    out = pygame.Surface((g + 2 * pad, h), pygame.SRCALPHA)
    cy = int(asc * 0.66)
    out.blit(small, (pad, max(0, min(h - g, cy - g // 2))))
    return out
