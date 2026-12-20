"""The full list of switches (real keyboard recordings), opened with Enter on "Switches".

Like the terminal ``KeyboardSetupScreen``: moving the selection applies the switch and plays it,
typing tries it, Enter keeps it, Esc goes back to the one you had (marked "✓ current").
Packs are grouped by kind in the catalogue's order (linear, tactile, clicky, Topre, ...),
your own Mechvibes packs last. A cut-away drawing of the selected switch sits on a pedestal:
housing, stem colour and mechanism per kind, and its stem goes down when you type.

    ↑ ↓ PgUp PgDn Home End   listen          mouse: click a row (again = keep), wheel scrolls
    Enter / Esc              keep / cancel   mouse: the two keycaps under the drawing, right click = cancel
"""

from __future__ import annotations

import math
import os

import pygame

from keycap_gambit import keysound as KS

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save, layout_of
from ..ui.particles import Particles
from ..ui.tween import Spring, clamp
from ..ui.widgets import Button
from .base import Scene
from .workshop import NAV_CODES, Demo, apply_sound, draw_hints, draw_tape, hint_items, kind_name, pack_label, prefs

# stem colours, the way switch people recognise them
KIND_COLORS = {
    "linear": C.SIGNAL, "tactile": (176, 112, 52), "clicky": C.COBALT, "topre": (150, 132, 186),
    "buckling": (226, 214, 186), "alps": C.TANGERINE, "typewriter": (70, 64, 80), "scissor": (196, 200, 210),
    "membrane": (110, 100, 132), "": C.SMOKE,
}
MX_KINDS = ("linear", "tactile", "clicky", "")
METAL = (196, 192, 204)


# ====================================================================== the drawing
_TMP: dict = {}


def _layer(size: tuple) -> pygame.Surface:
    """A reusable transparent layer for translucent plastic (never blit set_alpha on the canvas)."""
    s = _TMP.get(size)
    if s is None:
        if len(_TMP) > 8:
            _TMP.clear()
        s = _TMP[size] = pygame.Surface(size, pygame.SRCALPHA)
    s.fill((0, 0, 0, 0))
    return s


def _spring(surf, x, top, bottom, width, coils, color, bow=0.0, lw=2) -> None:
    """A coil spring seen from the front: a zig-zag between ``top`` and ``bottom``."""
    if bottom <= top:
        return
    pts = []
    n = coils * 2
    for i in range(n + 1):
        k = i / n
        y = top + (bottom - top) * k
        dx = (width / 2) * (1 if i % 2 else -1)
        if i in (0, n):
            dx = 0
        bx = math.sin(math.pi * k) * bow
        pts.append((x + dx + bx, y))
    pygame.draw.lines(surf, C.INK, False, [(p[0] + 1, p[1] + 1) for p in pts], lw + 2)
    pygame.draw.lines(surf, color, False, pts, lw)


def _poly(surf, color, pts, outline=True, width=2) -> None:
    pygame.draw.polygon(surf, color, pts)
    if outline:
        pygame.draw.polygon(surf, C.INK, pts, width)


def _translucent(surf, color, alpha, polys, box) -> None:
    """Fill polygons with see-through plastic, then ink their outlines."""
    lay = _layer(box.size)
    for pts in polys:
        pygame.draw.polygon(lay, (*color, alpha), [(x - box.x, y - box.y) for x, y in pts])
    surf.blit(lay, box.topleft)
    for pts in polys:
        pygame.draw.polygon(surf, C.INK, pts, 2)


def draw_switch(surf, center, s: float, kind: str, press: float = 0.0, time: float = 0.0,
                user: bool = False) -> None:
    """A cut-away switch of ``kind`` about ``s`` px wide, centred on its housing seam."""
    press = clamp(press)
    kind = kind or ""
    cx, cy = int(center[0]), int(center[1])
    u = s / 100.0
    col = KIND_COLORS.get(kind, C.SMOKE)
    box = pygame.Rect(int(cx - 80 * u), int(cy - 110 * u), int(160 * u), int(190 * u))
    if kind in ("topre", "membrane"):
        _dome(surf, cx, cy, u, col, press, kind, box)
    elif kind == "buckling":
        _buckling(surf, cx, cy, u, col, press, box)
    elif kind == "scissor":
        _scissor(surf, cx, cy, u, col, press)
    elif kind == "typewriter":
        _typewriter(surf, cx, cy, u, press)
    else:
        _mx(surf, cx, cy, u, col, press, kind, box, alps=kind == "alps")
    if user:
        fonts.draw(surf, "♥", (cx + 44 * u, cy - 52 * u), int(22 * u), C.SIGNAL, "ui", "center")


