"""A lesson of the course (the terminal ``LessonScreen``): intro, drills, results with stars.

Same rules as the terminal: the exercises come from ``trainer.lesson_exercises``, each one is a
``trainer.Drill`` (the caret only moves on the right key), the lesson result is
``trainer.combine`` and the record is written to ``save["lessons"]`` exactly like the terminal
does. Tab shows / hides the keyboard (``practice.show_kb``), Esc goes back to the course.

The exercise is printed on a strip of cream paper in JetBrains Mono; under it, your keyboard
with every key in its finger's ink, the next key lit and the finger to use spelled out.
"""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import trainer as TR

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save
from ..ui.particles import Particles
from ..ui.tween import Spring, ease
from ..ui.widgets import Button, Row
from . import school_common as S
from .base import Scene

MONO = 30
LINE_H = 50
PAPER = pygame.Rect(90, 104, 1100, 186)
KB_RECT = pygame.Rect(200, 352, 880, 318)
INTRO_KB = pygame.Rect(230, 380, 820, 290)


def prefs(app) -> dict:
    return app.save["practice"]


class LessonScene(Scene):
    palette = "school"
    music = None
    key_sounds = True

    def __init__(self, app, index: int, rng: random.Random | None = None):
        super().__init__(app)
        self.index = index
        self.lesson = TR.LESSONS[index]
        self.layout = S.layout_of(app.save)
        self.texts = TR.lesson_exercises(index, self.layout, app.typing_lang, rng or random.Random())
        self.drills: list = []
        self.ex = 0
        self.state = "intro"
        self.result = None
        self.new_record = False
        self.title = S.lesson_title(index, self.layout)
        self.tip = S.lesson_tip(index, self.layout)
        self.goal = t("co.goal", acc=int(self.lesson.min_acc * 100), w2=self.lesson.goal2, w3=self.lesson.goal3)
        self.new_keys = TR.lesson_keys(self.lesson, self.layout)
        self.kb = KeyboardView(design_from_save(app.save, self.layout), INTRO_KB, shadow=7)
        self.kb.set_colors(S.finger_key_colors(self.layout))
        self.fx = Particles()
        self.cw = fonts.measure("M", MONO, "mono")[0]
        self.cols = max(20, (PAPER.w - 64) // self.cw)
        self.caret_x = Spring(0.0, 900, 40)
        self.caret_y = Spring(0.0, 900, 40)
        self.scroll = Spring(0.0, 260, 26)
        self.stamps: dict = {}           # text index -> time it was typed (stamp-in pop)
        self.wrong_t = -9.0
        self.state_t = 0.0
        self.paper_in = Spring(0.0, 300, 22)
        self.paper_in.target = 1.0
        self.stamp_k = Spring(0.0, 420, 16)
        self.start_btn = Button(pygame.Rect(904, 290, 270, 58), t("ts.start") + "  ⏎", "start", face=C.BRASS,
                                hot_face=C.TANGERINE, size=26, kind="title")
        self.start_btn.selected = True
        self.next_btn = Button(pygame.Rect(0, 0, 330, 52), "", "next", face=C.BRASS, hot_face=C.TANGERINE, size=24)
        self.next_btn.selected = True
        self.buttons = None
        self.star_springs = [Spring(0.0, 360, 13) for _ in range(3)]
        self.star_times = []
        self.result_t = 0.0
        self.wpm_roll = S.Roller(0)
        self.acc_roll = S.Roller(0)
        self.pips = [Spring(0.0, 420, 16) for _ in self.texts]
        self._layout_kb()

    # ------------------------------------------------------------ helpers
    @property
    def now(self) -> float:
        return self.app.time

    def show_kb(self) -> bool:
        return prefs(self.app).get("show_kb", True)

    def _layout_kb(self) -> None:
        rect = INTRO_KB if self.state == "intro" else KB_RECT
        if rect != self.kb.area:
            self.kb.set_rect(rect)

    def enter(self):
        self.app.audio.keys.select_prefs(self.app.save["practice"], self.layout)

    # ------------------------------------------------------------ flow
    def start_drill(self) -> None:
        self.app.audio.play("confirm")
        self.drills.append(TR.Drill(self.texts[self.ex]))
        self.state = "drill"
        self.state_t = self.age
        self.stamps.clear()
        self.scroll.snap(0.0)
        self.stamp_k.snap(0.0)
        self._layout_kb()
        self._sync_caret(snap=True)

    def finish(self) -> None:
        """Exactly the terminal's ``LessonScreen.finish``: combine, record, save."""
        app = self.app
        self.result = TR.combine(self.drills, self.lesson)
        self.state = "result"
        self.state_t = self.age
        rec = app.save["lessons"].get(self.lesson.id, {})
        acc = round(self.result.accuracy * 100, 1)
        if self.result.stars:
            self.new_record = self.result.wpm > rec.get("wpm", 0)
            app.save["lessons"][self.lesson.id] = {
                "stars": max(self.result.stars, rec.get("stars", 0)),
                "wpm": max(self.result.wpm, rec.get("wpm", 0)),
                "acc": max(acc, rec.get("acc", 0)),
            }
            app.audio.play("win")
        else:
            app.audio.play("lose")
        app.save.write()
        self._setup_result()

    def _setup_result(self) -> None:
        r = self.result
        ok = r.stars > 0
        if ok:
            self.app.palette.set("results")
        self.result_t = 0.0
        self.star_times = [0.55 + 0.38 * i for i in range(r.stars)]
        self.wpm_roll = S.Roller(r.wpm, 0, 0.9, 0.25)
        self.acc_roll = S.Roller(r.accuracy * 100, 0, 0.9, 0.35)
        has_next = ok and self.index + 1 < len(TR.LESSONS)
        if has_next:
            items = [("next", tg("sc.btn.next") + "  ⏎", {"face": C.BRASS, "hot_face": C.TANGERINE}),
                     ("retry", tg("sc.btn.retry") + "  R"), ("course", tg("sc.btn.course") + "  Esc")]
            widths = 250
        else:
            first = ("course", tg("sc.btn.course") + "  ⏎") if ok else ("retry", tg("sc.btn.retry") + "  ⏎")
            rest = [("retry", tg("sc.btn.retry") + "  R"), ("course", tg("sc.btn.course") + "  Esc")]
            items = [(first[0], first[1], {"face": C.BRASS, "hot_face": C.TANGERINE})] + \
                [it for it in rest if it[0] != first[0]]
            widths = 250
        n = len(items)
        total = n * widths + (n - 1) * 16
        self.buttons = Row(items, (C.W // 2 - total // 2, 604), width=widths, item_h=56, gap=16,
                           audio=self.app.audio, size=24)

    def result_action(self, act: str) -> None:
        app = self.app
        if act == "next":
            app.goto(LessonScene(app, self.index + 1), "keys")
        elif act == "retry":
            app.audio.play("confirm")
            app.goto(LessonScene(app, self.index), "ink", origin=(C.W // 2, C.H // 2))
        elif act == "course":
            self.back()

    def primary(self) -> None:
        """Enter on the results, like the terminal: next lesson, back to the course or retry."""
        r = self.result
        if r.stars and self.index + 1 < len(TR.LESSONS):
            self.result_action("next")
        elif r.stars:
            from .learn import CourseScene
            self.app.goto(CourseScene(self.app, self.index))
        else:
            self.result_action("retry")

    def back(self) -> None:
        from .learn import CourseScene
        self.app.audio.play("back")
        self.app.goto(CourseScene(self.app, self.index), "keys")

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        app = self.app
        if key == "ESC":
            self.back()
            return
        if key == "TAB":
            prefs(app)["show_kb"] = not self.show_kb()
            app.save.write()
            app.audio.play("select")
            return
        if self.state == "intro":
            if key == "ENTER":
                self.start_drill()
        elif self.state == "between":
            if key == "ENTER":
                self.start_drill()
        elif self.state == "result":
            if self.result_t < 0.35:
                return
            if key in ("LEFT", "RIGHT"):
                self.buttons.handle_key(key)
            elif key == "ENTER":
                if self.buttons.index == 0:
                    self.buttons.activate()
                    self.primary()
                else:
                    act = self.buttons.handle_key(key)
                    if act:
                        self.result_action(act)

    def on_text(self, ch):
        if self.state == "between":
            if ch == " " and self.age - self.state_t > 0.3:
                self.start_drill()
            return
        if self.state == "result":
            if ch in ("r", "R") and self.result_t > 0.35:
                self.result_action("retry")
            elif ch == " " and self.result_t > 0.35:
                self.on_key("ENTER", None)
            return
        if self.state != "drill":
            return
        self.type_char(ch, self.now)

    def type_char(self, ch: str, now: float) -> str:
        """Feed one typed character to the current drill (also used by tests and the harness)."""
        app = self.app
        d = self.drills[-1]
        expected = d.expected
        pos = d.pos
        res = d.type(ch, now)
        if res == "wrong":
            code = code_for(ch, self.layout)
            if code in app.held_codes:
                self.kb.press(code, wrong=True)
            else:
                self.kb.tap(code, wrong=True)
            self.wrong_t = self.age
            if app.save["error_sound"]:
                app.audio.play("error", 0.35, min_gap=0.08)
            cx, cy = self.caret_x.value, self.caret_y.value
            self.fx.burst((cx + self.cw / 2, cy), 1, "letter", letters=ch if ch.strip() else "·", colors=[C.SIGNAL],
                          speed=(70, 150), angle=(-125, -55), gravity=900, life=(0.45, 0.6), size=(24, 26),
                          spin=(-200, 200))
        else:
            code = code_for(expected, self.layout) if expected else None
            if code:
                self.kb.flash(code, C.MINT, 0.28)
                if code not in app.held_codes:
                    self.kb.tap(code)
                    self.kb.flash(code, C.MINT, 0.28)
            self.stamps[pos] = self.age
        if res == "done":
            self.ex += 1
            self.pips[self.ex - 1].kick(0.6)
            self._burst_done()
            if self.ex >= len(self.texts):
                self.finish()
            else:
                self.state = "between"
                self.state_t = self.age
                self.stamp_k.snap(0.0)
                self.stamp_k.target = 1.0
                app.audio.play("chips", 0.7)
        self._sync_caret()
        return res

    def _burst_done(self) -> None:
        x = PAPER.centerx
        y = PAPER.centery
        self.fx.burst((x, y), 14, "cap", letters=S.lesson_keys_label(self.index, self.layout).replace(" ", "")
                      or "ASDFJKL", colors=[C.CREAM, C.MINT, C.BRASS], speed=(180, 420), angle=(-160, -20),
                      life=(0.6, 1.0), size=(16, 24))
        self.app.fx.pulse(0.4)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.kb.press(code)
        else:
            self.kb.release(code)

    def on_mouse(self, kind, pos, button):
        if self.state == "intro":
            if self.start_btn.handle_mouse(kind, pos, button) == "start":
                self.start_drill()
        elif self.state == "between":
            if self.next_btn.handle_mouse(kind, pos, button) == "next":
                self.start_drill()
        elif self.state == "result" and self.buttons is not None and self.result_t > 0.35:
            act = self.buttons.handle_mouse(kind, pos, button)
            if act:
                if act == self.buttons.ids[0]:
                    self.primary()
                else:
                    self.result_action(act)
        if kind == "up" and button == 3:
            self.back()

    # ------------------------------------------------------------ geometry of the text
    def _lines(self, d) -> list:
        return S.wrap_indices(d.text, self.cols)

    def _cur_line(self, lines, pos) -> int:
        return next((n for n, (a, b) in enumerate(lines) if a <= pos < b), len(lines) - 1)

    def _char_xy(self, lines, i) -> tuple:
        ln = self._cur_line(lines, i)
        a, _b = lines[ln]
        return ln, PAPER.x + 32 + (i - a) * self.cw

    def _sync_caret(self, snap: bool = False) -> None:
        if not self.drills:
            return
        d = self.drills[-1]
        lines = self._lines(d)
        pos = min(d.pos, len(d.text) - 1)
        ln, x = self._char_xy(lines, pos)
        if d.done:
            x += self.cw
        first = max(0, ln - 1)
        self.scroll.target = first
        y = ln * LINE_H
        self.caret_x.target = x
        self.caret_y.target = y
        if snap:
            self.caret_x.snap()
            self.caret_y.snap()
            self.scroll.snap()

    # ------------------------------------------------------------ frame
    def update(self, dt):
        self.kb.update(dt)
        self.fx.update(dt)
        self.caret_x.update(dt)
        self.caret_y.update(dt)
        self.scroll.update(dt)
        self.paper_in.update(dt)
        self.stamp_k.update(dt)
        for i, p in enumerate(self.pips):
            p.target = 1.0 if i < self.ex else 0.0
            p.update(dt)
        self.start_btn.update(dt)
        self.next_btn.update(dt)
        d = self.drills[-1] if self.drills else None
        if self.state == "intro":
            codes = []
            for kch in self.new_keys:
                codes += S.stroke_codes(self.layout, kch)
            self.kb.set_targets(codes)
        elif self.state == "drill" and d is not None:
            self.kb.set_targets(S.stroke_codes(self.layout, d.expected))
        else:
            self.kb.set_targets(())
        if self.state == "result":
            self.result_t += dt
            for n, at in enumerate(self.star_times):
                sp = self.star_springs[n]
                if at is not None and self.result_t >= at:
                    self.star_times[n] = None
                    sp.value = 0.0
                    sp.target = 1.0
                    sp.velocity = 9.0
                    self._star_land(n)
                sp.update(dt)
            self.wpm_roll.update(dt)
            self.acc_roll.update(dt)
            if self.buttons is not None:
                self.buttons.update(dt)

    def _star_land(self, n: int) -> None:
        app = self.app
        app.audio.play(f"tick{4 + n * 3}", 0.9)
        app.audio.play("chips", 0.5 + 0.2 * n)
        cx, cy = self._star_center(n)
        self.fx.burst((cx, cy), 10 + 4 * n, "letter", letters="★", colors=[C.BRASS, C.CREAM], speed=(140, 380),
                      life=(0.5, 1.0), size=(16, 26), gravity=700)
        self.fx.burst((cx, cy), 8 + 4 * n, "scrap", colors=[C.BRASS, C.MINT, C.CREAM], speed=(120, 340))
        app.fx.shake(3 + 3 * n, 0.25)
        app.fx.aberration(1.5 + n)
        if n == 2:
            app.fx.flash(0.18, (255, 240, 200))
            app.fx.pulse(0.7)

    def _star_center(self, n: int) -> tuple:
        return (C.W // 2 + (n - 1) * 116, 200 - (12 if n == 1 else 0))

    def draw(self, surf):
        self._draw_header(surf)
        if self.state == "intro":
            self._draw_intro(surf)
        elif self.state in ("drill", "between"):
            self._draw_drill(surf)
        else:
            self._draw_result(surf)
        self.fx.draw(surf)

    # ------------------------------------------------------------ header
    def _draw_header(self, surf) -> None:
        if self.state == "result":
            return
        fonts.draw(surf, tg("sc.lesson", n=self.index + 1), (54, 20), 18, C.MINT, "title")
        size = fonts.fit_size(self.title.upper(), 32, 760, "title")
        fonts.draw(surf, self.title.upper(), (52, 44), size, C.BRASS, "title", shadow=C.INK, shadow_offset=(0, 3))
        if self.state == "intro":
            return
        # exercise pips + live numbers, top right
        n = len(self.texts)
        shown = self.ex if self.state == "between" else self.ex + 1
        fonts.draw(surf, t("le.ex", i=min(shown, n), n=n), (C.W - 54, 18), 22, C.SMOKE, "ui", "topright")
        x = C.W - 54 - n * 40 + 4
        for i in range(n):
            k = self.pips[i].value
            done = i < self.ex
            cur = i == self.ex and self.state == "drill"
            face = C.mix(C.PLUM, C.MINT, max(0.0, min(1.0, k))) if not cur else C.BRASS
            r = pygame.Rect(x + i * 40, 44, 34, 34)
            sc = 1.0 + max(0.0, k - 1.0) * 0.8 if done else 1.0
            rr = r.inflate(int(r.w * (sc - 1)), int(r.h * (sc - 1)))
            D.keycap(surf, rr, face, "✓" if done else str(i + 1), C.INK if (done or cur) else C.SMOKE, depth=5,
                     size=18, shadow=3, kind="title")
        d = self.drills[-1] if self.drills else None
        if d is not None:
            wpm = d.wpm(self.now)
            acc = d.accuracy() * 100
            txt = f"{wpm:.0f} {t('rs.wpm')}  ·  {acc:.0f}%"
            fonts.draw(surf, txt, (C.W - 54 - n * 40 - 14, 61), 26, C.CREAM, "ui", "midright")

    # ------------------------------------------------------------ intro
    def _draw_intro(self, surf) -> None:
        k = self.paper_in.value
        card = pygame.Rect(90, 104 + int((1 - k) * 40), 1100, 252)
        D.panel(surf, card, fill=C.CREAM, shadow=7, radius=7)
        x, y = card.x + 28, card.y + 22
        tw = 760
        for ln in fonts.wrap(self.tip, 26, tw)[:6]:
            fonts.draw(surf, ln, (x, y), 26, C.INK, "ui")
            y += 27
        y += 10
        keys = self.new_keys
        if keys and len(keys) <= 4:
            cx = x
            for kch in keys:
                f = self.layout.finger(kch)
                D.keycap(surf, pygame.Rect(cx, y, 52, 50), S.finger_face(f), kch.upper(), C.INK, depth=7, size=26,
                         kind="title", shadow=4)
                r = fonts.draw_cap(surf, "→ " + S.finger_name(f), cx + 62, y + 21, 24, C.INK, "ui")
                cx = r.right + 34
            y += 62
        elif keys:
            cx = x
            for kch in keys:
                f = self.layout.finger(kch)
                D.keycap(surf, pygame.Rect(cx, y, 40, 42), S.finger_face(f), kch.upper(), C.INK, depth=6, size=20,
                         kind="title", shadow=3)
                cx += 46
            y += 52
        gy = card.bottom - 34
        fonts.draw(surf, self.goal, (x, gy), 22, C.shade(C.PLUM, 1.2), "ui")
        if self.lesson.min_wpm:
            fonts.draw(surf, t("le.exam_need", wpm=self.lesson.min_wpm), (x, gy - 24), 22, C.shade(C.SIGNAL, 0.8),
                       "ui")
        # a big lesson number stamped on the card
        num = str(self.index + 1)
        fonts.draw(surf, num, (card.right - 150, card.y + 70), 120, C.mix(C.CREAM, C.TEAL, 0.25), "title", "center")
        self.start_btn.rect.topleft = (card.right - 300, card.bottom - 84)
        self.start_btn.draw(surf)
        if self.show_kb():
            self.kb.draw(surf)
            S.draw_finger_legend(surf, (44, 430), 20, vertical=True)
        else:
            self._draw_kb_hidden(surf)
        S.hint_row(surf, t("le.start"))

    def _draw_kb_hidden(self, surf) -> None:
        r = pygame.Rect(0, 0, 640, 80)
        r.center = (C.W // 2, 520)
        D.panel(surf, r, fill=C.shade(C.LACQUER, 1.05), shadow=5, radius=6)
        D.hatch(surf, r.inflate(-14, -14), C.shade(C.LACQUER, 1.25), 9, 1)
        fonts.draw(surf, t("le.kb_hidden"), r.center, 24, C.SMOKE, "ui", "center")

    # ------------------------------------------------------------ drill
    def _draw_drill(self, surf) -> None:
        d = self.drills[-1]
        k = self.paper_in.value
        paper = PAPER.move(0, int((1 - k) * 30))
        inner = D.panel(surf, paper, fill=C.CREAM, shadow=7, radius=6)
        # notebook margin + faint rules
        pygame.draw.line(surf, C.mix(C.CREAM, C.SIGNAL, 0.35), (inner.x + 18, inner.y), (inner.x + 18, inner.bottom), 2)
        lines = self._lines(d)
        first = self.scroll.value
        top = paper.y + 22
        old = surf.get_clip()
        surf.set_clip(inner)
        for n in range(len(lines)):
            y = top + (n - first) * LINE_H
            if y < paper.y - LINE_H or y > paper.bottom:
                continue
            pygame.draw.line(surf, C.mix(C.CREAM, C.TEAL, 0.22), (inner.x + 24, y + LINE_H - 8),
                             (inner.right - 12, y + LINE_H - 8), 1)
        # caret block
        cx = self.caret_x.value
        cy = top + self.caret_y.value - first * LINE_H
        wrong = d.last_wrong is not None and not d.done
        if not d.done:
            shake = 0
            since = self.age - self.wrong_t
            if wrong and since < 0.25:
                shake = int(math.sin(since * 70) * 4 * (1 - since / 0.25))
            blink = 1.0 if (self.age * 2) % 1 < 0.7 or self.age - self.wrong_t < 0.6 else 0.55
            col = C.SIGNAL if wrong else C.mix(C.CREAM, C.TANGERINE, 0.85 * blink)
            pygame.draw.rect(surf, col, (int(cx) - 2 + shake, int(cy) + 2, self.cw + 4, LINE_H - 12), 0, 4)
            pygame.draw.rect(surf, C.TANGERINE if not wrong else C.shade(C.SIGNAL, 0.6),
                             (int(cx) - 2 + shake, int(cy) + LINE_H - 14, self.cw + 4, 4), 0, 2)
        faded = C.mix(C.INK, C.CREAM, 0.58)
        bad = C.shade(C.SIGNAL, 0.85)
        for n, (a, b) in enumerate(lines):
            y = top + (n - first) * LINE_H
            if y < paper.y - LINE_H or y > paper.bottom:
                continue
            x = paper.x + 32
            for i in range(a, b):
                ch = d.text[i]
                if i < d.pos:
                    col = bad if i in d.err_at else C.INK
                elif i == d.pos and not d.done:
                    col = C.CREAM if wrong else C.INK
                    if ch == " " and wrong:
                        ch = "·"
                else:
                    col = faded
                if ch != " ":
                    img = fonts.text(ch, MONO, col, "mono")
                    st = self.stamps.get(i)
                    dx = 0
                    if i == d.pos and wrong and self.age - self.wrong_t < 0.25:
                        since = self.age - self.wrong_t
                        dx = int(math.sin(since * 70) * 4 * (1 - since / 0.25))
                    if st is not None and self.age - st < 0.16:
                        p = (self.age - st) / 0.16
                        sc = 1.0 + 0.35 * (1 - ease("out_cubic", p))
                        img = pygame.transform.rotozoom(img, 0, sc)
                        surf.blit(img, img.get_rect(center=(x + self.cw // 2, y + LINE_H // 2 - 4)))
                    else:
                        surf.blit(img, (x + dx, y + 6))
                    if i < d.pos and i in d.err_at:
                        pygame.draw.line(surf, bad, (x, y + LINE_H - 13), (x + self.cw - 2, y + LINE_H - 13), 2)
                x += self.cw
        surf.set_clip(old)
        if self.state == "between":
            self._draw_between(surf, d, paper)
        # finger hint + keyboard
        if self.show_kb():
            if self.state == "drill" and d.expected:
                S.draw_finger_chips(surf, (C.W // 2, 324), self.layout, d.expected, 22)
            self.kb.draw(surf)
            S.draw_finger_legend(surf, (44, 452), 20, vertical=True)
        else:
            self._draw_kb_hidden(surf)
        S.hint_row(surf, t("le.hint"))

    def _draw_between(self, surf, d, paper) -> None:
        k = self.stamp_k.value
        if k > 0.02:
            sc = 1.0 + (1 - min(1.0, k)) * 1.4
            stamp = fonts.text_outline(tg("sc.done"), 58, C.mix(C.TEAL, C.INK, 0.15), C.CREAM, 3, "title")
            img = pygame.transform.rotozoom(stamp, -8, max(0.2, sc))
            img.set_alpha(int(235 * min(1.0, k)))
            surf.blit(img, img.get_rect(center=(paper.right - 170, paper.bottom - 50)))
        msg = t("le.ex_done", wpm=f"{d.wpm(self.now):.0f}", acc=f"{d.accuracy() * 100:.0f}")
        bar = pygame.Rect(0, 0, 760, 62)
        bar.midtop = (C.W // 2 - 150, paper.bottom + 16)
        D.panel(surf, bar, fill=C.shade(C.TEAL, 0.55), shadow=5, radius=6)
        fonts.draw(surf, msg, (bar.x + 20, bar.centery), 28, C.CREAM, "ui", "midleft")
        self.next_btn.label = t("le.continue").split(": ", 1)[-1] + "  ⏎"
        self.next_btn.rect = pygame.Rect(bar.right + 18, bar.y + 2, 330, 58)
        self.next_btn.draw(surf)

    # ------------------------------------------------------------ result
    def _draw_result(self, surf) -> None:
        r = self.result
        ok = r.stars > 0
        k = ease("out_back", min(1.0, self.result_t / 0.45))
        card = pygame.Rect(0, 0, 840, 478)
        card.midtop = (C.W // 2, 96 + int((1 - k) * 80))
        D.panel(surf, card, fill=C.CREAM, shadow=8, radius=8)
        D.hatch(surf, pygame.Rect(card.x + 10, card.y + 10, card.w - 20, 12), C.shade(C.CREAM, 0.86), 6, 2)
        # headline over the card
        head = t("le.passed") if ok else t("le.failed", acc=int(self.lesson.min_acc * 100))
        size = fonts.fit_size(head.upper(), 42, C.W - 120, "title")
        fonts.draw(surf, head.upper(), (C.W // 2, 26), size, C.BRASS if ok else C.SIGNAL, "title", "midtop",
                   shadow=C.INK, shadow_offset=(0, 4))
        sub = tg("sc.lesson", n=self.index + 1) + "  ·  " + self.title
        fonts.draw(surf, fonts.clip(sub, 22, card.w - 60), (card.centerx, card.y + 28), 22, C.shade(C.PLUM, 1.2),
                   "ui", "midtop")
        # three stars
        for n in range(3):
            cx, cy = self._star_center(n)
            cy += card.y - 96
            filled = n < len(self.star_times) and self.star_times[n] is None
            sc = self.star_springs[n].value if filled else 1.0
            S.draw_star(surf, (cx, cy), 46, False, 1.0, shadow=0, empty=C.shade(C.CREAM, 0.8))
            if filled:
                S.draw_star(surf, (cx, cy), 46, True, sc, angle=(1 - min(1.0, sc)) * 40, shadow=5)
        # numbers
        y = card.y + 168
        wx = card.x + 110
        ax = card.centerx + 70
        fonts.draw(surf, t("rs.wpm").upper(), (wx, y), 22, C.SMOKE, "title")
        fonts.draw(surf, f"{self.wpm_roll.shown:.0f}", (wx - 4, y + 22), 88, C.TANGERINE, "title",
                   shadow=C.INK, shadow_offset=(0, 5))
        fonts.draw(surf, t("rs.acc").upper(), (ax, y), 22, C.SMOKE, "title")
        fonts.draw(surf, f"{self.acc_roll.shown:.0f}%", (ax - 4, y + 22), 88,
                   C.shade(C.TEAL, 0.9) if ok else C.SIGNAL, "title", shadow=C.INK, shadow_offset=(0, 5))
        yy = card.y + 300
        if r.weak:
            label = t("le.weak", keys="").rstrip(" :")
            lr = fonts.draw(surf, label + ":", (card.x + 44, yy + 18), 22, C.shade(C.SIGNAL, 0.8), "ui", "midleft")
            cx = lr.right + 12
            for kch in r.weak:
                legend = "␣" if kch == " " else kch
                D.keycap(surf, pygame.Rect(cx, yy, 40, 40), C.mix(C.SIGNAL, C.CREAM, 0.3), legend, C.INK,
                         depth=5, size=20, kind="title", shadow=3)
                cx += 48
        # one stub per exercise, like tickets torn from a roll
        n = len(self.drills)
        if n:
            sw, gap = 236, 18
            x0 = card.centerx - (n * sw + (n - 1) * gap) // 2
            ty = card.y + 360
            for i, d in enumerate(self.drills):
                kk = ease("out_back", (self.result_t - 0.9 - i * 0.12) / 0.35)
                if kk <= 0:
                    continue
                stub = pygame.Rect(x0 + i * (sw + gap), ty + int((1 - kk) * 24), sw, 54)
                D.panel(surf, stub, fill=C.shade(C.CREAM, 0.93), shadow=3, radius=4, ticket=True, highlight=False)
                fonts.draw(surf, t("le.ex", i=i + 1, n=n), (stub.x + 18, stub.y + 6), 18, C.SMOKE, "ui")
                txt = f"{d.wpm(d.end or 0):.0f} {t('rs.wpm')}  ·  {d.accuracy() * 100:.0f}%"
                fonts.draw(surf, txt, (stub.x + 18, stub.y + 26), 24, C.INK, "ui")
        lines = [self.goal]
        if self.lesson.min_wpm:
            lines.append(t("le.exam_need", wpm=self.lesson.min_wpm))
        gy = card.bottom - 26 - 24 * (len(lines) - 1)
        for ln in lines:
            fonts.draw(surf, ln, (card.centerx, gy), 21, C.shade(C.PLUM, 1.2), "ui", "center")
            gy += 24
        if ok and self.index == len(TR.LESSONS) - 1:
            fonts.draw(surf, t("le.course_done"), (card.centerx, card.y + 318), 26, C.shade(C.TEAL, 0.8), "title",
                       "center")
        if self.new_record and self.result_t > 1.2:
            kk = ease("out_back", min(1.0, (self.result_t - 1.2) / 0.35))
            st = pygame.Rect(0, 0, int(220 * kk) + 1, int(48 * kk) + 1)
            st.center = (card.right - 96, card.y + 36)
            D.sticker(surf, st, fill=C.TANGERINE, angle=9, text=t("rs.newpb") if kk > 0.6 else None, size=22,
                      color=C.INK, shadow=4)
        if self.buttons is not None:
            self.buttons.draw(surf)
        hint = t("le.res_next") if ok and self.index + 1 < len(TR.LESSONS) else t("le.res_retry")
        S.hint_row(surf, hint)


# ------------------------------------------------------------------ debug / tests
def simulate(scene: LessonScene, drills: int | None = None, upto: int | None = None, cps: float = 7.0,
             wrong_every: int = 0, wrong_char: str = "q") -> None:
    """Type the lesson's exercises programmatically with fake timestamps ending now.

    ``drills`` complete exercises (all by default); ``upto`` chars of the next one; a wrong key
    every ``wrong_every`` chars."""
    n = len(scene.texts) if drills is None else drills
    for _ in range(n):
        if scene.state in ("intro", "between"):
            scene.start_drill()
        if scene.state != "drill":
            break
        _feed(scene, scene.drills[-1].text, cps, wrong_every, wrong_char)
    if upto is not None and scene.state in ("intro", "between"):
        scene.start_drill()
        _feed(scene, scene.drills[-1].text[:upto], cps, wrong_every, wrong_char)
        scene.drills[-1].type(wrong_char, scene.now)        # leave a wrong key under the caret
        scene.wrong_t = scene.age
        scene._sync_caret(snap=True)


def _feed(scene, text: str, cps: float, wrong_every: int, wrong_char: str) -> None:
    now = scene.now
    total = len(text) + (len(text) // wrong_every if wrong_every else 0)
    t0 = now - total / cps
    k = 0
    for i, ch in enumerate(text):
        if wrong_every and i and i % wrong_every == 0 and ch != wrong_char:
            scene.type_char(wrong_char, t0 + k / cps)
            k += 1
        scene.type_char(ch, t0 + k / cps)
        k += 1
    scene._sync_caret(snap=True)


def _debug(app, kind: str) -> LessonScene:
    s = LessonScene(app, 7, random.Random(3))
    if kind == "drill":
        simulate(s, drills=1, upto=23, cps=4.2, wrong_every=9)
    elif kind == "between":
        simulate(s, drills=1, cps=4.0, wrong_every=11)
    elif kind == "result":
        simulate(s, cps=5.0, wrong_every=90)
    elif kind == "fail":
        simulate(s, cps=3.0, wrong_every=3)
    return s


DEBUG_SCENES = {
    "lesson": lambda app: _debug(app, "intro"),
    "lesson_drill": lambda app: _debug(app, "drill"),
    "lesson_between": lambda app: _debug(app, "between"),
    "lesson_result": lambda app: _debug(app, "result"),
    "lesson_fail": lambda app: _debug(app, "fail"),
}
