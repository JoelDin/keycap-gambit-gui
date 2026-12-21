"""Drawing helpers in the house style: cut card stock, keycaps, chip/mult tiles, pictograms.

Rules of the house (DESIGN.md §3): 2 px ink outline, small radius, a *hard* offset shadow
(ink, down-right, no blur). Buttons are keycaps: a top face plus a darker skirt; pressing
pushes the face down.

    from keycap_gambit_gui.ui import draw as D
    D.panel(surf, rect)                                    # lacquer card with ink outline + shadow
    D.panel(surf, rect, fill=C.CREAM, shadow=4, ticket=True)
    face = D.keycap(surf, rect, C.BRASS, "ENTER", press=spring.value, shadow=5)
    D.tile(surf, rect, "120", "chips")                     # cobalt chips tile, signal mult tile
    D.icon(surf, "coffee", rect.center, 48)                # procedural pictogram (see icons.py)
"""

from __future__ import annotations

import math
import random

import pygame

from .. import config as C
from . import fonts
from . import icons  # noqa: F401
from .icons import ICONS, icon, register_icon  # noqa: F401  (re-exported)


def _r(rect) -> pygame.Rect:
    return rect if isinstance(rect, pygame.Rect) else pygame.Rect(rect)


_VEILS: dict = {}