def _mx(surf, cx, cy, u, col, press, kind, box, alps=False) -> None:
    travel = 18 * u * press
    bot_b = cy + 40 * u
    # pins and centre post, then the shadow of the body
    for px in (-24, 17):
        pygame.draw.rect(surf, C.INK, (cx + px * u - 1, bot_b - 2, 5 * u + 2, 15 * u + 2))
        pygame.draw.rect(surf, C.BRASS, (cx + px * u, bot_b - 2, 5 * u, 14 * u))
    pygame.draw.rect(surf, C.INK, (cx - 7 * u, bot_b - 2, 14 * u, 10 * u), 0, 2)
    if alps:
        top_poly = [(cx - 44 * u, cy - 30 * u), (cx + 44 * u, cy - 30 * u), (cx + 48 * u, cy), (cx - 48 * u, cy)]
        bot_poly = [(cx - 50 * u, cy), (cx + 50 * u, cy), (cx + 50 * u, bot_b), (cx - 50 * u, bot_b)]
    else:
        top_poly = [(cx - 39 * u, cy - 34 * u), (cx + 39 * u, cy - 34 * u), (cx + 50 * u, cy), (cx - 50 * u, cy)]
        bot_poly = [(cx - 50 * u, cy), (cx + 50 * u, cy), (cx + 44 * u, bot_b), (cx - 44 * u, bot_b)]
    sh = max(3, int(5 * u))
    pygame.draw.polygon(surf, C.INK, [(x + sh, y + sh) for x, y in top_poly + bot_poly[1:3] + bot_poly[3:]])
    pygame.draw.polygon(surf, C.INK, [(x + sh, y + sh) for x, y in bot_poly])
    # spring (under the stem), contact leaf
    stem_bottom = cy + 6 * u + travel
    _spring(surf, cx, stem_bottom, bot_b - 5 * u, 24 * u, 6, METAL, lw=max(1, int(2 * u)))
    leaf_x = cx + 30 * u
    pygame.draw.lines(surf, C.BRASS, False, [(leaf_x, bot_b - 4 * u), (leaf_x, cy - 6 * u),
                                              (leaf_x - 5 * u, cy - 14 * u)], max(2, int(3 * u)))
    # the stem: slider body + the cross mount on top
    dark = C.shade(col, 0.72)
    top_y = cy - 34 * u if not alps else cy - 30 * u
    if alps:
        slider = pygame.Rect(cx - 15 * u, top_y - 24 * u + travel, 30 * u, 54 * u)
        _poly(surf, col, [slider.topleft, slider.topright, slider.bottomright, slider.bottomleft])
        pygame.draw.line(surf, C.shade(col, 1.25), (slider.x + 4, slider.y + 4), (slider.right - 5, slider.y + 4), 2)
    else:
        body = pygame.Rect(cx - 21 * u, top_y + 2 * u + travel, 42 * u, 36 * u)
        _poly(surf, dark, [body.topleft, body.topright, body.bottomright, body.bottomleft])
        mount = pygame.Rect(cx - 16 * u, top_y - 22 * u + travel, 32 * u, 26 * u)
        _poly(surf, col, [mount.topleft, mount.topright, mount.bottomright, mount.bottomleft])
        arm = pygame.Rect(cx - 5 * u, mount.y, 10 * u, mount.h)
        pygame.draw.rect(surf, C.shade(col, 1.22), arm)
        pygame.draw.rect(surf, C.INK, arm, 1)
        pygame.draw.line(surf, C.shade(col, 1.35), (mount.x + 3, mount.y + 3), (mount.right - 4, mount.y + 3), 2)
        if kind == "tactile":       # the bump on the leg
            by = body.y + 12 * u
            _poly(surf, dark, [(body.right, by), (body.right + 7 * u, by + 7 * u), (body.right, by + 14 * u)])
        if kind == "clicky":        # the white click jacket
            jy = body.bottom - 10 * u - travel * 0.4
            jacket = pygame.Rect(body.x - 4 * u, jy, body.w + 8 * u, 10 * u)
            _poly(surf, C.CREAM, [jacket.topleft, jacket.topright, jacket.bottomright, jacket.bottomleft])
    # housings: smoky clear top, dark nylon bottom
    _translucent(surf, C.mix(C.INK, C.PLUM, 0.55), 225, [bot_poly], box)
    _translucent(surf, C.mix(C.SMOKE, C.CREAM, 0.45), 110, [top_poly], box)
    pygame.draw.line(surf, C.mix(C.CREAM, (255, 255, 255), 0.4), (top_poly[0][0] + 4, top_poly[0][1] + 4),
                     (top_poly[3][0] + 8, top_poly[3][1] - 4), 2)
    pygame.draw.line(surf, C.INK, (cx - 52 * u, cy), (cx + 52 * u, cy), max(2, int(3 * u)))


