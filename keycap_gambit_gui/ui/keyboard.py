"""KeyboardView: any ``kbdesign.Design`` (60 % ... full size, laptops, famous boards, every theme,
layout and pixel drawing) drawn as chunky 3D keycaps on a case, fitted to any rect.

    from keycap_gambit_gui.ui.keyboard import KeyboardView, design_from_save, code_for
    kb = KeyboardView(design_from_save(app.save), pygame.Rect(140, 380, 1000, 320))
    kb.set_targets(["KeyF"])                    # next key to press: tangerine + pulsing ring
    kb.press("KeyF"); kb.release("KeyF")        # real key down / up (App.on_key_event codes)
    kb.tap(code_for("ñ", layout))               # a typed char: down, then up by itself
    kb.tap("KeyQ", wrong=True)                  # signal red + shake
    kb.flash("Space", C.MINT, 0.4)
    kb.set_colors({"KeyE": ("#d70000", "#ffffff")})   # switch / finger colours (hex or rgb)
    kb.dim = 0.6                                # fade towards ink (inactive)
    kb.update(dt); kb.draw(surf)
    kb.key_rect("KeyA"), kb.code_at(mouse_pos), kb.rect, kb.unit

The static board is rendered once into a cache; only animated keys are redrawn per frame.
Codes are ``KeyboardEvent.code`` names, the same ones the App reports in ``on_key_event``.
"""

from __future__ import annotations

import math

import pygame

from keycap_gambit import kbdesign as KD
from keycap_gambit import keysound as KS

from .. import config as C
from . import fonts
from .tween import Spring

TARGET = C.TANGERINE
WRONG = C.SIGNAL
PRESS_FLASH = (255, 252, 240)


# ------------------------------------------------------------------ helpers for scenes
def layout_of(save):
    """The typing layout chosen in the save (like ``practice.layout_of``)."""
    from keycap_gambit import trainer as TR
    from keycap_gambit.i18n import get_lang
    lid = save["practice"].get("layout") or TR.default_layout(get_lang())
    return TR.LAYOUTS.get(lid, TR.LAYOUTS["us"])


def design_from_save(save, layout=None) -> KD.Design:
    """The player's keyboard (My keyboard settings), like ``workshop.design_of``."""
    return KD.design_for(save["practice"], layout or layout_of(save))


def code_for(ch: str, layout=None) -> str:
    """Physical key code that types ``ch`` on ``layout`` (its last stroke)."""
    return KS.code_for(ch, layout)


def switch_colors(switches: dict, layout=None, dim: bool = False) -> dict:
    """{code: (cap, legend)} for a run's switches ({char: switch id}), like ``workshop.game_colors``."""
    from keycap_gambit import content as KC
    out = {}
    for ch, sid in switches.items():
        sw = KC.SWITCH_BY_ID.get(sid)
        rgb = KD.SWITCH_RGB.get(sw.color) if sw else None
        code = KS.code_for(ch, layout)
        if code and rgb:
            out[code] = ("#3a3a3a", rgb[0]) if dim else rgb
    return out


def finger_colors(layout) -> dict:
    return KD.finger_colors(layout)


def _rgb(c) -> tuple:
    if isinstance(c, str):
        return C.hex_rgb(c)
    return tuple(c[:3])


def _cap_shades(cap: tuple) -> tuple:
    """(face, skirt, highlight) for a keycap colour: dark caps get a lit face so depth reads."""
    lum = C.luma(cap)
    if lum < 0.22:
        face = C.mix(cap, (255, 255, 255), 0.09)
        return face, C.shade(cap, 0.85), C.mix(face, (255, 255, 255), 0.16)
    face = cap
    skirt = C.shade(cap, 0.66 if lum > 0.5 else 0.6)
    hl = C.mix(cap, (255, 255, 255), 0.35 if lum < 0.8 else 0.6)
    return face, skirt, hl


class _Geo:
    __slots__ = ("code", "codes", "kind", "label", "fp", "shape", "a", "b", "row")


