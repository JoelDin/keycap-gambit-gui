"""Sizes, the "El Garito" palette, background palettes per scene and asset paths.

Colours are ``(r, g, b)`` tuples. Use the names, never raw hex in scenes::

    from keycap_gambit_gui import config as C
    pygame.draw.rect(surf, C.BRASS, rect)
    C.rgba(C.INK, 160)          # with alpha
    C.mix(C.CREAM, C.INK, 0.3)  # 30 % of the way from cream to ink
"""

from __future__ import annotations

import os

# ------------------------------------------------------------------ canvas
W, H = 1280, 720                 # logical canvas: every scene draws in these coordinates
SIZE = (W, H)
FPS = 60

# ------------------------------------------------------------------ palette


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


INK = hex_rgb("#130f1c")        # darkest: outlines, hard shadows
LACQUER = hex_rgb("#24162e")    # panels
PLUM = hex_rgb("#3a2045")       # raised panels
OXBLOOD = hex_rgb("#6e1f2c")    # boss / danger backgrounds
BRASS = hex_rgb("#e8b04b")      # headings, money, highlights
CREAM = hex_rgb("#f4e8cc")      # main text, paper
SMOKE = hex_rgb("#8d81a0")      # secondary text
COBALT = hex_rgb("#3d7bff")     # chips
SIGNAL = hex_rgb("#ff4d3d")     # mult, errors
MINT = hex_rgb("#7cf2b0")       # correct letters, success
TEAL = hex_rgb("#25a99a")       # calm scenes (school)
TANGERINE = hex_rgb("#ff8a3d")  # accents, streak fire

PALETTE = {
    "ink": INK, "lacquer": LACQUER, "plum": PLUM, "oxblood": OXBLOOD, "brass": BRASS,
    "cream": CREAM, "smoke": SMOKE, "cobalt": COBALT, "signal": SIGNAL, "mint": MINT,
    "teal": TEAL, "tangerine": TANGERINE,
}

# Background "ink marbling" palettes: (paper/base, middle ink, accent ink).
SCENE_PALETTES = {
    "menu": (INK, PLUM, TEAL),
    "boot": (INK, LACQUER, BRASS),
    "lang": (INK, LACQUER, BRASS),
    "blind": (INK, LACQUER, COBALT),
    "play": (INK, LACQUER, COBALT),
    "boss": (INK, OXBLOOD, SIGNAL),
    "shop": (INK, PLUM, BRASS),
    "cashout": (INK, PLUM, BRASS),
    "victory": (INK, PLUM, BRASS),
    "gameover": (INK, OXBLOOD, PLUM),
    "school": (INK, TEAL, MINT),
    "results": (INK, LACQUER, MINT),
    "workshop": (INK, LACQUER, TANGERINE),
    "stats": (INK, LACQUER, TEAL),
    "howto": (INK, PLUM, COBALT),
    "options": (INK, LACQUER, SMOKE),
    "dark": (INK, INK, LACQUER),
}

# ------------------------------------------------------------------ shapes
OUTLINE = 2          # ink outline of panels and keycaps
RADIUS = 7           # corner radius of card stock
SHADOW = 6           # hard offset shadow (down-right, no blur)
SKIRT = 7            # keycap extrusion

# ------------------------------------------------------------------ paths
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
FONTS = os.path.join(ASSETS, "fonts")
FONT_TITLE = os.path.join(FONTS, "Bungee-Regular.ttf")       # titles, big numbers
FONT_UI = os.path.join(FONTS, "Jersey10-Regular.ttf")        # UI text
FONT_MONO = os.path.join(FONTS, "JetBrainsMono.ttf")         # the text being typed


# ------------------------------------------------------------------ helpers
def rgba(c: tuple, a: int = 255) -> tuple:
    return (c[0], c[1], c[2], a)


def mix(a: tuple, b: tuple, t: float) -> tuple:
    """Linear mix of two colours, ``t`` = 0 gives ``a``, 1 gives ``b``."""
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


def shade(c: tuple, f: float) -> tuple:
    """Darken (f < 1) or lighten (f > 1, towards white) a colour."""
    if f <= 1:
        return tuple(int(v * f) for v in c[:3])
    return mix(c[:3], (255, 255, 255), f - 1)


def luma(c: tuple) -> float:
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255.0


HINT = mix(SMOKE, CREAM, 0.35)   # key hints / footers: readable in the vignetted corners