def _dome(surf, cx, cy, u, col, press, kind, box) -> None:
    travel = 16 * u * press
    base_y = cy + 32 * u
    pcb = pygame.Rect(cx - 58 * u, base_y, 116 * u, 10 * u)
    D.hard_shadow(surf, pcb, max(3, int(5 * u)), 2)
    pygame.draw.rect(surf, (46, 92, 70), pcb, 0, 2)
    pygame.draw.rect(surf, C.INK, pcb, 2, 2)
    for i in range(5):
        pygame.draw.circle(surf, C.BRASS, (int(pcb.x + 12 * u + i * 23 * u), int(pcb.centery)), max(1, int(2 * u)))
    # rubber dome: buckles outwards as it collapses
    top = cy - 6 * u + travel
    bulge = 8 * u * press
    dome = [(cx - 40 * u, base_y), (cx - 30 * u - bulge, (top + base_y) / 2), (cx - 16 * u, top),
            (cx + 16 * u, top), (cx + 30 * u + bulge, (top + base_y) / 2), (cx + 40 * u, base_y)]
    rubber = (62, 56, 74) if kind == "topre" else (40, 36, 50)
    _poly(surf, rubber, dome)
    pygame.draw.line(surf, C.shade(rubber, 1.4), (cx - 14 * u, top + 3), (cx + 6 * u, top + 3), 2)
    if kind == "topre":        # the conical spring inside the dome
        pts = []
        n = 8
        for i in range(n + 1):
            k = i / n
            y = top + 4 * u + (base_y - top - 6 * u) * k
            w = (8 + 22 * k) * u
            pts.append((cx + (w if i % 2 else -w), y))
        pygame.draw.lines(surf, METAL, False, pts, max(1, int(2 * u)))
    # slider with a cross mount
    slider = pygame.Rect(cx - 17 * u, top - 46 * u, 34 * u, 48 * u)
    _poly(surf, col, [slider.topleft, slider.topright, slider.bottomright, slider.bottomleft])
    pygame.draw.rect(surf, C.shade(col, 1.2), (cx - 5 * u, slider.y, 10 * u, 18 * u))
    pygame.draw.line(surf, C.shade(col, 1.35), (slider.x + 3, slider.y + 3), (slider.right - 4, slider.y + 3), 2)
    if kind == "topre":        # the clear housing around it all
        hb = [(cx - 46 * u, cy - 40 * u), (cx + 46 * u, cy - 40 * u), (cx + 52 * u, base_y), (cx - 52 * u, base_y)]
        _translucent(surf, C.mix(C.SMOKE, C.CREAM, 0.45), 90, [hb], box)


def _buckling(surf, cx, cy, u, col, press, box) -> None:
    travel = 22 * u * press
    base_y = cy + 46 * u
    plate = pygame.Rect(cx - 56 * u, base_y, 112 * u, 9 * u)
    D.hard_shadow(surf, plate, max(3, int(5 * u)), 2)
    pygame.draw.rect(surf, METAL, plate, 0, 2)
    pygame.draw.rect(surf, C.INK, plate, 2, 2)
    # the hammer at the bottom tips over when the spring buckles
    ang = math.radians(-8 - 28 * press)
    hx, hy = cx, base_y - 4 * u
    tip = (hx + math.cos(ang) * 26 * u, hy + math.sin(ang) * 26 * u)
    pygame.draw.line(surf, C.INK, (hx, hy), tip, max(4, int(7 * u)))
    pygame.draw.line(surf, (90, 86, 100), (hx, hy), tip, max(2, int(4 * u)))
    pygame.draw.circle(surf, C.INK, (int(hx), int(hy)), max(3, int(5 * u)))
    # barrel + the famous spring, bowing sideways as you press
    barrel = [(cx - 20 * u, cy - 44 * u), (cx + 20 * u, cy - 44 * u), (cx + 20 * u, base_y - 2), (cx - 20 * u, base_y - 2)]
    _spring(surf, cx, cy - 36 * u + travel, base_y - 8 * u, 22 * u, 9, METAL, bow=16 * u * press,
            lw=max(1, int(2 * u)))
    _translucent(surf, C.mix(C.SMOKE, C.CREAM, 0.5), 85, [barrel], box)
    cap = pygame.Rect(cx - 38 * u, cy - 84 * u + travel, 76 * u, 46 * u)
    D.keycap(surf, cap, col, "M", C.INK, depth=max(5, int(10 * u)), size=int(22 * u), kind="title", shadow=3)