def veil(surf: pygame.Surface, color=C.INK, alpha: int = 160, rect=None) -> None:
    """Translucent wash over ``surf`` (or ``rect``) that is correct on the transparent canvas.

    Always use this (or a SRCALPHA surface) to darken/tint: blitting a plain surface with
    ``set_alpha`` over transparent canvas pixels picks up stale colours left by text blits."""
    r = pygame.Rect(rect) if rect is not None else surf.get_rect()
    if r.w <= 0 or r.h <= 0 or alpha <= 0:
        return
    if not surf.get_flags() & pygame.SRCALPHA or surf is pygame.display.get_surface():
        # an opaque target (the web build draws straight onto the screen): the same blend as two
        # plain fills, dst * (1 - a) + color * a, far cheaper than an alpha blit in WebAssembly
        a = max(0, min(255, int(alpha)))
        k = 255 - a
        surf.fill((k, k, k), r, special_flags=pygame.BLEND_RGB_MULT)
        surf.fill(tuple(c * a // 255 for c in color[:3]), r, special_flags=pygame.BLEND_RGB_ADD)
        return
    key = (r.size, tuple(color[:3]))
    v = _VEILS.get(key)
    if v is None:
        if len(_VEILS) > 24:
            _VEILS.clear()
        v = _VEILS[key] = [pygame.Surface(r.size, pygame.SRCALPHA), -1]
    if v[1] != alpha:
        v[0].fill((*color[:3], max(0, min(255, int(alpha)))))
        v[1] = alpha
    surf.blit(v[0], r.topleft)


def rrect(surf, color, rect, radius=C.RADIUS, width=0) -> None:
    """Rounded rect (no anti-aliasing: crisp, printed edges)."""
    pygame.draw.rect(surf, color, _r(rect), width, max(0, int(radius)))


def hard_shadow(surf, rect, offset=C.SHADOW, radius=C.RADIUS, color=C.INK, alpha=255) -> None:
    r = _r(rect).move(offset, offset)
    if alpha >= 255:
        rrect(surf, color, r, radius)
    else:
        tmp = pygame.Surface(r.size, pygame.SRCALPHA)
        rrect(tmp, color + (alpha,), tmp.get_rect(), radius)
        surf.blit(tmp, r)


def hatch(surf, rect, color=C.INK, gap=5, width=1, clip_radius=0) -> None:
    """Diagonal print hatching inside ``rect`` (riso-style shading)."""
    r = _r(rect)
    old = surf.get_clip()
    surf.set_clip(r.clip(old) if old else r)
    for x in range(r.left - r.height, r.right, gap):
        pygame.draw.line(surf, color, (x, r.bottom), (x + r.height, r.top), width)
    surf.set_clip(old)


def panel(surf, rect, fill=C.LACQUER, outline=C.INK, shadow=C.SHADOW, radius=C.RADIUS, border=C.OUTLINE,
          highlight=True, ticket=False, header=None, header_fill=None) -> pygame.Rect:
    """Cut card stock: hard ink shadow, fill, ink outline, a lighter top edge.

    ``ticket=True`` punches two half-circle notches in the sides (receipts, toasts).
    ``header="TEXT"`` draws a Bungee title band at the top (``header_fill`` defaults to plum).
    Returns the inner rect (inside the outline).
    """
    r = _r(rect)
    if shadow:
        hard_shadow(surf, r, shadow, radius)
    rrect(surf, fill, r, radius)
    if highlight:
        hl = C.shade(fill, 1.12) if C.luma(fill) < 0.5 else C.shade(fill, 1.04)
        pygame.draw.line(surf, hl, (r.left + radius, r.top + border + 1), (r.right - radius - 1, r.top + border + 1),
                         2)
    if header:
        hf = header_fill or C.PLUM
        hr = pygame.Rect(r.left, r.top, r.width, 40)
        rrect(surf, hf, hr, radius)
        pygame.draw.rect(surf, hf, (r.left, r.top + 20, r.width, 20))
        pygame.draw.line(surf, outline, (r.left, hr.bottom), (r.right - 1, hr.bottom), border)
        fonts.draw(surf, header, (r.left + 16, hr.centery + 1), 22, C.BRASS, "title", "midleft", shadow=C.INK,
                   shadow_offset=(0, 2))
    if border:
        rrect(surf, outline, r, radius, border)
    if ticket:
        for y in (r.centery,):
            for x in (r.left, r.right - 1):
                pygame.draw.circle(surf, (0, 0, 0, 0) if surf.get_flags() & pygame.SRCALPHA else C.INK, (x, y), 7)
                pygame.draw.circle(surf, outline, (x, y), 7, border)
    return r.inflate(-2 * border, -2 * border)


_stickers: dict = {}


def sticker_size(text: str, size: int = 20, max_width: int = 260, kind: str = "ui", pad=(14, 10)) -> tuple:
    """(w, h) of a sticker that fits ``text`` wrapped at ``max_width`` (use it to size from the copy)."""
    lines = fonts.wrap(text, size, max_width - 2 * pad[0], kind)
    w = max(fonts.measure(ln, size, kind)[0] for ln in lines) + 2 * pad[0] + 6
    h = fonts.line_height(size, kind) * len(lines) + 2 * pad[1]
    return (int(w), int(h))


def sticker(surf, rect, fill=C.BRASS, angle=-4.0, text=None, size=20, color=C.INK, kind="ui",
            shadow=4) -> None:
    """A slightly rotated paper sticker / sticky note with optional centered text (cached sprites)."""
    r = _r(rect)
    qa = round(angle * 2) / 2                       # 0.5° steps: a wobble reuses a few sprites
    key = (r.size, tuple(fill[:3]), qa, text, size, tuple(color[:3]), kind, shadow)
    rot = _stickers.get(key)
    if rot is None:
        tmp = pygame.Surface((r.width + shadow + 4, r.height + shadow + 4), pygame.SRCALPHA)
        inner = pygame.Rect(2, 2, r.width, r.height)
        panel(tmp, inner, fill=fill, shadow=shadow, radius=3, highlight=False)
        if text:
            lines = fonts.wrap(text, size, r.width - 20, kind)
            lh = fonts.line_height(size, kind)
            y = inner.centery - lh * len(lines) / 2
            for ln in lines:
                fonts.draw(tmp, ln, (inner.centerx, y), size, color, kind, "midtop")
                y += lh
        rot = pygame.transform.rotozoom(tmp, qa, 1.0)
        if len(_stickers) > 96:
            _stickers.clear()
        _stickers[key] = rot
    surf.blit(rot, rot.get_rect(center=r.center))


# ------------------------------------------------------------------ keycaps
def keycap(surf, rect, face=C.CREAM, legend=None, legend_color=None, *, depth=C.SKIRT, press=0.0,
           outline=C.INK, border=2, radius=6, shadow=0, size=None, kind="ui", icon_name=None,
           align="center", skirt=None, sub=None, sub_color=None, alpha=255) -> pygame.Rect:
    """A keycap button. ``rect`` is its whole footprint (face at rest + skirt).

    ``press`` 0..1 pushes the face down (use a Spring). ``shadow`` > 0 adds the hard ink shadow
    under the footprint (for caps floating over the background). ``legend`` is drawn on the face
    (``align`` "center" or "left"), ``sub`` is a smaller second line. Returns the face rect.
    """
    r = _r(rect)
    if alpha < 255:
        tmp = pygame.Surface((r.width + shadow + 2, r.height + shadow + 2), pygame.SRCALPHA)
        face_r = keycap(tmp, pygame.Rect(0, 0, r.width, r.height), face, legend, legend_color, depth=depth,
                        press=press, outline=outline, border=border, radius=radius, shadow=shadow, size=size,
                        kind=kind, icon_name=icon_name, align=align, skirt=skirt, sub=sub, sub_color=sub_color)
        tmp.set_alpha(alpha)
        surf.blit(tmp, r.topleft)
        return face_r.move(r.topleft)
    press = 0.0 if press < 0 else 1.0 if press > 1 else press
    travel = int(round(depth * 0.72 * press))
    if shadow:
        hard_shadow(surf, r, shadow, radius)
    skirt = skirt or C.shade(face, 0.6)
    body = pygame.Rect(r.x, r.y + travel, r.w, r.h - travel)
    rrect(surf, skirt, body, radius)
    m = max(2, min(5, r.w // 22))
    face_r = pygame.Rect(body.x + m, body.y + max(1, border - 1), body.w - 2 * m, r.h - depth - max(1, border - 1))
    # a darker strip where the face meets the skirt (the sculpt)
    pygame.draw.rect(surf, C.shade(skirt, 0.82), (face_r.x, face_r.bottom - 1, face_r.w, 3), 0, 2)
    rrect(surf, face, face_r, max(2, radius - 1))
    hl = C.shade(face, 1.22) if C.luma(face) < 0.75 else C.shade(face, 1.08)
    inset = max(3, radius // 2)                  # big round corners: keep the sheen on the cap
    pygame.draw.line(surf, hl, (face_r.x + inset, face_r.y + 2), (face_r.right - max(4, inset), face_r.y + 2), 2)
    if border:
        rrect(surf, outline, body, radius, border)
    lc = legend_color or (C.INK if C.luma(face) > 0.55 else C.CREAM)
    if icon_name:
        isz = int(min(face_r.h, face_r.w) * 0.72)
        icx = face_r.x + face_r.h // 2 + 4 if (legend and align == "left") else face_r.centerx
        icon(surf, icon_name, (icx, face_r.centery), isz)
    if legend:
        fs = size or max(10, int(face_r.h * (0.44 if sub else 0.62)))
        ss = max(10, int(fs * 0.64))
        sc = sub_color or (C.shade(lc, 0.8) if C.luma(lc) > 0.5 else C.mix(lc, face, 0.35))
        if align == "left":
            x = face_r.x + (face_r.h + 8 if icon_name else 12)
            maxw = face_r.right - x - 8
            if sub:
                fonts.draw_cap(surf, fonts.clip(legend, fs, maxw, kind), x, face_r.y + face_r.h * 0.36, fs, lc, kind)
                fonts.draw_cap(surf, fonts.clip(sub, ss, maxw, "ui"), x, face_r.y + face_r.h * 0.74, ss, sc, "ui")
            else:
                fonts.draw_cap(surf, fonts.clip(legend, fs, maxw, kind), x, face_r.centery, fs, lc, kind)
        else:
            cx = face_r.centerx
            if sub:
                fonts.draw_cap(surf, fonts.clip(legend, fs, face_r.w - 6, kind), cx, face_r.y + face_r.h * 0.4, fs,
                               lc, kind, "center")
                fonts.draw_cap(surf, fonts.clip(sub, ss, face_r.w - 6, "ui"), cx, face_r.y + face_r.h * 0.78, ss, sc,
                               "ui", "center")
            else:
                fonts.draw_cap(surf, fonts.clip(legend, fs, face_r.w - 6, kind), cx, face_r.centery, fs, lc, kind,
                               "center")
    return face_r


_cap_cache: dict = {}


def keycap_surface(w, h, face, legend=None, legend_color=None, depth=C.SKIRT, press=0.0, size=None,
                   kind="ui", radius=6, border=2, shadow=0) -> pygame.Surface:
    """A cached keycap image (for particles, logos, transitions). ``press`` is quantised."""
    pq = round(press * 8) / 8
    key = (w, h, tuple(face), legend, tuple(legend_color) if legend_color else None, depth, pq, size, kind,
           radius, border, shadow)
    s = _cap_cache.get(key)
    if s is None:
        if len(_cap_cache) > 800:
            _cap_cache.clear()
        s = pygame.Surface((w + shadow + 1, h + shadow + 1), pygame.SRCALPHA)
        keycap(s, pygame.Rect(0, 0, w, h), face, legend, legend_color, depth=depth, press=pq, size=size,
               kind=kind, radius=radius, border=border, shadow=shadow)
        _cap_cache[key] = s
    return s


# ------------------------------------------------------------------ tiles
TILE_COLORS = {"chips": (C.COBALT, C.CREAM), "mult": (C.SIGNAL, C.CREAM), "money": (C.BRASS, C.INK),
               "plain": (C.PLUM, C.CREAM), "good": (C.MINT, C.INK), "dark": (C.LACQUER, C.CREAM)}


def tile(surf, rect, value: str, kind: str = "chips", label: str | None = None, press=0.0, scale=1.0,
         size=None) -> pygame.Rect:
    """A chips / mult / money tile: a chunky keycap with a big Bungee number.

    ``scale`` (e.g. a Spring resting at 1) makes the number pop without moving the tile.
    """
    r = _r(rect)
    face, ink = TILE_COLORS.get(kind, TILE_COLORS["plain"])
    fr = keycap(surf, r, face, None, depth=8, press=press, shadow=4)
    fs = size or int(fr.h * (0.5 if label else 0.62))
    img = fonts.text_shadow(value, fs, ink, C.shade(face, 0.55), (0, 2), "title")
    if abs(scale - 1) > 0.01:
        img = pygame.transform.rotozoom(img, 0, max(0.1, scale))
    cy = fr.centery + (fr.h * 0.12 if label else 0)
    surf.blit(img, img.get_rect(center=(fr.centerx, int(cy))))
    if label:
        fonts.draw(surf, label, (fr.centerx, fr.y + 4), max(12, int(fr.h * 0.26)), C.shade(ink, 0.9) if ink != C.INK
                   else C.shade(face, 0.45), "ui", "midtop")
    return fr


# ------------------------------------------------------------------ misc
def dashed_line(surf, color, a, b, dash=8, gap=6, width=2) -> None:
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    if length < 1:
        return
    dx, dy = (bx - ax) / length, (by - ay) / length
    d = 0.0
    while d < length:
        e = min(length, d + dash)
        pygame.draw.line(surf, color, (ax + dx * d, ay + dy * d), (ax + dx * e, ay + dy * e), width)
        d += dash + gap


def progress_bar(surf, rect, value: float, fill=C.BRASS, back=C.INK, notches: int = 0) -> None:
    """A chunky segmented bar (ink well, brass fill, optional notches)."""
    r = _r(rect)
    rrect(surf, back, r, 4)
    v = max(0.0, min(1.0, value))
    if v > 0:
        fr = pygame.Rect(r.x + 3, r.y + 3, int((r.w - 6) * v), r.h - 6)
        if fr.w > 0:
            rrect(surf, fill, fr, 3)
            pygame.draw.line(surf, C.shade(fill, 1.2), (fr.x + 2, fr.y + 1), (fr.right - 3, fr.y + 1), 1)
    for i in range(1, notches):
        x = r.x + 3 + (r.w - 6) * i // notches
        pygame.draw.line(surf, back, (x, r.y + 3), (x, r.bottom - 4), 2)


def scribble_underline(surf, x0, x1, y, color=C.BRASS, seed=1, width=3) -> None:
    """A hand-drawn wobbly underline (a marker stroke under a title)."""
    rng = random.Random(seed)
    pts = []
    n = max(3, int((x1 - x0) / 14))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        pts.append((x, y + rng.uniform(-1.6, 1.6) + math.sin(i * 0.9) * 1.2))
    pygame.draw.lines(surf, color, False, pts, width)


def key_hint(surf, pos, key: str, label: str, size=20, color=C.HINT, anchor="topleft") -> pygame.Rect:
    """A tiny keycap with ``key`` followed by ``label`` text: hint lines like "[Esc] back"."""
    kw = max(size + 6, fonts.measure(key, size - 4, "ui")[0] + 14)
    kh = size + 6
    lw = fonts.measure(label, size, "ui")[0]
    total = pygame.Rect(0, 0, kw + 8 + lw, kh)
    setattr(total, anchor, pos)
    keycap(surf, pygame.Rect(total.x, total.y, kw, kh), C.shade(C.CREAM, 0.92), key, C.INK, depth=4, size=size - 4,
           radius=4, border=2)
    fonts.draw(surf, label, (total.x + kw + 8, total.centery), size, color, "ui", "midleft")
    return total


def hint_row(surf, pos, items, size=20, gap=22, color=C.HINT, anchor="midbottom") -> pygame.Rect:
    """A row of key hints: ``items`` = [("↑↓", "elegir"), ("Enter", "abrir")]."""
    widths = []
    for key, label in items:
        kw = max(size + 6, fonts.measure(key, size - 4, "ui")[0] + 14)
        widths.append(kw + 8 + fonts.measure(label, size, "ui")[0])
    total = pygame.Rect(0, 0, sum(widths) + gap * (len(items) - 1), size + 6)
    setattr(total, anchor, pos)
    x = total.x
    for (key, label), w in zip(items, widths):
        key_hint(surf, (x, total.y), key, label, size, color)
        x += w + gap
    return total
