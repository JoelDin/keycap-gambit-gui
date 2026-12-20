"""Learn to type: the course as a board-game path of keycaps (the terminal ``CourseScreen``).

Twenty-two lessons in four rows (home row, top row, bottom row, words & texts) joined by a
road; the knight (our gambit) waits on the lesson the course suggests next. The card on the
right is the terminal's detail column: title, tip, new keys with their fingers, goal, best
mark. Arrows move on the map, Tab / Shift+Tab walk the course in order, Enter starts, Esc goes
home with "learn" selected.
"""

from __future__ import annotations

import math

import pygame

from keycap_gambit import trainer as TR

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, design_from_save
from ..ui.particles import Particles
from ..ui.tween import Spring, ease, wobble
from ..ui.widgets import Button
from . import school_common as S
from .base import Scene

NODE_W, NODE_H = 76, 72
COL_X0, COL_DX = 84, 103
ROW_Y = (216, 336, 456, 576)
# (row, column) of each lesson on the map: a serpentine, one row per section
_ROWS = [(0, [1, 2, 3, 4, 5]), (1, [5, 4, 3, 2, 1]), (2, [1, 2, 3, 4, 5]), (3, [6, 5, 4, 3, 2, 1, 0])]
SECTIONS = ("home", "top", "bottom", "text")
GLYPHS = {"words": "abc", "caps": "Aa", "punct": "¿?!", "accents": "áü", "numbers": "123"}
ICON_OF = {"rhythm": "metronome", "exam": "trophy"}


def node_positions() -> list:
    out = []
    for row, cols in _ROWS:
        for c in cols:
            out.append((COL_X0 + c * COL_DX, ROW_Y[row]))
    return out[:len(TR.LESSONS)]


def _bezier(p0, p1, p2, p3, n=18) -> list:
    pts = []
    for i in range(n + 1):
        u = i / n
        a = (1 - u) ** 3
        b = 3 * (1 - u) ** 2 * u
        c = 3 * (1 - u) * u * u
        d = u ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


def road_segments(pos: list) -> list:
    """Polyline of the road between lesson i and i+1 (straight in a row, a U-turn between rows)."""
    segs = []
    for i in range(len(pos) - 1):
        a, b = pos[i], pos[i + 1]
        if abs(a[1] - b[1]) < 1:
            segs.append([a, b])
        else:
            side = 1 if a[0] >= 400 else -1
            out = 74 * side
            segs.append(_bezier(a, (a[0] + out, a[1] + 4), (b[0] + out + (b[0] - a[0]) * 0.4, b[1] - 4), b))
    return segs