def _scissor(surf, cx, cy, u, col, press) -> None:
    base_y = cy + 30 * u
    plate = pygame.Rect(cx - 58 * u, base_y, 116 * u, 9 * u)
    D.hard_shadow(surf, plate, max(3, int(5 * u)), 2)
    pygame.draw.rect(surf, (52, 50, 60), plate, 0, 2)
    pygame.draw.rect(surf, C.INK, plate, 2, 2)
    top = cy - 8 * u + 18 * u * press
    lw = max(3, int(5 * u))
    for a, b in (((cx - 36 * u, base_y), (cx + 36 * u, top)), ((cx + 36 * u, base_y), (cx - 36 * u, top))):
        pygame.draw.line(surf, C.INK, a, b, lw + 3)
        pygame.draw.line(surf, col, a, b, lw)
    pygame.draw.circle(surf, C.INK, (int(cx), int((top + base_y) / 2)), max(3, int(4 * u)))
    small = [(cx - 12 * u, base_y), (cx - 8 * u, base_y - 9 * u), (cx + 8 * u, base_y - 9 * u), (cx + 12 * u, base_y)]
    _poly(surf, (40, 36, 50), small)
    cap = pygame.Rect(cx - 52 * u, top - 16 * u, 104 * u, 18 * u)
    D.hard_shadow(surf, cap, 3, 3)
    pygame.draw.rect(surf, (32, 32, 36), cap, 0, 3)
    pygame.draw.line(surf, (80, 80, 88), (cap.x + 4, cap.y + 3), (cap.right - 5, cap.y + 3), 2)
    pygame.draw.rect(surf, C.INK, cap, 2, 3)
    fonts.draw(surf, "a", (cap.centerx, cap.centery), int(16 * u), (230, 230, 234), "ui", "center")


def _typewriter(surf, cx, cy, u, press) -> None:
    base_y = cy + 46 * u
    frame = pygame.Rect(cx - 58 * u, base_y, 116 * u, 12 * u)
    D.hard_shadow(surf, frame, max(3, int(5 * u)), 2)
    pygame.draw.rect(surf, (40, 38, 46), frame, 0, 3)
    pygame.draw.rect(surf, C.INK, frame, 2, 3)
    pivot = (cx + 44 * u, base_y - 4 * u)
    key = (cx - 14 * u, cy - 40 * u + 24 * u * press)
    pygame.draw.line(surf, C.INK, pivot, (key[0], key[1] + 14 * u), max(5, int(8 * u)))
    pygame.draw.line(surf, METAL, pivot, (key[0], key[1] + 14 * u), max(2, int(4 * u)))
    pygame.draw.circle(surf, C.INK, (int(pivot[0]), int(pivot[1])), max(4, int(6 * u)))
    pygame.draw.circle(surf, METAL, (int(pivot[0]), int(pivot[1])), max(2, int(3 * u)))
    stem = pygame.Rect(key[0] - 4 * u, key[1], 8 * u, 16 * u)
    pygame.draw.rect(surf, C.INK, stem.inflate(4, 0))
    pygame.draw.rect(surf, METAL, stem)
    ring = pygame.Rect(0, 0, 64 * u, 34 * u)
    ring.center = (key[0], key[1])
    pygame.draw.ellipse(surf, C.INK, ring.move(4, 4))
    pygame.draw.ellipse(surf, METAL, ring)
    pygame.draw.ellipse(surf, C.INK, ring, 2)
    inner = ring.inflate(-12 * u, -10 * u)
    pygame.draw.ellipse(surf, C.CREAM, inner)
    pygame.draw.ellipse(surf, C.INK, inner, 2)
    fonts.draw(surf, "G", inner.center, int(18 * u), C.INK, "title", "center")