class KeyboardView:
    def __init__(self, design: KD.Design | None = None, rect=None, *, art: bool = True, frow: bool = True,
                 shadow: int = 8, legends: bool = True, legend_kind: str = "title"):
        self.design = design
        self.show_art = art
        self.show_frow = frow
        self.shadow = shadow
        self.legends = legends
        self.legend_kind = legend_kind
        self.area = pygame.Rect(rect) if rect is not None else pygame.Rect(0, 0, C.W, C.H // 2)
        self.colors: dict = {}
        self.targets: set = set()
        self.unit = 40
        self._dim = 0.0
        self._press: dict = {}       # code -> Spring
        self._held: set = set()
        self._flash: dict = {}       # code -> [color, left, dur]
        self._shake: dict = {}       # code -> left
        self._t = 0.0
        self._static = None
        self._static_dim = None
        self._geos: list = []
        self._by_code: dict = {}
        self.rect = pygame.Rect(self.area)
        self.board_rect = pygame.Rect(self.area)
        if design is not None:
            self._layout()
            self.prewarm()

    def prewarm(self) -> None:
        """Render the static keyboard now (it is otherwise built on the first draw: a 10-30 ms
        hitch). Called on construction; call it again after set_colors/set_design if you like."""
        if self.design is not None and self._static is None:
            self._build_static()

    # ============================================================ configuration
    def set_design(self, design: KD.Design) -> None:
        self.design = design
        self._layout()

    def set_rect(self, rect) -> None:
        self.area = pygame.Rect(rect)
        self._layout()

    def set_colors(self, mapping: dict | None) -> None:
        new = {k: (_rgb(v[0]), _rgb(v[1])) for k, v in (mapping or {}).items()}
        if new != self.colors:
            self.colors = new
            self._static = None

    def set_targets(self, codes) -> None:
        self.targets = set(c for c in (codes or ()) if c)

    @property
    def dim(self) -> float:
        return self._dim

    @dim.setter
    def dim(self, v: float) -> None:
        v = round(max(0.0, min(1.0, v)) * 20) / 20
        if v != self._dim:
            self._dim = v
            self._static_dim = None

    # ============================================================ animation input
    def press(self, code: str | None, wrong: bool = False) -> None:
        if not code:
            return
        code = self._canon(code)
        sp = self._press.get(code)
        if sp is None:
            sp = self._press[code] = Spring(0.0, 900, 30)
        sp.target = 1.0
        sp.value = max(sp.value, 0.55)
        self._held.add(code)
        self._flash[code] = [WRONG if wrong else PRESS_FLASH, 0.22 if not wrong else 0.35, 0.22 if not wrong else 0.35]
        if wrong:
            self._shake[code] = 0.25

    def release(self, code: str | None) -> None:
        if not code:
            return
        code = self._canon(code)
        self._held.discard(code)
        sp = self._press.get(code)
        if sp is not None:
            sp.target = 0.0

    def release_all(self) -> None:
        for c in list(self._held):
            self.release(c)

    def tap(self, code: str | None, wrong: bool = False) -> None:
        """Down and back up by itself (a typed character without key events)."""
        if not code:
            return
        self.press(code, wrong)
        self._held.discard(self._canon(code))
        sp = self._press.get(self._canon(code))
        if sp is not None:
            sp.value = 1.0
            sp.target = 0.0

    def flash(self, code: str | None, color=PRESS_FLASH, dur: float = 0.3) -> None:
        if code:
            self._flash[self._canon(code)] = [_rgb(color), dur, dur]

    def _canon(self, code: str) -> str:
        """Alias codes (a split ↑↓ key answers to ArrowDown) map to the drawn key."""
        if code in self._by_code:
            return code
        for g in self._geos:
            if code in g.codes:
                return g.code
        return code

    # ============================================================ geometry
    def _board(self):
        d = self.design
        b = d.board
        if not self.show_frow and b.frow:
            b = b.without_frow()
        return b

    def _layout(self) -> None:
        self._static = None
        self._static_dim = None
        if self.design is None:
            return
        b = self._board()
        art = self.design.art if self.show_art else None
        top_mark = any(m[0] == "top" for m in b.marks)
        bottom_mark = any(m[0] == "bottom" for m in b.marks)
        pad = 0.42
        lip = 0.2          # the case's front edge
        marks_h = (0.42 if top_mark else 0) + (0.42 if bottom_mark else 0)
        art_rows = len(art.pixels) if art else 0
        art_px = 0.2       # art pixel size in units
        wu = b.width + 2 * pad
        hu = b.rows + 2 * pad + lip + marks_h + max(0, art_rows - 1) * art_px
        a = self.area
        u = min((a.w - self.shadow) / wu, (a.h - self.shadow) / hu)
        u = max(8.0, u)
        self.unit = u
        bw, bh = int(round(wu * u)), int(round((b.rows + 2 * pad + lip + marks_h) * u))
        art_h = int(round((art_rows - 1) * art_px * u)) if art else 0
        total_h = bh + art_h
        x0 = a.x + (a.w - bw - self.shadow) // 2
        y0 = a.y + (a.h - total_h - self.shadow) // 2
        self.rect = pygame.Rect(x0, y0, bw + self.shadow, total_h + self.shadow)
        self.board_rect = pygame.Rect(x0, y0 + art_h, bw, bh)
        self._art_h = art_h
        self._pad = pad
        self._lip = lip
        self._top_mark = top_mark
        self._bottom_mark = bottom_mark
        kx0 = self.board_rect.x + pad * u
        ky0 = self.board_rect.y + pad * u + (0.42 * u if top_mark else 0)
        self._keys_origin = (kx0, ky0)
        g = max(1.0, u * 0.075)
        self._gap = g
        geos = []
        joins = {}
        for k in b.keys:
            if k.join:
                joins[(k.code, k.row)] = k
        by_code = {}
        for k in b.keys:
            if k.join:
                continue
            geo = _Geo()
            geo.code = k.code
            geo.codes = (k.code,) + tuple(k.alias) if k.code else ()
            geo.kind = k.kind
            geo.label = k.label
            geo.row = k.row
            r = pygame.Rect(int(kx0 + k.x * u + g / 2), int(ky0 + k.row * u + g / 2),
                            int(round(k.w * u - g)), int(round(u - g)))
            upper = joins.get((k.code, k.row - 1)) if k.code else None
            if upper is not None:
                ra = pygame.Rect(int(kx0 + upper.x * u + g / 2), int(ky0 + upper.row * u + g / 2),
                                 int(round(upper.w * u - g)), int(round(u - g)))
                if abs(upper.x - k.x) < 1e-6 and abs(upper.w - k.w) < 1e-6:
                    geo.shape = "rect"
                    geo.a = pygame.Rect(ra.x, ra.y, ra.w, r.bottom - ra.y)
                    geo.b = None
                else:
                    geo.shape = "L"
                    geo.a, geo.b = ra, r
                geo.fp = ra.union(r)
                geo.row = upper.row
            else:
                geo.shape = "knob" if k.kind == "knob" else "rect"
                geo.a, geo.b = r, None
                geo.fp = r
            geos.append(geo)
            if geo.code:
                by_code[geo.code] = geo
        self._geos = geos
        self._by_code = by_code

    def key_rect(self, code: str) -> pygame.Rect | None:
        geo = self._by_code.get(self._canon(code)) if code else None
        return geo.fp.copy() if geo else None

    def code_at(self, pos) -> str | None:
        for geo in self._geos:
            if geo.code and geo.fp.collidepoint(pos):
                return geo.code
        return None

    # ============================================================ drawing
    def _base_colors(self, geo) -> tuple:
        if geo.code in self.colors:
            return self.colors[geo.code]
        for a in geo.codes:
            if a in self.colors:
                return self.colors[a]
        th = self.design.theme
        k = KD.Key(geo.code, 0, 1, geo.row, geo.kind, geo.label)
        cap, leg = th.colors(k)
        return _rgb(cap), _rgb(leg)

    def _draw_case(self, s: pygame.Surface, off) -> None:
        th = self.design.theme
        case = _rgb(th.case)
        u = self.unit
        br = self.board_rect.move(-off[0], -off[1])
        rad = max(6, int(u * 0.28))
        lip_h = int(self._lip * u)
        dark_case = C.luma(case) < 0.22
        pygame.draw.rect(s, C.INK, br.move(self.shadow, self.shadow), 0, rad)
        pygame.draw.rect(s, C.shade(case, 0.62) if not dark_case else C.mix(case, (255, 255, 255), 0.06), br, 0, rad)
        top = pygame.Rect(br.x, br.y, br.w, br.h - lip_h)
        pygame.draw.rect(s, case, top, 0, rad)
        hl = C.mix(case, (255, 255, 255), 0.22 if dark_case else 0.3)
        pygame.draw.line(s, hl, (br.x + rad, br.y + 3), (br.right - rad, br.y + 3), max(1, int(u * 0.05)))
        # the plate keys sit in: a shallow well
        kx0, ky0 = self._keys_origin
        b = self._board()
        well = pygame.Rect(int(kx0 - u * 0.1) - off[0], int(ky0 - u * 0.1) - off[1], int(b.width * u + u * 0.2),
                           int(b.rows * u + u * 0.2))
        pygame.draw.rect(s, C.shade(case, 0.8) if not dark_case else C.shade(case, 0.7), well, 0, max(3, rad // 2))
        pygame.draw.line(s, C.shade(case, 0.62), (well.x + 3, well.y), (well.right - 4, well.y), max(1, int(u * 0.04)))
        pygame.draw.rect(s, C.INK, br, max(2, int(u * 0.06)), rad)
        # bezel marks
        for m in b.marks:
            if m[0] in ("top", "bottom"):
                size = max(10, int(u * 0.32))
                if m[0] == "top":
                    y = br.y + int(u * (self._pad * 0.5 + 0.21))
                else:
                    y = int(ky0 + b.rows * u + u * 0.32) - off[1]
                img = fonts.text(m[2], size, _rgb(m[3]), "ui")
                if m[1] == "left":
                    x = br.x + int(u * 0.6)
                elif m[1] == "right":
                    x = br.right - int(u * 0.6) - img.get_width()
                else:
                    x = br.centerx - img.get_width() // 2
                s.blit(img, (x, y - img.get_height() // 2))
            elif m[0] == "frow" and b.frow:
                size = max(10, int(u * 0.4))
                img = fonts.text(m[2], size, _rgb(m[3]), "mono")
                s.blit(img, (int(kx0 + m[1] * u) - off[0], int(ky0 + u * 0.5) - off[1] - img.get_height() // 2))

    def _draw_gap_marks(self, s, off) -> None:
        u = self.unit
        for m in self._board().marks:
            if m[0] == "gap":
                geo = self._by_code.get(m[1])
                if geo is not None:
                    c = (geo.fp.x - int(self._gap / 2) - off[0], geo.fp.bottom + int(self._gap / 2) - off[1])
                    r = max(3, int(u * 0.13))
                    pygame.draw.circle(s, C.INK, c, r + 1)
                    pygame.draw.circle(s, _rgb(m[3]), c, r)
                    pygame.draw.circle(s, C.mix(_rgb(m[3]), (255, 255, 255), 0.4), (c[0] - r // 3, c[1] - r // 3),
                                       max(1, r // 3))

    def _draw_art(self, s, off) -> None:
        art = self.design.art if self.show_art else None
        if not art:
            return
        u = self.unit
        ps = max(2, int(round(u * 0.2)))
        aw = max(len(r) for r in art.pixels)
        ah = len(art.pixels)
        br = self.board_rect.move(-off[0], -off[1])
        ax = br.right - int(u * 1.0) - aw * ps
        ay = br.y - (ah - 1) * ps
        img = pygame.Surface((aw * ps, ah * ps), pygame.SRCALPHA)
        for ry, row in enumerate(art.pixels):
            for rx, ch in enumerate(row):
                if ch != ".":
                    col = art.palette.get(ch)
                    if col:
                        img.fill(_rgb(col), (rx * ps, ry * ps, ps, ps))
        mask = pygame.mask.from_surface(img)
        sil = mask.to_surface(setcolor=C.INK + (255,), unsetcolor=(0, 0, 0, 0))
        o = max(1, ps // 2)
        for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (o + 1, o + 1)):
            s.blit(sil, (ax + dx, ay + dy))
        s.blit(img, (ax, ay))

    def _draw_key(self, s, geo, off, press=0.0, tint=None, tint_k=0.0, target=0.0, dx=0) -> None:
        u = self.unit
        cap, leg = self._base_colors(geo)
        if target > 0:
            cap = C.mix(cap, TARGET, target)
            leg = C.mix(leg, C.INK, target)
        face, skirt, hl = _cap_shades(cap)
        if tint is not None and tint_k > 0:
            face = C.mix(face, tint, tint_k)
            hl = C.mix(hl, tint, tint_k)
            if C.luma(tint) < 0.6:
                leg = C.mix(leg, C.CREAM, tint_k)
        ow = 1 if u < 34 else 2
        depth = max(3, int(round(u * 0.17)))
        travel = int(round(depth * 0.75 * press))
        m = max(2, int(round(u * 0.07)))
        mt = max(1, ow)
        rad = max(2, int(u * 0.12))
        if geo.shape == "knob":
            r = geo.fp.move(-off[0] + dx, -off[1])
            c = r.center
            rr = int(min(r.w, r.h) * 0.46)
            kc = _rgb(self.design.theme.knob)
            pygame.draw.circle(s, C.INK, (c[0] + 2, c[1] + 3), rr + 1)
            pygame.draw.circle(s, C.shade(kc, 0.6), c, rr)
            for i in range(18):
                a = i * math.pi / 9
                p0 = (c[0] + math.cos(a) * rr * 0.78, c[1] + math.sin(a) * rr * 0.78)
                p1 = (c[0] + math.cos(a) * rr * 0.98, c[1] + math.sin(a) * rr * 0.98)
                pygame.draw.line(s, C.shade(kc, 0.4), p0, p1, 1)
            pygame.draw.circle(s, kc, (c[0], c[1] - 1), int(rr * 0.7))
            pygame.draw.circle(s, C.mix(kc, (255, 255, 255), 0.5), (c[0] - rr // 4, c[1] - rr // 3), max(1, rr // 6))
            pygame.draw.circle(s, C.INK, c, rr, ow)
            return
        if geo.shape == "L":
            a = geo.a.move(-off[0] + dx, -off[1])
            b = geo.b.move(-off[0] + dx, -off[1])
            body = [(a.x, a.y + travel), (a.right, a.y + travel), (b.right, b.bottom), (b.x, b.bottom),
                    (b.x, a.bottom), (a.x, a.bottom)]
            facep = [(a.x + m, a.y + travel + mt), (a.right - m, a.y + travel + mt), (b.right - m, b.bottom - depth),
                     (b.x + m, b.bottom - depth), (b.x + m, a.bottom - depth), (a.x + m, a.bottom - depth)]
            pygame.draw.polygon(s, skirt, body)
            pygame.draw.polygon(s, face, facep)
            pygame.draw.line(s, hl, (a.x + m + 2, a.y + travel + mt + 1), (a.right - m - 3, a.y + travel + mt + 1),
                             max(1, int(u * 0.04)))
            pygame.draw.polygon(s, C.INK, body, ow)
            face_r = pygame.Rect(a.x + m, a.y + travel + mt, a.w - 2 * m, a.h - depth - mt)
        else:
            fp = geo.a.move(-off[0] + dx, -off[1])
            body = pygame.Rect(fp.x, fp.y + travel, fp.w, fp.h - travel)
            pygame.draw.rect(s, skirt, body, 0, rad)
            face_r = pygame.Rect(body.x + m, body.y + mt, body.w - 2 * m, fp.h - depth - mt)
            pygame.draw.rect(s, C.shade(skirt, 0.86), (face_r.x, face_r.bottom - 1, face_r.w, 2), 0, 1)
            pygame.draw.rect(s, face, face_r, 0, max(2, rad - 1))
            pygame.draw.line(s, hl, (face_r.x + 2, face_r.y + 1), (face_r.right - 3, face_r.y + 1),
                             max(1, int(u * 0.04)))
            pygame.draw.rect(s, C.INK, body, ow, rad)
        if target > 0.01:
            rc = C.mix(C.BRASS, C.CREAM, 0.3 * target)
            rw = max(1, int(2 * target))
            g2 = int(self._gap) // 2
            if geo.shape == "L":       # follow the L, not its bounding box (that would cross the neighbour)
                a = geo.a.move(-off[0] + dx, -off[1]).inflate(2 * g2, 2 * g2)
                b = geo.b.move(-off[0] + dx, -off[1]).inflate(2 * g2, 2 * g2)
                pygame.draw.polygon(s, rc, [(a.x, a.y), (a.right - 1, a.y), (b.right - 1, b.bottom - 1),
                                            (b.x, b.bottom - 1), (b.x, a.bottom - 1), (a.x, a.bottom - 1)], rw)
            else:
                ring = geo.fp.move(-off[0] + dx, -off[1]).inflate(2 * g2, 2 * g2)
                pygame.draw.rect(s, rc, ring, rw, rad + 2)
        if self.legends and geo.label:
            self._legend(s, geo, face_r, leg)

    def _legend(self, s, geo, face_r, leg) -> None:
        u = self.unit
        label = geo.label
        single = len(label) == 1
        if single and label.isalnum():
            kind, size = self.legend_kind, int(u * (0.4 if self.legend_kind == "title" else 0.46))
        elif single:
            from . import symbols
            drawn = not any(fonts.has_glyph(k, label) for k in ("mono", "title", "ui")) and symbols.has(label)
            kind, size = "mono", int(u * (0.62 if drawn else 0.44))
        else:
            kind, size = "ui", int(u * 0.36)
        size = max(8, size)
        if fonts.measure(label, size, kind)[0] > face_r.w - 4:
            label = KD.SHORT.get(label, label)
            size = fonts.fit_size(label, size, face_r.w - 4, kind, 7)
        img = fonts.text(label, size, leg, kind)
        if not single and geo.kind in ("mod", "accent", "space") and geo.fp.w > u * 1.3:
            pos = img.get_rect(midleft=(face_r.x + max(3, int(u * 0.12)), face_r.centery))
        else:
            pos = img.get_rect(center=(face_r.centerx, face_r.centery))
        s.blit(img, pos)

    def _build_static(self) -> None:
        r = self.rect
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        off = r.topleft
        self._draw_case(s, off)
        for geo in self._geos:
            self._draw_key(s, geo, off)
        self._draw_gap_marks(s, off)
        self._draw_art(s, off)
        if pygame.display.get_surface() is not None:
            s = s.convert_alpha()
        self._static = s
        self._static_dim = None

    def _plate_color(self) -> tuple:
        case = _rgb(self.design.theme.case)
        return C.shade(case, 0.8) if C.luma(case) >= 0.22 else C.shade(case, 0.7)

    # ============================================================ frame
    def update(self, dt: float) -> None:
        self._t += dt
        for code in list(self._press):
            sp = self._press[code]
            sp.update(dt)
            if sp.target == 0 and abs(sp.value) < 0.005 and abs(sp.velocity) < 0.05:
                del self._press[code]
        for code in list(self._flash):
            f = self._flash[code]
            f[1] -= dt
            if f[1] <= 0:
                del self._flash[code]
        for code in list(self._shake):
            self._shake[code] -= dt
            if self._shake[code] <= 0:
                del self._shake[code]

    def draw(self, surf: pygame.Surface) -> None:
        if self.design is None:
            return
        if self._static is None:
            self._build_static()
        img = self._static
        if self._dim > 0:
            if self._static_dim is None:
                self._static_dim = img.copy()
                f = int(255 * (1 - 0.62 * self._dim))
                self._static_dim.fill((f, f, f), special_flags=pygame.BLEND_RGB_MULT)
            img = self._static_dim
        surf.blit(img, self.rect.topleft)
        animated = set(self._press) | set(self._flash) | (self.targets & set(self._by_code)) | set(self._shake)
        if not animated:
            return
        plate = self._plate_color()
        pulse = 0.75 + 0.25 * math.sin(self._t * 7.0)
        for code in animated:
            geo = self._by_code.get(code)
            if geo is None:
                continue
            sp = self._press.get(code)
            press = max(0.0, min(1.0, sp.value)) if sp else 0.0
            fl = self._flash.get(code)
            tint, tk = (fl[0], max(0.0, fl[1] / fl[2])) if fl else (None, 0.0)
            target = pulse if code in self.targets else 0.0
            sh = self._shake.get(code, 0.0)
            dx = int(math.sin(sh * 90) * 3 * (sh / 0.25)) if sh else 0
            # the key's own slot (key + half the gap around it): an L-shaped ISO Enter is two
            # rects, never its bounding box, which holds the neighbouring key
            g = int(self._gap) // 2 * 2
            parts = [geo.a.inflate(g, g), geo.b.inflate(g, g)] if geo.shape == "L" else [geo.fp.inflate(g, g)]
            if geo.shape == "L":                    # join the two parts across the row gap
                parts[1].union_ip(pygame.Rect(parts[1].x, parts[0].bottom - g, parts[1].w, g))
            old_clip = surf.get_clip()
            for part in parts:
                clip = part.clip(old_clip) if old_clip else part
                surf.set_clip(clip)                 # a shaking key stays in its slot too
                pygame.draw.rect(surf, C.shade(plate, 1 - 0.62 * self._dim), part)
                self._draw_key(surf, geo, (0, 0), press, tint, tk, target, dx)
            surf.set_clip(old_clip)
