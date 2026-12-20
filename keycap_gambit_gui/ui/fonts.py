"""Fonts and cached text rendering.

Three faces, by role (DESIGN.md §3):

* ``"title"``: Bungee, titles and big numbers (brass with an ink drop shadow)
* ``"ui"``:    Jersey 10, all UI text
* ``"mono"``:  JetBrains Mono, the text being typed

Everything is cached: call these every frame without worry::

    from keycap_gambit_gui.ui import fonts
    surf = fonts.text("Hola", 32, C.CREAM)                        # Surface (cached)
    fonts.draw(screen, "ANTE 3", (640, 40), 48, C.BRASS, kind="title",
               anchor="midtop", shadow=C.INK)                       # -> Rect
    fonts.measure("abc", 24, "mono")                                # (w, h)
    fonts.wrap(long_text, 24, 400)                                  # list of lines

Glyphs a face lacks fall back, per character, to the other faces, then to a hand-drawn
pictogram (★ ☆ ✓ ⏎ ⌫ ⇧ ⇥ ⇪ ♠ ♥ ♦ ♣ ...), then to a system symbol font.
"""

from __future__ import annotations

import struct
from collections import OrderedDict

import pygame

from .. import config as C

FACES = {"title": C.FONT_TITLE, "ui": C.FONT_UI, "mono": C.FONT_MONO}
# Visual size correction so the same "size" looks alike across faces (Jersey 10 runs small).
SCALE = {"title": 1.0, "ui": 1.0, "mono": 1.0}
CHAIN = {"title": ("title", "mono", "ui"), "ui": ("ui", "mono", "title"), "mono": ("mono", "title", "ui")}
SYSTEM_SYMBOL_FONTS = ("dejavusans", "segoeuisymbol", "notosanssymbols2", "notosanssymbols", "applesymbols",
                       "symbola", "arialunicodems", "freesans", "segoeui")

_fonts: dict = {}
_cmaps: dict = {}
_cache: OrderedDict = OrderedDict()
_CACHE_MAX = 3000
_sys_fonts: list | None = None


