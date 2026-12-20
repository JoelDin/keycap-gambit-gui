"""Shared bits of the typing school scenes (course, lesson, type freely, stats).

The behaviour comes from the terminal edition: lesson unlocking, titles, tips, stroke hints,
personal-best keys and test descriptions are imported from ``keycap_gambit.practice`` so both
editions agree on every rule and write the same save fields.

Here live the desktop-only pieces: the finger palette (El Garito inks instead of the terminal's
pastels), key-hint parsing, stars, finger chips, the hand-drawn wpm graph and a few
string helpers.
"""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import kbdesign as KD
from keycap_gambit import trainer as TR
from keycap_gambit.practice import (COUNTS, FREE_KINDS, TIMES, _cycle, cycle_typing_lang, describe,  # noqa: F401
                                    finger_name, free_kind, lesson_tip, lesson_title, pb_key,
                                    sound_name, wrap_indices)

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import code_for, layout_of  # noqa: F401  (re-exported for the school scenes)

# ------------------------------------------------------------------ fingers
# Each finger has its own ink, mirrored on both hands (0-3 left pinky..index, 4/5 thumbs,
# 6-9 right index..pinky), like the terminal's finger colours but printed in our palette.
FINGER_FACE = {0: (199, 160, 222), 1: (126, 176, 255), 2: (134, 228, 170), 3: (242, 205, 112),
               4: (200, 190, 214)}
for _f, _m in ((5, 4), (6, 3), (7, 2), (8, 1), (9, 0)):
    FINGER_FACE[_f] = FINGER_FACE[_m]
FINGER_KEYS = ("pinky", "ring", "middle", "index", "thumb")


def finger_face(f: int | None) -> tuple:
    return FINGER_FACE.get(f if f is not None else 4, FINGER_FACE[4])


def finger_key_colors(layout) -> dict:
    """{code: (cap, legend)} for KeyboardView.set_colors: every school key in its finger's ink."""
    out = {}
    for r, row in enumerate(layout.rows):
        for c in range(len(row)):
            code = KD.code_at(r, c)
            if code:
                out[code] = (FINGER_FACE[layout.finger_at(r, c)], C.INK)
    if layout.iso:
        out["IntlBackslash"] = (FINGER_FACE[0], C.INK)
    out["ShiftLeft"] = (FINGER_FACE[0], C.INK)
    out["ShiftRight"] = (FINGER_FACE[9], C.INK)
    out["Space"] = (FINGER_FACE[4], C.INK)
    return out


def stroke_codes(layout, ch: str | None) -> list:
    """Physical keys needed for ``ch`` (shift / dead key first, like ``Layout.strokes``)."""
    if not ch:
        return []
    out = []
    for _label, r, c, _f in layout.strokes(ch):
        code = KD.code_at(r, c)
        if code:
            out.append(code)
    if not out:
        code = code_for(ch, layout)
        if code:
            out.append(code)
    return out


def stroke_parts(layout, ch: str | None) -> list:
    """[(legend, finger)] of each stroke of ``ch`` (what the terminal's ``stroke_hint`` says)."""
    if not ch:
        return []
    parts = []
    for label, _r, _c, f in layout.strokes(ch):
        if label == "␣":
            name = t("pr.space")
        elif label == "⇧":
            name = "⇧ " + t("pr.shift")
        else:
            name = label.upper()
        parts.append((name, f))
    return parts