def stem_icon(surf, rect, kind: str) -> pygame.Rect:
    """A small keycap in the kind's colour with its stem seen from above (list rows)."""
    col = KIND_COLORS.get(kind or "", C.SMOKE)
    fr = D.keycap(surf, rect, col, None, depth=5, radius=4)
    c = fr.center
    k = min(fr.w, fr.h)
    ink = C.INK if C.luma(col) > 0.5 else C.CREAM
    w = max(2, k // 7)
    if kind in MX_KINDS:
        pygame.draw.rect(surf, ink, (c[0] - k * 0.32, c[1] - w / 2, k * 0.64, w))
        pygame.draw.rect(surf, ink, (c[0] - w / 2, c[1] - k * 0.32, w, k * 0.64))
    elif kind == "alps":
        pygame.draw.rect(surf, ink, (c[0] - k * 0.26, c[1] - k * 0.16, k * 0.52, k * 0.32), w)
    elif kind == "scissor":
        pygame.draw.line(surf, ink, (c[0] - k * 0.3, c[1] - k * 0.22), (c[0] + k * 0.3, c[1] + k * 0.22), w)
        pygame.draw.line(surf, ink, (c[0] - k * 0.3, c[1] + k * 0.22), (c[0] + k * 0.3, c[1] - k * 0.22), w)
    elif kind == "buckling":
        pts = [(c[0] - k * 0.3 + i * k * 0.1, c[1] + (k * 0.18 if i % 2 else -k * 0.18)) for i in range(7)]
        pygame.draw.lines(surf, ink, False, pts, max(2, w - 1))
    else:
        pygame.draw.circle(surf, ink, c, int(k * 0.28), w)
    return fr


# ====================================================================== the scene
LIST_RECT = pygame.Rect(40, 84, 618, 596)
STAGE_RECT = pygame.Rect(690, 84, 550, 312)
TAPE_RECT = pygame.Rect(690, 410, 550, 38)
KB_RECT = pygame.Rect(690, 462, 550, 210)
HEAD_H, ROW_H, GAP = 32, 42, 5


class SwitchListScene(Scene):
    palette = "workshop"
    music = None
    key_sounds = False

    def __init__(self, app, back=None):
        super().__init__(app)
        self.back = back
        self.packs = KS.catalogue(refresh=True)
        p = prefs(app)
        self.original = p.get("sound")
        cur = KS.info(self.original)
        self.original_id = cur.id if cur else None
        self.pi = next((n for n, i in enumerate(self.packs) if cur and i.id == cur.id), 0)
        self.entries = []
        self._build_entries()
        self.scroll = Spring(0.0, 260, 26)
        self.free_scroll = False
        self.scroll.snap(self._target_scroll())
        self.hover = None
        self.demo = Demo(app)
        self.stem = Spring(0.0, 900, 26)
        self.drop = Spring(0.0, 330, 15)
        self.held = 0
        self.typed = ""
        self.typed_age = 0.0
        self.fx = Particles(200)
        self.layout = layout_of(app.save)
        self.kb = KeyboardView(design_from_save(app.save, self.layout), KB_RECT, frow=False, art=False, shadow=6)
        items = hint_items(t("sw.hint"))
        keep = items[1] if len(items) > 1 else ("Enter", "OK")
        cancel = items[2] if len(items) > 2 else ("Esc", "")
        bx = STAGE_RECT.x + 268
        bw = STAGE_RECT.right - 20 - bx
        self.b_keep = Button(pygame.Rect(bx, STAGE_RECT.bottom - 112, bw, 42),
                             f"{keep[0]} · {keep[1]}", "keep", face=C.BRASS, hot_face=C.shade(C.BRASS, 1.1),
                             size=22, shadow=4, audio=None)
        self.b_cancel = Button(pygame.Rect(bx, STAGE_RECT.bottom - 62, bw, 42),
                               f"{cancel[0]} · {cancel[1]}", "cancel", face=C.shade(C.CREAM, 0.88),
                               hot_face=C.CREAM, size=22, shadow=4, audio=None)
        self.done = False

    # ------------------------------------------------------------------ list model
    def _build_entries(self) -> None:
        self.entries = []
        last = None
        y = 0
        for n, i in enumerate(self.packs):
            group = kind_name(i)
            if group != last:
                self.entries.append(("head", group, y))
                y += HEAD_H + GAP
                last = group
            self.entries.append(("pack", n, y))
            y += ROW_H + GAP
        self.total_h = y

    def _pack_y(self, n: int) -> int:
        for e in self.entries:
            if e[0] == "pack" and e[1] == n:
                return e[2]
        return 0

    @property
    def view(self) -> pygame.Rect:
        return pygame.Rect(LIST_RECT.x + 12, LIST_RECT.y + 12, LIST_RECT.w - 30, LIST_RECT.h - 58)

    def _max_scroll(self) -> float:
        return max(0.0, self.total_h - self.view.h)

    def _target_scroll(self) -> float:
        y = self._pack_y(self.pi)
        return clamp(y + ROW_H / 2 - self.view.h / 2, 0.0, self._max_scroll())

    def entry_at(self, pos):
        v = self.view
        if not v.collidepoint(pos):
            return None
        yy = pos[1] - v.y + self.scroll.value
        for e in self.entries:
            if e[0] == "pack" and e[2] <= yy < e[2] + ROW_H:
                return e[1]
        return None

    # ------------------------------------------------------------------ actions
    def select(self, n: int) -> None:
        if not self.packs:
            return
        n %= len(self.packs)
        if n == self.pi:
            return
        self.pi = n
        p = prefs(self.app)
        p["sound"] = self.packs[n].id
        apply_sound(self.app)
        self.demo.ask()
        self.free_scroll = False
        self.drop.value = -1.0
        self.drop.velocity = 0.0
        self.app.audio.play("select", 0.6)

    def leave_list(self, keep: bool) -> None:
        if self.done:
            return
        self.done = True
        app = self.app
        p = prefs(app)
        if not keep:
            p["sound"] = self.original
        apply_sound(app)
        app.save.write()
        app.audio.play("confirm" if keep else "back")
        if keep and self.packs:
            app.toast(tg("sw.kept", name=pack_label(self.packs[self.pi])), "good", 2.4)
        if self.back is not None:
            app.goto(self.back(app), "keys")
        else:
            from .workshop import WorkshopScene
            app.goto(WorkshopScene(app, "sound"), "keys")

    def press_char(self, ch: str) -> None:
        self.typed = (self.typed + ch)[-80:]
        self.typed_age = 0.0
        if ch.strip():
            code = code_for(ch, self.layout)
            r = self.kb.key_rect(code)
            if r is not None:
                self.fx.burst(r.midtop, 1, "letter", letters=ch.upper(), colors=[C.CREAM], speed=(30, 60),
                              angle=(-100, -80), gravity=-260, life=(0.45, 0.6), size=(18, 22), spin=(-60, 60),
                              drag=2.0)

    # ------------------------------------------------------------------ lifecycle
    def enter(self) -> None:
        apply_sound(self.app)

    def leave(self) -> None:
        self.kb.release_all()

    # ------------------------------------------------------------------ input
    def on_key(self, key, mods):
        if self.done:
            return
        if key == "ESC":
            self.leave_list(False)
        elif key == "ENTER":
            self.leave_list(True)
        elif key in ("UP", "DOWN"):
            self.select(self.pi + (-1 if key == "UP" else 1))
        elif key in ("PGUP", "PGDN"):
            self.select(self.pi + (-8 if key == "PGUP" else 8))
        elif key == "HOME":
            self.select(0)
        elif key == "END":
            self.select(len(self.packs) - 1)
        elif key == "BACKSPACE":
            self.typed = self.typed[:-1]
            self.typed_age = 0.0

    def on_text(self, ch):
        if not self.done:
            self.press_char(ch)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.kb.press(code)
            if code not in NAV_CODES and code not in ("Enter", "Escape"):
                self.app.audio.keys.down(code)
                self.stem.value = max(self.stem.value, 0.7)
                self.stem.target = 1.0
                self.held += 1
        else:
            self.kb.release(code)
            if code not in NAV_CODES and code not in ("Enter", "Escape"):
                self.held = max(0, self.held - 1)
                if not self.held:
                    self.stem.target = 0.0

    def on_mouse(self, kind, pos, button):
        if self.done:
            return
        for b in (self.b_keep, self.b_cancel):
            act = b.handle_mouse(kind, pos, button)
            if act:
                self.leave_list(act == "keep")
                return
        if kind == "wheel":
            if LIST_RECT.collidepoint(pos):
                self.free_scroll = True
                self.scroll.target = clamp(self.scroll.target - button * (ROW_H + GAP) * 2, 0, self._max_scroll())
            return
        n = self.entry_at(pos)
        if kind == "move":
            self.hover = n
        elif kind == "down" and button == 1:
            if n is not None:
                if n == self.pi:
                    self.leave_list(True)
                else:
                    self.select(n)
            elif STAGE_RECT.collidepoint(pos):
                self.stem.value, self.stem.target = 1.0, 0.0
                self.app.audio.keys.press("f")
        elif kind == "down" and button == 3:
            self.leave_list(False)

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        self.kb.update(dt)
        self.stem.update(dt)
        self.drop.update(dt)
        self.fx.update(dt)
        self.b_keep.update(dt)
        self.b_cancel.update(dt)
        self.typed_age += dt
        if self.demo.update(dt):
            self.stem.value, self.stem.target = 1.0, 0.0
            self.kb.tap("KeyF")
        if not self.free_scroll:
            self.scroll.target = self._target_scroll()
        self.scroll.update(dt)

    def draw(self, surf):
        r = fonts.draw(surf, t("sw.title"), (44, 16), 40, C.BRASS, "title", shadow=C.INK, shadow_offset=(0, 4))
        D.scribble_underline(surf, r.x + 2, r.right - 4, r.bottom + 2, C.TANGERINE, seed=9)
        fonts.draw(surf, tg("sw.count", n=len(self.packs)), (r.right + 20, r.centery + 6), 24, C.SMOKE, "ui",
                   "midleft")
        self._draw_list(surf)
        self._draw_stage(surf)
        draw_tape(surf, TAPE_RECT, self.typed, t("sd.try"), self.typed_age)
        self.kb.draw(surf)
        self.fx.draw(surf)
        draw_hints(surf, (C.W // 2, C.H - 5), t("sw.hint"), size=19)

    def _draw_list(self, surf):
        D.panel(surf, LIST_RECT, fill=C.LACQUER, shadow=6)
        v = self.view
        old = surf.get_clip()
        surf.set_clip(v.inflate(10, 6))
        s = self.scroll.value
        for e in self.entries:
            y = v.y + e[2] - int(s)
            if y > v.bottom + 4 or y + ROW_H < v.y - 4:
                continue
            if e[0] == "head":
                img = fonts.text(e[1].upper(), 17, C.TANGERINE, "title")
                surf.blit(img, (v.x + 6, y + (HEAD_H - img.get_height()) // 2 + 2))
                D.dashed_line(surf, C.shade(C.TANGERINE, 0.5), (v.x + 18 + img.get_width(), y + HEAD_H // 2 + 2),
                              (v.right - 8, y + HEAD_H // 2 + 2), 6, 5, 2)
                continue
            n = e[1]
            info = self.packs[n]
            sel = n == self.pi
            row = pygame.Rect(v.x, y, v.w - 6, ROW_H)
            mine = info.id == self.original_id
            if sel:
                face = D.keycap(surf, row.move(8, -2), C.BRASS, None, depth=6, shadow=4, radius=6)
                ink, sub = C.INK, C.shade(C.PLUM, 1.1)
            else:
                if n == self.hover:
                    D.rrect(surf, C.PLUM, row, 6)
                face = row.inflate(-4, -6)
                ink, sub = (C.BRASS if mine else C.CREAM), C.SMOKE
            ic = pygame.Rect(face.x + 6, face.centery - 15, 30, 30)
            stem_icon(surf, ic, info.kind)
            x = ic.right + 12
            tag_w = 0
            if mine:
                tag = f"✓ {t('sw.current')}"
                tw = fonts.measure(tag, 18, "ui")[0] + 16
                tr = pygame.Rect(face.right - tw - 8, face.centery - 12, tw, 24)
                D.rrect(surf, C.MINT, tr, 4)
                D.rrect(surf, C.INK, tr, 4, 2)
                fonts.draw_cap(surf, tag, tr.centerx, tr.centery, 18, C.INK, "ui", "center")
                tag_w = tw + 12
            src = info.source if info.source != "user" else ""
            sw_ = fonts.measure(src, 18, "ui")[0] if src else 0
            if src:
                fonts.draw_cap(surf, src, face.right - tag_w - 10, face.centery, 18, sub, "ui", "right")
            maxw = face.right - tag_w - sw_ - 24 - x
            name = info.name
            nw = fonts.draw_cap(surf, fonts.clip(name, 25, maxw, "ui"), x, face.centery, 25, ink, "ui").w
            if info.detail and nw + 20 < maxw:
                fonts.draw_cap(surf, fonts.clip("· " + info.detail, 20, maxw - nw - 8, "ui"), x + nw + 8,
                               face.centery + 1, 20, sub, "ui")
        surf.set_clip(old)
        # scroll bar
        ms = self._max_scroll()
        if ms > 0:
            bar = pygame.Rect(LIST_RECT.right - 14, v.y, 6, v.h)
            D.rrect(surf, C.INK, bar, 3)
            h = max(30, int(bar.h * v.h / (v.h + ms)))
            yy = bar.y + int((bar.h - h) * clamp(self.scroll.value / ms))
            D.rrect(surf, C.BRASS, (bar.x, yy, bar.w, h), 3)
        # where your own packs go
        path = KS.user_dirs()[0]
        home = os.path.expanduser("~")
        if path.startswith(home):
            path = "~" + path[len(home):]
        avail = LIST_RECT.w - 28
        line = t("sd.add", path=path)
        tail = path
        while len(tail) > 4 and fonts.measure(line, 17, "ui")[0] > avail:
            tail = tail[1:]
            line = t("sd.add", path="…" + tail)
        fonts.draw(surf, fonts.clip(line, 17, avail, "ui"), (LIST_RECT.x + 14, LIST_RECT.bottom - 12), 17,
                   C.SMOKE, "ui", "bottomleft")

    def _draw_stage(self, surf):
        st = STAGE_RECT
        D.panel(surf, st, fill=C.CREAM, shadow=6, radius=6)
        ped = pygame.Rect(st.x + 18, st.y + 18, 230, st.h - 36)
        D.rrect(surf, C.shade(C.CREAM, 0.9), ped, 6)
        D.hatch(surf, ped.inflate(-8, -8), C.shade(C.CREAM, 0.83), 7, 1)
        D.rrect(surf, C.shade(C.CREAM, 0.7), ped, 6, 2)
        if not self.packs:
            fonts.draw(surf, "—", st.center, 40, C.INK, "title", "center")
            return
        info = self.packs[self.pi]
        dy = int(self.drop.value * 150)
        old = surf.get_clip()
        surf.set_clip(ped.inflate(-4, -4))
        draw_switch(surf, (ped.centerx, ped.centery + 8 + dy), 150, info.kind, self.stem.value, self.age,
                    user=info.source == "user")
        surf.set_clip(old)
        x = ped.right + 20
        w = st.right - x - 20
        name = info.name.upper()
        fs = fonts.fit_size(name, 30, w, "title", 16)
        lines = fonts.wrap(name, fs, w, "title")[:2]
        y = st.y + 20
        for ln in lines:
            fonts.draw(surf, ln, (x, y), fs, C.INK, "title")
            y += fs + 8
        D.scribble_underline(surf, x, x + min(w, fonts.measure(lines[-1], fs, "title")[0]), y, C.TANGERINE,
                             seed=self.pi)
        y += 12
        if info.detail:
            fonts.draw(surf, fonts.clip(info.detail, 22, w, "ui"), (x, y), 22, C.shade(C.PLUM, 1.2), "ui")
            y += 26
        tag = kind_name(info)
        kc = KIND_COLORS.get(info.kind or "", C.SMOKE)
        tr = pygame.Rect(x, y + 2, fonts.measure(tag, 20, "ui")[0] + 22, 28)
        D.rrect(surf, kc, tr, 4)
        D.rrect(surf, C.INK, tr, 4, 2)
        fonts.draw_cap(surf, tag, tr.centerx, tr.centery, 20, C.INK if C.luma(kc) > 0.55 else C.CREAM, "ui", "center")
        y = tr.bottom + 10
        keys = self.app.audio.keys
        if keys.error:
            line = t("sd.error", err=t("sd.ffmpeg") if keys.error == "ffmpeg" else keys.error)
        elif info.source == "user":
            line = t("sd.user_d", path=os.path.basename(info.path))
        else:
            lic = KS.SOURCES.get(info.source, ("", ""))[0]
            by = t("sd.by", who=info.author) if info.author and info.author != info.source else ""
            line = t("sd.pack_d", source=info.source, license=lic) + by
        for ln in fonts.wrap(line, 20, w)[:2]:
            fonts.draw(surf, ln, (x, y), 20, C.shade(C.PLUM, 1.25), "ui")
            y += 21
        if not keys.ready and not keys.error and self.app.audio.active:
            fonts.draw(surf, t("sd.loading"), (x, self.b_keep.rect.y - 8), 19, C.OXBLOOD, "ui", "bottomleft")
        self.b_keep.draw(surf)
        self.b_cancel.draw(surf)


def open_switches(app, back=None) -> None:
    app.goto(SwitchListScene(app, back), "keys")


DEBUG_SCENES = {"switches": lambda app: SwitchListScene(app)}