# ------------------------------------------------------------------ cmap
def read_cmap(path: str) -> set:
    """Code points a TrueType/OpenType font maps to a glyph (formats 4 and 12)."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        base = 0
        if data[:4] == b"ttcf":                        # a collection: read its first font
            base = struct.unpack(">I", data[12:16])[0]
        num = struct.unpack(">H", data[base + 4:base + 6])[0]
        if num > 200:
            return set()
        tables = {}
        for i in range(num):
            tag, _cs, off, ln = struct.unpack(">4sIII", data[base + 12 + 16 * i:base + 28 + 16 * i])
            tables[tag] = (off, ln)
        off = tables[b"cmap"][0]
        n = struct.unpack(">H", data[off + 2:off + 4])[0]
        best = None
        for i in range(n):
            _pid, _eid, so = struct.unpack(">HHI", data[off + 4 + 8 * i:off + 12 + 8 * i])
            fmt = struct.unpack(">H", data[off + so:off + so + 2])[0]
            if fmt == 12:
                best = (12, off + so)
            elif fmt == 4 and best is None:
                best = (4, off + so)
        if best is None:
            return set()
        fmt, o = best
        cps: set = set()
        if fmt == 4:
            segx2 = struct.unpack(">H", data[o + 6:o + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack(">%dH" % seg, data[o + 14:o + 14 + segx2])
            starts = struct.unpack(">%dH" % seg, data[o + 16 + segx2:o + 16 + 2 * segx2])
            deltas = struct.unpack(">%dh" % seg, data[o + 16 + 2 * segx2:o + 16 + 3 * segx2])
            rpos = o + 16 + 3 * segx2
            roffs = struct.unpack(">%dH" % seg, data[rpos:rpos + segx2])
            for i in range(seg):
                for c in range(starts[i], ends[i] + 1):
                    if c == 0xFFFF:
                        continue
                    if roffs[i] == 0:
                        g = (c + deltas[i]) & 0xFFFF
                    else:
                        gp = rpos + 2 * i + roffs[i] + 2 * (c - starts[i])
                        g = struct.unpack(">H", data[gp:gp + 2])[0]
                        if g:
                            g = (g + deltas[i]) & 0xFFFF
                    if g:
                        cps.add(c)
        else:
            ng = min(struct.unpack(">I", data[o + 12:o + 16])[0], 100000)
            for i in range(ng):
                s, e, _g = struct.unpack(">III", data[o + 16 + 12 * i:o + 28 + 12 * i])
                if e >= s and e - s < 0x110000:
                    cps.update(range(s, min(e, 0x10FFFF) + 1))
        return cps
    except (OSError, KeyError, struct.error, IndexError, ValueError, MemoryError):
        return set()


def _cmap(kind: str) -> set:
    cm = _cmaps.get(kind)
    if cm is None:
        cm = _cmaps[kind] = read_cmap(FACES[kind])
    return cm


def has_glyph(kind: str, ch: str) -> bool:
    return ord(ch) in _cmap(kind) or ch in " \n\t"


# ------------------------------------------------------------------ fonts
def get(kind: str = "ui", size: int = 24) -> pygame.font.Font:
    """A cached ``pygame.font.Font`` for a face and pixel size."""
    size = max(4, int(size))
    key = (kind, size)
    f = _fonts.get(key)
    if f is None:
        if not pygame.font.get_init():
            pygame.font.init()
        try:
            f = pygame.font.Font(FACES[kind], int(round(size * SCALE[kind])))
        except (OSError, KeyError):
            f = pygame.font.Font(None, size)
        _fonts[key] = f
    return f


def _system_fonts() -> list:
    """(path, cmap) of installed symbol fonts, looked up once."""
    global _sys_fonts
    if _sys_fonts is None:
        _sys_fonts = []
        for name in SYSTEM_SYMBOL_FONTS:
            try:
                path = pygame.font.match_font(name)
            except Exception:
                path = None
            if path and path.lower().endswith((".ttf", ".otf", ".ttc")) and all(p != path for p, _ in _sys_fonts):
                cm = read_cmap(path)
                if cm:
                    _sys_fonts.append((path, cm))
    return _sys_fonts


def _sys_font(path: str, size: int) -> pygame.font.Font:
    key = ("sys:" + path, size)
    f = _fonts.get(key)
    if f is None:
        f = _fonts[key] = pygame.font.Font(path, size)
    return f


def _runs(text: str, kind: str, size: int) -> list:
    """Split text into runs: (source, string). source: face kind, ("sym", ch) or ("sys", path)."""
    from . import symbols
    runs: list = []
    chain = CHAIN.get(kind, (kind,))
    for ch in text:
        src = None
        for k in chain:
            if has_glyph(k, ch):
                src = k
                break
        if src is None:
            if symbols.has(ch):
                src = ("sym", ch)
            else:
                for path, cm in _system_fonts():
                    if ord(ch) in cm:
                        src = ("sys", path)
                        break
                if src is None:
                    src = kind
                    ch = "?" if not ch.isspace() else " "
        mergeable = not isinstance(src, tuple) or src[0] == "sys"
        if runs and mergeable and runs[-1][0] == src:
            runs[-1] = (src, runs[-1][1] + ch)
        else:
            runs.append((src, ch))
    return runs


def _render_plain(text: str, size: int, color: tuple, kind: str) -> pygame.Surface:
    from . import symbols
    main = get(kind, size)
    if not text:
        return pygame.Surface((1, main.get_height()), pygame.SRCALPHA)
    runs = _runs(text, kind, size)
    if len(runs) == 1 and runs[0][0] == kind:
        s = main.render(text, True, color)
        return s.convert_alpha() if pygame.display.get_surface() is not None else s
    ascent = main.get_ascent()
    height = main.get_height()
    parts = []
    width = 0
    for src, s in runs:
        if isinstance(src, tuple) and src[0] == "sym":
            surf = symbols.render(src[1], size, color, main)
            y = 0
        else:
            f = _sys_font(src[1], size) if isinstance(src, tuple) else get(src, size)
            surf = f.render(s, True, color)
            y = ascent - f.get_ascent()
        parts.append((surf, width, y))
        width += surf.get_width()
        height = max(height, y + surf.get_height())
    out = pygame.Surface((max(1, width), height), pygame.SRCALPHA)
    for surf, x, y in parts:
        out.blit(surf, (x, y))
    return out


_cache_bytes = [0]
_CACHE_BYTES = 48 * 1024 * 1024
_sizes: dict = {}


def _nbytes(surf: pygame.Surface) -> int:
    return surf.get_width() * surf.get_height() * 4 + 64


def _get_cached(key, make):
    s = _cache.get(key)
    if s is not None:
        _cache.move_to_end(key)
        return s
    s = make()
    _cache[key] = s
    _cache_bytes[0] += _nbytes(s)
    while _cache_bytes[0] > _CACHE_BYTES or len(_cache) > _CACHE_MAX:
        _k, old = _cache.popitem(last=False)
        _cache_bytes[0] -= _nbytes(old)
        if not _cache:
            break
    return s


def _measure(text: str, size: int, kind: str) -> tuple:
    """Size of the rendered text, computed with Font.size() per run (no rendering)."""
    from . import symbols
    main = get(kind, size)
    if not text:
        return (1, main.get_height())
    runs = _runs(text, kind, size)
    if len(runs) == 1 and runs[0][0] == kind:
        w, h = main.size(text)
        return (max(1, w), h)
    ascent = main.get_ascent()
    height = main.get_height()
    width = 0
    for src, part in runs:
        if isinstance(src, tuple) and src[0] == "sym":
            key = ("sym", src[1], size, kind)
            wh = _sizes.get(key)
            if wh is None:
                wh = _sizes[key] = symbols.render(src[1], size, (255, 255, 255), main).get_size()
            width += wh[0]
            height = max(height, wh[1])
        else:
            f = _sys_font(src[1], size) if isinstance(src, tuple) else get(src, size)
            w, h = f.size(part)
            width += w
            height = max(height, ascent - f.get_ascent() + h)
    return (max(1, width), height)


def text(s: str, size: int, color: tuple = C.CREAM, kind: str = "ui") -> pygame.Surface:
    """Rendered text (cached). Do not draw onto the returned surface."""
    color = tuple(color[:3])
    return _get_cached(("t", s, int(size), color, kind), lambda: _render_plain(s, int(size), color, kind))


def text_shadow(s: str, size: int, color: tuple = C.BRASS, shadow: tuple = C.INK, offset: tuple = (0, 3),
                kind: str = "title") -> pygame.Surface:
    """Text with a hard (unblurred) drop shadow, like a misprinted second ink pass."""
    color, shadow = tuple(color[:3]), tuple(shadow[:3])

    def make():
        front = text(s, size, color, kind)
        back = text(s, size, shadow, kind)
        dx, dy = offset
        out = pygame.Surface((front.get_width() + abs(dx), front.get_height() + abs(dy)), pygame.SRCALPHA)
        out.blit(back, (max(0, dx), max(0, dy)))
        out.blit(front, (max(0, -dx), max(0, -dy)))
        return out
    return _get_cached(("s", s, int(size), color, shadow, tuple(offset), kind), make)


def text_outline(s: str, size: int, color: tuple = C.CREAM, outline: tuple = C.INK, width: int = 2,
                 kind: str = "title", shadow: int = 0) -> pygame.Surface:
    """Text with an ink outline of ``width`` px (and an optional hard shadow below it)."""
    color, outline = tuple(color[:3]), tuple(outline[:3])

    def make():
        front = text(s, size, color, kind)
        back = text(s, size, outline, kind)
        w = width
        out = pygame.Surface((front.get_width() + 2 * w, front.get_height() + 2 * w + shadow), pygame.SRCALPHA)
        offs = set()
        for dx in range(-w, w + 1):
            for dy in range(-w, w + 1):
                if dx * dx + dy * dy <= w * w + w:
                    offs.add((dx, dy))
        if shadow:
            for dx, dy in offs:
                out.blit(back, (w + dx, w + dy + shadow))
        for dx, dy in offs:
            out.blit(back, (w + dx, w + dy))
        out.blit(front, (w, w))
        return out
    return _get_cached(("o", s, int(size), color, outline, width, kind, shadow), make)


def measure(s: str, size: int, kind: str = "ui") -> tuple:
    """(width, height) the text takes (cheap: no surface is rendered)."""
    key = (s, int(size), kind)
    m = _sizes.get(key)
    if m is None:
        if len(_sizes) > 20000:
            _sizes.clear()
        m = _sizes[key] = _measure(s, int(size), kind)
    return m


def line_height(size: int, kind: str = "ui") -> int:
    return get(kind, size).get_linesize()


def wrap(s: str, size: int, max_width: int, kind: str = "ui") -> list:
    """Greedy word wrap into lines no wider than ``max_width`` px (keeps explicit newlines)."""
    out = []
    for para in s.split("\n"):
        words = para.split(" ")
        line = ""
        for w in words:
            cand = w if not line else line + " " + w
            if measure(cand, size, kind)[0] <= max_width or not line:
                line = cand
            else:
                out.append(line)
                line = w
        out.append(line)
    return out


def fit_size(s: str, size: int, max_width: int, kind: str = "ui", min_size: int = 10) -> int:
    """Largest size <= ``size`` at which ``s`` fits in ``max_width``."""
    while size > min_size and measure(s, size, kind)[0] > max_width:
        size -= 1 if size < 30 else 2
    return size


def clip(s: str, size: int, max_width: int, kind: str = "ui") -> str:
    """Cut ``s`` with an ellipsis so it fits in ``max_width``."""
    if measure(s, size, kind)[0] <= max_width:
        return s
    while s and measure(s + "…", size, kind)[0] > max_width:
        s = s[:-1]
    return s + "…"


def draw(surf: pygame.Surface, s: str, pos: tuple, size: int, color: tuple = C.CREAM, kind: str = "ui",
         anchor: str = "topleft", shadow: tuple | None = None, shadow_offset: tuple = (0, 3),
         outline: tuple | None = None, outline_width: int = 2, alpha: int = 255) -> pygame.Rect:
    """Draw text at ``pos`` aligned by ``anchor`` (any pygame.Rect attribute name). Returns its rect."""
    if outline is not None:
        img = text_outline(s, size, color, outline, outline_width, kind)
    elif shadow is not None:
        img = text_shadow(s, size, color, shadow, shadow_offset, kind)
    else:
        img = text(s, size, color, kind)
    r = img.get_rect()
    setattr(r, anchor, (int(pos[0]), int(pos[1])))
    if alpha < 255:
        img.set_alpha(max(0, int(alpha)))
        surf.blit(img, r)
        img.set_alpha(255)
    else:
        surf.blit(img, r)
    return r


_capm: dict = {}


def cap_metrics(size: int, kind: str = "ui") -> tuple:
    """(cap_top, baseline) in px inside a rendered line: where an "H" starts and ends.

    Use it to centre text optically (on the cap height) instead of on the font's line box,
    which for Jersey 10 has a lot of empty space."""
    key = (int(size), kind)
    m = _capm.get(key)
    if m is None:
        img = get(kind, size).render("H", True, (255, 255, 255))
        r = img.get_bounding_rect()
        m = _capm[key] = (r.top, r.bottom)
    return m


def draw_cap(surf: pygame.Surface, s: str, x: float, cy: float, size: int, color: tuple = C.CREAM,
             kind: str = "ui", align: str = "left", alpha: int = 255) -> pygame.Rect:
    """Draw ``s`` with its capital letters vertically centred on ``cy`` (align left/center/right on x)."""
    img = text(s, size, color, kind)
    top, base = cap_metrics(size, kind)
    y = int(round(cy - (top + base) / 2))
    if align == "center":
        x = x - img.get_width() / 2
    elif align == "right":
        x = x - img.get_width()
    r = pygame.Rect(int(x), y, img.get_width(), img.get_height())
    if alpha < 255:
        img.set_alpha(max(0, int(alpha)))
        surf.blit(img, r)
        img.set_alpha(255)
    else:
        surf.blit(img, r)
    return r


_prewarmed: list = []
PREWARM_SIZES = {"title": (22, 28, 34, 40, 46, 56, 72), "ui": (16, 18, 20, 22, 24, 26, 30),
                 "mono": (20, 22, 26, 28, 32, 36)}
PREWARM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,:;!?¡¿'\"-+×=$%/()·…"
                 "áéíóúñçàèâêôãõüïÁÉÍÓÚÑÇ")
PREWARM_SYMBOLS = "★☆✓✗⏎⌫⇧⇥♠♥♦♣♞←→↑↓"


def prewarm(sizes: dict | None = None, kinds=None, chars: str = PREWARM_CHARS,
            symbols_too: bool = True) -> None:
    """Load the font sizes a scene will use and fill their glyph caches (call it behind a loading
    card, e.g. RunLoading or a transition cover) so the first real frame has no 15-25 ms hitch.

    ``sizes``: {"title": (40, 56), "ui": (22,), ...} (default: the common sizes of every face)."""
    if sizes is None:
        if _prewarmed:
            return
        _prewarmed.append(True)
    sizes = sizes or PREWARM_SIZES
    for kind, ss in sizes.items():
        if kinds is not None and kind not in kinds:
            continue
        for size in ss:
            f = get(kind, size)
            f.render(chars, True, (255, 255, 255))          # fills SDL_ttf's glyph cache
            if symbols_too:
                measure(PREWARM_SYMBOLS, size, kind)       # cmap / fallback lookups
    if symbols_too:
        _system_fonts()


def clear_cache() -> None:
    _cache.clear()
    _cache_bytes[0] = 0
    _sizes.clear()