def draw_finger_chips(surf, center, layout, ch: str | None, size: int = 22, color=C.CREAM) -> pygame.Rect | None:
    """``[⇧ Shift] → right pinky  +  [A] → left pinky`` as keycaps in finger colours, centred."""
    parts = stroke_parts(layout, ch)
    if not parts:
        return None
    pieces = []
    for n, (legend, f) in enumerate(parts):
        if n:
            pieces.append(("plus", "+", None))
        pieces.append(("cap", legend, f))
        pieces.append(("text", "→ " + finger_name(f), f))
    widths = []
    cap_h = size + 16
    for kind, s, _f in pieces:
        if kind == "cap":
            widths.append(max(cap_h, fonts.measure(s, size, "ui")[0] + 22))
        else:
            widths.append(fonts.measure(s, size, "ui")[0])
    gap = 10
    total = sum(widths) + gap * (len(pieces) - 1)
    x = int(center[0] - total / 2)
    y = int(center[1] - cap_h / 2)
    for (kind, s, f), w in zip(pieces, widths):
        if kind == "cap":
            D.keycap(surf, pygame.Rect(x, y, w, cap_h), finger_face(f), s, C.INK, depth=6, size=size, radius=5,
                     shadow=3)
        elif kind == "plus":
            fonts.draw(surf, s, (x + w // 2, center[1]), size + 4, C.SMOKE, "title", "center")
        else:
            fonts.draw_cap(surf, s, x, center[1] - 2, size, color, "ui")
        x += w + gap
    return pygame.Rect(int(center[0] - total / 2), y, total, cap_h)


def draw_finger_legend(surf, pos, size: int = 20, vertical: bool = False, color=C.SMOKE) -> pygame.Rect:
    """The five finger inks with their names (pinky ... thumb)."""
    x, y = pos
    start = (x, y)
    sw = size
    right = x
    for n, key in enumerate(FINGER_KEYS):
        face = FINGER_FACE[n]
        r = pygame.Rect(x, y, sw, sw)
        D.hard_shadow(surf, r, 2, 4)
        D.rrect(surf, face, r, 4)
        D.rrect(surf, C.INK, r, 4, 2)
        label = t("fg." + key)
        lr = fonts.draw(surf, label, (x + sw + 8, y + sw // 2), size, color, "ui", "midleft")
        right = max(right, lr.right)
        if vertical:
            y += sw + 12
        else:
            x = lr.right + 18
    if vertical:
        return pygame.Rect(start[0], start[1], right - start[0], y - start[1])
    return pygame.Rect(start[0], start[1], x - start[0], sw)


# ------------------------------------------------------------------ hints
def hint_items(text: str) -> list:
    """'Enter: start · Tab: keyboard · Esc: back' -> [("Enter", "start"), ...] for ``D.hint_row``."""
    out = []
    for part in text.split(" · "):
        part = part.strip()
        if not part:
            continue
        if ": " in part:
            k, label = part.split(": ", 1)
        elif " " in part:
            k, label = part.split(" ", 1)
        else:
            k, label = part, ""
        out.append((k.strip(), label.strip()))
    return out


def hint_row(surf, text: str, pos=(C.W // 2, C.H - 14), anchor="midbottom", size=20) -> pygame.Rect:
    return D.hint_row(surf, pos, hint_items(text), size=size, anchor=anchor)


# ------------------------------------------------------------------ stars
def star_points(cx: float, cy: float, ro: float, ri: float | None = None, rot: float = -math.pi / 2) -> list:
    ri = ro * 0.46 if ri is None else ri
    pts = []
    for i in range(10):
        r = ro if i % 2 == 0 else ri
        a = rot + i * math.pi / 5
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def draw_star(surf, center, r: float, filled: bool, scale: float = 1.0, angle: float = 0.0, shadow: int = 3,
              fill=C.BRASS, empty=None) -> None:
    """A printed star: brass with an ink outline and a hard shadow, or an empty ink socket."""
    if scale <= 0.02:
        return
    rr = r * scale
    rot = -math.pi / 2 + math.radians(angle)
    cx, cy = center
    pts = star_points(cx, cy, rr, rot=rot)
    ow = 2 if r < 18 else 3
    if filled:
        if shadow:
            pygame.draw.polygon(surf, C.INK, [(x + shadow, y + shadow) for x, y in pts])
        pygame.draw.polygon(surf, fill, pts)
        hl = star_points(cx - rr * 0.08, cy - rr * 0.1, rr * 0.5, rot=rot)
        pygame.draw.polygon(surf, C.shade(fill, 1.18), hl[:5] + [(cx, cy)])
        pygame.draw.polygon(surf, C.INK, pts, ow)
    else:
        pygame.draw.polygon(surf, empty or C.shade(C.LACQUER, 0.8), pts)
        pygame.draw.polygon(surf, C.mix(C.SMOKE, C.INK, 0.35), pts, ow)


def draw_stars_row(surf, center, n: int, r: float = 10, gap: float = 4, scales=None, empty=None) -> None:
    w = 3 * 2 * r + 2 * gap
    x = center[0] - w / 2 + r
    for i in range(3):
        sc = scales[i] if scales else 1.0
        draw_star(surf, (x, center[1]), r, i < n, sc if i < n else 1.0, shadow=2 if r < 14 else 3, empty=empty)
        x += 2 * r + gap


# ------------------------------------------------------------------ numbers
def fmt_int(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", " ")


class Roller:
    """A number that rolls towards its value (score counters) and pops when it lands."""

    def __init__(self, value: float = 0.0, start: float = 0.0, dur: float = 0.9, delay: float = 0.0):
        self.value = value
        self.shown = start
        self.start = start
        self.dur = dur
        self.delay = delay
        self.t = 0.0
        self.landed = False

    def update(self, dt: float) -> bool:
        """True on the frame the number lands on its value."""
        self.t += dt
        k = (self.t - self.delay) / self.dur
        if k <= 0:
            self.shown = self.start
            return False
        k = min(1.0, k)
        e = 1 - (1 - k) ** 3
        self.shown = self.start + (self.value - self.start) * e
        if k >= 1 and not self.landed:
            self.landed = True
            return True
        return False


# ------------------------------------------------------------------ graph
def draw_wpm_graph(surf, rect, wpm: list, raw: list, errs: list, progress: float = 1.0, seed: int = 3,
                   title: str | None = None) -> None:
    """Hand-printed chart on graph paper: wpm (thick tangerine), raw (thin smoke), errors (red ×)."""
    r = pygame.Rect(rect)
    inner = D.panel(surf, r, fill=C.CREAM, shadow=6, radius=6)
    paper = inner.inflate(-8, -8)
    # graph paper grid (teal, faint) + a heavier line every 5 cells
    grid = C.mix(C.CREAM, C.TEAL, 0.18)
    grid2 = C.mix(C.CREAM, C.TEAL, 0.32)
    head = 30 if title else 6
    plot = pygame.Rect(paper.x + 44, paper.y + head + 6, paper.w - 56, paper.h - head - 36)
    step = 16
    n = 0
    for x in range(plot.x, plot.right + 1, step):
        pygame.draw.line(surf, grid2 if n % 5 == 0 else grid, (x, plot.y), (x, plot.bottom), 1)
        n += 1
    n = 0
    for y in range(plot.bottom, plot.y - 1, -step):
        pygame.draw.line(surf, grid2 if n % 5 == 0 else grid, (plot.x, y), (plot.right, y), 1)
        n += 1
    if title:
        fonts.draw(surf, title, (paper.x + 8, paper.y + 2), 22, C.shade(C.PLUM, 1.2), "ui")
    pygame.draw.line(surf, C.INK, (plot.x, plot.y - 4), (plot.x, plot.bottom), 2)
    pygame.draw.line(surf, C.INK, (plot.x, plot.bottom), (plot.right + 4, plot.bottom), 2)
    if not wpm:
        return
    vals = list(wpm) + list(raw or [])
    top = max(max(vals), 10)
    low = int(min(vals) * 0.7 // 10 * 10)
    if top - low < 20:
        low = max(0, int(top) - 20)
    top = math.ceil(top / 10) * 10
    fonts.draw(surf, f"{top:.0f}", (plot.x - 6, plot.y), 20, C.shade(C.SMOKE, 0.7), "ui", "midright")
    fonts.draw(surf, f"{low}", (plot.x - 6, plot.bottom), 20, C.shade(C.SMOKE, 0.7), "ui", "midright")
    secs = len(wpm)
    fonts.draw(surf, f"{secs} s", (plot.right, plot.bottom + 6), 20, C.shade(C.SMOKE, 0.7), "ui", "topright")
    fonts.draw(surf, "1", (plot.x, plot.bottom + 6), 20, C.shade(C.SMOKE, 0.7), "ui", "midtop")

    def pts(series):
        n = len(series)
        out = []
        for i, v in enumerate(series):
            x = plot.x + (i / max(1, n - 1)) * plot.w if n > 1 else plot.centerx
            y = plot.bottom - (min(max(v, low), top) - low) / max(1e-9, top - low) * plot.h
            out.append((x, y))
        return out

    clip = pygame.Rect(plot.x - 4, plot.y - 12, int((plot.w + 8) * max(0.0, min(1.0, progress))) + 4,
                       plot.h + 24)
    old = surf.get_clip()
    surf.set_clip(clip.clip(old) if old else clip)
    if raw and len(raw) > 1:
        rp = pts(raw)
        pygame.draw.lines(surf, C.mix(C.SMOKE, C.CREAM, 0.15), False, rp, 2)
    wp = pts(wpm)
    if len(wp) > 1:
        rng = random.Random(seed)
        # a hand-inked line: hard ink shadow, then the tangerine stroke, slightly jittered
        jit = [(x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.6, 0.6)) for x, y in wp]
        pygame.draw.lines(surf, C.INK, False, [(x + 2, y + 2) for x, y in jit], 4)
        pygame.draw.lines(surf, C.TANGERINE, False, jit, 4)
    for x, y in wp[:: max(1, len(wp) // 12)] + wp[-1:]:
        pygame.draw.circle(surf, C.INK, (int(x), int(y)), 5)
        pygame.draw.circle(surf, C.BRASS, (int(x), int(y)), 3)
    n = len(errs or [])
    for i, e in enumerate(errs or []):
        if e:
            x = plot.x + (i + 0.5) / n * plot.w
            y = plot.bottom - 10
            s = 5 + min(3, e)
            pygame.draw.line(surf, C.SIGNAL, (x - s, y - s), (x + s, y + s), 3)
            pygame.draw.line(surf, C.SIGNAL, (x - s, y + s), (x + s, y - s), 3)
    surf.set_clip(old)


# ------------------------------------------------------------------ misc
def title_block(surf, title: str, sub: str | None = None, pos=(48, 30), size: int = 44, color=C.BRASS,
                underline=C.TANGERINE, seed: int = 3) -> pygame.Rect:
    """A Bungee heading with an ink drop shadow and a marker underline, optional sub line."""
    size = fonts.fit_size(title, size, C.W - pos[0] - 40, "title")
    r = fonts.draw(surf, title, pos, size, color, "title", shadow=C.INK, shadow_offset=(0, 4))
    if underline:
        D.scribble_underline(surf, r.x + 2, r.right - 6, r.bottom + 2, underline, seed=seed)
    if sub:
        fonts.draw(surf, sub, (pos[0] + 2, r.bottom + 12), 24, C.SMOKE, "ui")
    return r


def lesson_keys_label(i: int, layout) -> str:
    les = TR.LESSONS[i]
    keys = TR.lesson_keys(les, layout)
    if keys:
        return " ".join(k.upper() for k in keys)
    return ""


def lesson_section(i: int) -> str:
    """Where a lesson sits on the course map: home row, top row, bottom row, texts."""
    if i < 5:
        return "home"
    if i < 10:
        return "top"
    if i < 15:
        return "bottom"
    return "text"


def clock(app) -> float:
    """The typing clock: ``app.now`` (unclamped real seconds) when the core has it."""
    v = getattr(app, "now", None)
    return float(v) if isinstance(v, (int, float)) else app.time


def num(v, default=0.0) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return f if f == f and abs(f) != float("inf") else default


def lesson_rec(save, les_id: str) -> dict:
    """A lesson record that is always a dict with numeric stars / wpm / acc."""
    recs = save["lessons"] if isinstance(save["lessons"], dict) else {}
    r = recs.get(les_id)
    if not isinstance(r, dict):
        return {}
    return {"stars": int(max(0, min(3, num(r.get("stars"))))), "wpm": num(r.get("wpm")), "acc": num(r.get("acc"))}


def history(save, kind: str | None = None) -> list:
    """History entries that are usable (dicts with numeric wpm and acc)."""
    h = save["history"] if isinstance(save["history"], list) else []
    out = [r for r in h if isinstance(r, dict) and isinstance(r.get("wpm"), (int, float))
           and isinstance(r.get("acc"), (int, float))]
    return [r for r in out if kind is None or r.get("kind") == kind]


def pbs(save) -> dict:
    p = save["pbs"] if isinstance(save["pbs"], dict) else {}
    return {k: v for k, v in p.items() if isinstance(v, dict) and isinstance(v.get("wpm"), (int, float))
            and isinstance(v.get("acc", 0), (int, float))}


def safe_describe(r: dict) -> str:
    try:
        return describe(r)
    except (KeyError, TypeError, ValueError):
        return str(r.get("lang", ""))


def lesson_unlocked(app, i: int) -> bool:
    """``practice.lesson_unlocked`` (first lesson, --unlock-all, or a star in the previous one),
    tolerant of damaged records."""
    if i == 0 or getattr(app.args, "unlock_all", False):
        return True
    return lesson_rec(app.save, TR.LESSONS[i - 1].id).get("stars", 0) > 0


def course_progress(save) -> tuple:
    done = sum(1 for les in TR.LESSONS if lesson_rec(save, les.id).get("stars"))
    stars = sum(lesson_rec(save, les.id).get("stars", 0) for les in TR.LESSONS)
    return done, stars


def next_lesson(app) -> int:
    """The first unlocked lesson without stars (the one the course suggests), else the last."""
    for n, les in enumerate(TR.LESSONS):
        if not lesson_rec(app.save, les.id).get("stars") and lesson_unlocked(app, n):
            return n
    return len(TR.LESSONS) - 1


def default_lesson(app) -> int:
    """Selection when opening the course: the last unlocked lesson (as the terminal)."""
    sel = 0
    for i in range(len(TR.LESSONS)):
        if lesson_unlocked(app, i):
            sel = i
    return sel


def tip_index() -> int:
    return random.randrange(5)


def tg_or(key: str, fallback: str) -> str:
    s = tg(key)
    return s if s and s != key else fallback