class CourseScene(Scene):
    palette = "school"
    music = "menu"
    key_sounds = True

    def __init__(self, app, select: int | None = None):
        super().__init__(app)
        self.layout = S.layout_of(app.save)
        self.n = len(TR.LESSONS)
        self.index = S.default_lesson(app) if select is None else max(0, min(self.n - 1, select))
        self.pos = node_positions()
        self.segs = road_segments(self.pos)
        self.next = S.next_lesson(app)
        self.tip = S.tip_index()
        self.lifts = [Spring(0.0, 420, 22) for _ in range(self.n)]
        self.pops = [Spring(0.0, 300, 16) for _ in range(self.n)]
        self.shakes = [Spring(0.0, 700, 14) for _ in range(self.n)]
        self.card_in = Spring(0.0, 260, 22)
        self.card_in.target = 1.0
        self.card_pop = Spring(1.0, 520, 20)
        self.knight = Spring(0.0, 260, 18)
        self.fx = Particles()
        self.start_btn = Button(pygame.Rect(846, 586, 364, 58), "", "start", face=C.BRASS, hot_face=C.TANGERINE,
                                size=28, kind="title", audio=None)
        self.hover = None
        self.mini = KeyboardView(design_from_save(app.save, self.layout), pygame.Rect(0, 0, 372, 150), art=False,
                                 frow=False, shadow=5, legends=True)
        self.mini.set_colors(S.finger_key_colors(self.layout))
        self._refresh_texts()

    # ------------------------------------------------------------ data
    def unlocked(self, i: int) -> bool:
        return S.lesson_unlocked(self.app, i)

    def rec(self, i: int) -> dict:
        return self.app.save["lessons"].get(TR.LESSONS[i].id, {})

    def _refresh_texts(self) -> None:
        i = self.index
        les = TR.LESSONS[i]
        self.title = S.lesson_title(i, self.layout)
        self.tip_text = S.lesson_tip(i, self.layout)
        self.goal = t("co.goal", acc=int(les.min_acc * 100), w2=les.goal2, w3=les.goal3)
        self.new_keys = TR.lesson_keys(les, self.layout)
        self.start_btn.label = t("ts.start") + "  ⏎"
        self.start_btn.enabled = self.unlocked(i)
        if hasattr(self, "mini"):
            codes = []
            for kch in self.new_keys:
                codes += S.stroke_codes(self.layout, kch)[-1:]
            self.mini.set_targets(codes)
            self.mini.dim = 0.0 if self.unlocked(i) else 0.55

    # ------------------------------------------------------------ actions
    def select(self, i: int, sound: bool = True) -> None:
        i = max(0, min(self.n - 1, i))
        if i != self.index:
            self.index = i
            self.card_pop.value = 0.95
            self._refresh_texts()
            if sound:
                self.app.audio.play("select")

    def open(self, i: int | None = None) -> None:
        i = self.index if i is None else i
        app = self.app
        if not self.unlocked(i):
            app.audio.play("error")
            app.toast(t("co.locked"), "error")
            self.shakes[i].push(900)
            return
        app.audio.play("confirm")
        from .lesson import LessonScene
        x, y = self.pos[i]
        self.fx.burst((x, y), 10, "cap", letters=S.lesson_keys_label(i, self.layout).replace(" ", "") or "ASDF",
                      colors=[C.CREAM, C.BRASS, C.MINT], speed=(120, 320), life=(0.4, 0.8))
        app.goto(LessonScene(app, i), "ink", origin=(x, y))

    def back(self) -> None:
        from . import go_menu
        self.app.audio.play("back")
        go_menu(self.app, select="learn")

    def move_dir(self, dx: int, dy: int) -> None:
        """Spatial navigation on the map: the nearest lesson in that direction."""
        x0, y0 = self.pos[self.index]
        best, best_s = None, 1e9
        for i, (x, y) in enumerate(self.pos):
            if i == self.index:
                continue
            ddx, ddy = x - x0, y - y0
            along = ddx * dx + ddy * dy
            if along <= 0:
                continue
            across = abs(ddx * dy) + abs(ddy * dx)
            s = along + across * 2.2
            if s < best_s:
                best, best_s = i, s
        if best is not None:
            self.select(best)

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        if key == "ESC":
            self.back()
        elif key == "LEFT":
            self.move_dir(-1, 0)
        elif key == "RIGHT":
            self.move_dir(1, 0)
        elif key == "UP":
            self.move_dir(0, -1)
        elif key == "DOWN":
            self.move_dir(0, 1)
        elif key == "TAB":
            self.select((self.index + 1) % self.n)
        elif key == "BTAB":
            self.select((self.index - 1) % self.n)
        elif key in ("HOME", "PGUP"):
            self.select(0)
        elif key in ("END", "PGDN"):
            self.select(self.n - 1)
        elif key == "ENTER":
            self.open()

    def on_text(self, ch):
        if ch == " ":
            self.open()

    def node_at(self, pos) -> int | None:
        for i, (x, y) in enumerate(self.pos):
            if abs(pos[0] - x) <= NODE_W // 2 + 4 and abs(pos[1] - y) <= NODE_H // 2 + 4:
                return i
        return None

    def on_mouse(self, kind, pos, button):
        act = self.start_btn.handle_mouse(kind, pos, button)
        if act == "start":
            self.open()
            return
        i = self.node_at(pos)
        if kind == "move":
            self.hover = i
            if i is not None:
                self.select(i)
        elif kind == "up" and button == 1 and i is not None:
            self.select(i, sound=False)
            self.open(i)
        elif kind == "up" and button == 3:
            self.back()
        elif kind == "wheel":
            self.select(self.index - button)

    # ------------------------------------------------------------ frame
    def update(self, dt):
        for i in range(self.n):
            self.lifts[i].target = 1.0 if i == self.index else 0.0
            self.lifts[i].update(dt)
            if self.age > 0.05 + i * 0.03:
                self.pops[i].target = 1.0
            self.pops[i].update(dt)
            self.shakes[i].update(dt)
        self.card_in.update(dt)
        self.card_pop.update(dt)
        if self.age > 0.05 + self.next * 0.03 + 0.2:
            self.knight.target = 1.0
        self.knight.update(dt)
        self.start_btn.selected = self.unlocked(self.index)
        self.start_btn.update(dt)
        self.fx.update(dt)
        self.mini.update(dt)

    def draw(self, surf):
        done, stars = S.course_progress(self.app.save)
        S.title_block(surf, t("co.title"), None, (44, 22), 40, seed=11)
        fonts.draw(surf, t("co.progress", done=done, total=self.n, stars=stars, max=3 * self.n), (48, 84), 26,
                   C.BRASS, "ui")
        self._draw_sections(surf)
        self._draw_road(surf)
        for i in range(self.n):
            self._draw_node(surf, i)
        self._draw_knight(surf)
        self._draw_card(surf)
        self._draw_house_tip(surf)
        self.fx.draw(surf)
        S.hint_row(surf, t("co.hint").replace("↑↓", "←↑↓→"), (48, C.H - 14), "bottomleft", 20)

    # ------------------------------------------------------------ pieces
    def _draw_sections(self, surf) -> None:
        for row, sec in enumerate(SECTIONS):
            y = ROW_Y[row] - 64
            xs = [COL_X0 + c * COL_DX for c in _ROWS[row][1]]
            x = min(xs) - NODE_W // 2
            label = tg("sc.sec." + sec)
            r = fonts.draw(surf, label, (x, y), 17, C.shade(C.MINT, 0.85), "title")
            D.dashed_line(surf, C.shade(C.TEAL, 0.8), (r.right + 10, r.centery), (max(xs) + NODE_W // 2, r.centery),
                          4, 6, 2)

    def _draw_road(self, surf) -> None:
        reach = self.next
        for seg in self.segs:
            pygame.draw.lines(surf, C.INK, False, [(x + 3, y + 4) for x, y in seg], 12)
        for i, seg in enumerate(self.segs):
            done = i < reach
            pygame.draw.lines(surf, C.shade(C.LACQUER, 1.1), False, seg, 10)
            if done:
                pygame.draw.lines(surf, C.BRASS, False, seg, 5)
            else:
                for a, b in zip(seg, seg[1:]):
                    D.dashed_line(surf, C.shade(C.SMOKE, 0.85), a, b, 6, 6, 2)

    def _draw_node(self, surf, i: int) -> None:
        k = self.pops[i].value
        if k < 0.03:
            return
        x, y = self.pos[i]
        x += self.shakes[i].value * 0.012
        lift = self.lifts[i].value
        unlocked = self.unlocked(i)
        rec = self.rec(i)
        stars = rec.get("stars", 0)
        sel = i == self.index
        w, h = int(NODE_W * k), int(NODE_H * k)
        r = pygame.Rect(0, 0, w, h)
        r.center = (int(x), int(y - 5 * lift))
        if not unlocked:
            face, ink = C.shade(C.PLUM, 0.95), C.SMOKE
        elif sel:
            face, ink = C.BRASS, C.INK
        elif i == self.next and not stars:
            face, ink = C.mix(C.CREAM, C.TANGERINE, 0.28), C.INK
        else:
            face, ink = C.CREAM, C.INK
        if i == self.next and unlocked and not stars:
            pulse = 0.5 + 0.5 * math.sin(self.age * 4.0)
            ring = r.inflate(14 + int(pulse * 6), 14 + int(pulse * 6))
            pygame.draw.rect(surf, C.TANGERINE, ring, 3, 12)
        fr = D.keycap(surf, r, face, None, depth=max(4, int(8 * k)), shadow=4 + int(2 * lift), radius=7)
        if k < 0.6:
            return
        les = TR.LESSONS[i]
        num = str(i + 1)
        if not unlocked:
            fonts.draw(surf, num, (fr.x + 6, fr.y + 3), 16, C.SMOKE, "title")
            D.icon(surf, "lock", (fr.centerx + 4, fr.centery + 4), 30, C.shade(C.SMOKE, 0.9))
        else:
            fonts.draw(surf, num, (fr.x + 6, fr.y + 3), 16, C.shade(ink, 1.0) if ink != C.INK else C.PLUM, "title")
            if les.kind == "keys":
                label = S.lesson_keys_label(i, self.layout)
                size = fonts.fit_size(label, 26, fr.w - 10, "title", 12)
                fonts.draw(surf, label, (fr.centerx, fr.centery + 7), size, ink, "title", "center")
            elif les.kind in ICON_OF:
                D.icon(surf, ICON_OF[les.kind], (fr.centerx + 2, fr.centery + 6), 34)
            else:
                g = GLYPHS.get(les.kind, "")
                fonts.draw(surf, g, (fr.centerx, fr.centery + 7), 24, ink, "title", "center")
        # stars under the node
        if unlocked:
            S.draw_stars_row(surf, (x, y + NODE_H // 2 + 14), stars, 8.5, 3)

    def _draw_knight(self, surf) -> None:
        k = self.knight.value
        if k < 0.05:
            return
        i = self.next
        x, y = self.pos[i]
        hop = abs(math.sin(self.age * 2.6)) * 7
        kx = x + NODE_W // 2 + 2
        base = y - NODE_H // 2 + 4 - 5 * self.lifts[i].value
        top = base - 14 - hop - (1 - k) * 60
        shadow_w = 22 - hop * 1.2
        pygame.draw.ellipse(surf, C.INK, (kx - shadow_w / 2, base, shadow_w, 6))
        D.icon(surf, "knight", (kx, top), 36, C.BRASS, angle=wobble(self.age, 3.0, 1.5) * 6)

    def _draw_card(self, surf) -> None:
        k = self.card_in.value
        i = self.index
        les = TR.LESSONS[i]
        unlocked = self.unlocked(i)
        base = pygame.Rect(820, 34, 416, 626)
        r = base.move(int((1 - k) * 480), 0)
        pk = self.card_pop.value
        if pk < 0.999:
            rr = pygame.Rect(0, 0, int(r.w * pk), int(r.h * pk))
            rr.center = r.center
            r = rr
        D.panel(surf, r, fill=C.CREAM, shadow=7, radius=7, header=tg("sc.lesson", n=i + 1),
                header_fill=C.shade(C.TEAL, 0.62) if unlocked else C.PLUM)
        if pk < 0.98:
            return
        x = r.x + 22
        w = r.w - 44
        y = r.y + 54
        # title
        lines = fonts.wrap(self.title, 26, w, "title")[:2]
        for ln in lines:
            fonts.draw(surf, ln, (x, y), 26, C.INK, "title")
            y += 32
        # stars + best
        rec = self.rec(i)
        stars = rec.get("stars", 0)
        S.draw_stars_row(surf, (x + 52, y + 22), stars, 15, 6, empty=C.shade(C.CREAM, 0.82))
        best = t("co.best", wpm=rec.get("wpm", 0), acc=rec.get("acc", 0)) if rec else tg("sc.best_none")
        best_lines = fonts.wrap(best, 22, w - 124)
        for n, ln in enumerate(best_lines[:2]):
            fonts.draw(surf, ln, (x + 118, y + 22 + (n - (len(best_lines[:2]) - 1) / 2) * 20), 22,
                       C.shade(C.PLUM, 1.2) if rec else C.SMOKE, "ui", "midleft")
        y += 54
        pygame.draw.line(surf, C.shade(C.CREAM, 0.8), (x, y), (x + w, y), 2)
        y += 12
        # the tip
        tip_lines = fonts.wrap(self.tip_text, 23, w)
        max_tip = 7 if les.kind != "keys" else 5
        for ln in tip_lines[:max_tip]:
            fonts.draw(surf, ln, (x, y), 23, C.INK, "ui")
            y += 23
        y += 10
        # new keys with their fingers
        keys = self.new_keys
        if keys and len(keys) <= 4:
            fonts.draw(surf, tg("sc.new_keys"), (x, y), 20, C.SMOKE, "ui")
            y += 24
            for kch in keys:
                f = self.layout.finger(kch)
                cap = pygame.Rect(x, y, 46, 44)
                D.keycap(surf, cap, S.finger_face(f), kch.upper(), C.INK, depth=6, size=22, kind="title", shadow=3)
                fonts.draw_cap(surf, "→ " + S.finger_name(f), x + 58, y + 18, 22, C.INK, "ui")
                y += 50
        elif keys:
            cx = x
            for kch in keys:
                f = self.layout.finger(kch)
                D.keycap(surf, pygame.Rect(cx, y, 34, 36), S.finger_face(f), kch.upper(), C.INK, depth=5, size=18,
                         kind="title", shadow=2)
                cx += 38
            y += 46
        # the board with every key in its finger's ink (new keys lit)
        gy = r.bottom - 76 - 34
        kb_top = y + 4
        kb_h = min(150, gy - 40 - kb_top)
        if kb_h > 70:
            want = pygame.Rect(r.x + 20, kb_top, r.w - 40, kb_h)
            if want != self.mini.area:
                self.mini.set_rect(want)
            self.mini.draw(surf)
        # goal / locked
        if not unlocked:
            D.icon(surf, "lock", (x + 14, gy - 22), 26, C.SIGNAL)
            for n, ln in enumerate(fonts.wrap(t("co.locked"), 22, w - 36)[:2]):
                fonts.draw(surf, ln, (x + 34, gy - 32 + n * 20), 22, C.shade(C.SIGNAL, 0.8), "ui", "midleft")
        goal_lines = fonts.wrap(self.goal, 20, w)
        for n, ln in enumerate(goal_lines[:2]):
            fonts.draw(surf, ln, (x, gy + n * 18 - (len(goal_lines[:2]) - 1) * 18), 20, C.shade(C.PLUM, 1.15), "ui")
        if les.min_wpm:
            pass
        btn = self.start_btn
        btn.rect.x = r.x + 22
        btn.rect.y = r.bottom - 76
        btn.rect.w = r.w - 44
        btn.draw(surf)

    def _draw_house_tip(self, surf) -> None:
        k = ease("out_back", (self.age - 0.5) / 0.45)
        if k <= 0:
            return
        text = t(f"co.tip{self.tip}")
        lines = len(fonts.wrap(text, 18, 310))
        r = pygame.Rect(0, 0, 340, 22 * lines + 30)
        r.bottomleft = (448, C.H - 6 + int((1 - k) * 60))
        D.sticker(surf, r, fill=C.mix(C.MINT, C.CREAM, 0.55), angle=-1.6 + math.sin(self.age * 0.9) * 0.4,
                  text=text, size=18, color=C.INK, shadow=4)


def open_learn(app) -> None:
    app.goto(CourseScene(app))


DEBUG_SCENES = {"learn": lambda app: CourseScene(app)}
