"""Type freely (the terminal's TextSetupScreen / TestSetupScreen / TypingTestScreen / TestResultScreen).

One setup screen whose first row is the Mode (endless texts, timed test, word-count test,
``practice.free_kind``); the rest of the rows are that mode's options, stored in the same
``save["practice"]`` fields as the terminal. The typing screen is monkeytype-like
(``trainer.TestSession``) with a smooth caret, live numbers and your keyboard under the text.
Results: big wpm, accuracy, raw, consistency, a hand-inked wpm graph, and the personal best
written to ``save["pbs"]`` / ``save["history"]`` / ``save["stats"]`` exactly like the terminal.

Esc on the typing screen goes back to the setup (in endless texts, once you've typed a word, it
finishes and shows the results, as the terminal); Esc on the setup goes home with "free" selected.
"""

from __future__ import annotations

import math
import random
from datetime import date

import pygame

from keycap_gambit import trainer as TR
from keycap_gambit.i18n import NATIVE_NAMES

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save
from ..ui.particles import Particles
from ..ui.tween import Spring, ease
from ..ui.widgets import Row
from . import school_common as S
from .base import Scene

MODE_ICONS = {"text": "free", "time": "clock", "words": "dictionary"}


def prefs(app) -> dict:
    return app.save["practice"]


def setup_config(app) -> dict:
    """The config the terminal setup screens would start (TextSetupScreen / TestSetupScreen.config)."""
    p = prefs(app)
    kind = S.free_kind(app)
    if kind == "text":
        return {"kind": "text", "caps": p.get("text_caps", True), "punct": p.get("text_punct", True),
                "accents": p.get("text_accents", True), "lang": app.typing_lang}
    mode = kind
    amount = p.get("test_time", 30) if mode == "time" else p.get("test_words", 25)
    return {"kind": "test", "mode": mode, "amount": amount, "punct": p.get("test_punct", False),
            "lang": app.typing_lang}


# ===================================================================== setup
class FreeSetupScene(Scene):
    palette = "school"
    music = "menu"
    key_sounds = True

    TEXT_ROWS = ["kind", "punct", "caps", "accents", "lang", "start"]
    TEST_ROWS = ["kind", "amount", "punct", "lang", "start"]

    def __init__(self, app, focus: int | None = None):
        super().__init__(app)
        self.seed = random.randrange(1 << 30)
        self.rows = self._rows()
        self.i = len(self.rows) - 1 if focus is None else max(0, min(len(self.rows) - 1, focus))
        self.mode_press = {k: Spring(1.0 if k == S.free_kind(app) else 0.0, 600, 24) for k in S.FREE_KINDS}
        self.row_in = [Spring(0.0, 320, 20) for _ in range(8)]
        self.focus_y = Spring(self._row_y(self.i), 520, 30)
        self.flip = Spring(1.0, 500, 22)
        self.preview = None
        self.preview_key = None
        self.hits: list = []           # (rect, action) rebuilt each frame for the mouse
        self.hover = None
        self.start_press = Spring(0.0, 700, 26)
        self.fx = Particles()

    # ------------------------------------------------------------ model
    def _rows(self) -> list:
        return list(self.TEXT_ROWS if S.free_kind(self.app) == "text" else self.TEST_ROWS)

    def config(self) -> dict:
        return setup_config(self.app)

    def _row_y(self, i: int) -> int:
        """Rows spread down the page so the Start key sits near the bottom whatever the mode."""
        if i == 0:
            return 212
        n = len(getattr(self, "rows", ())) or 6
        step = min(84, (604 - 316) // max(1, n - 2))
        return 316 + (i - 1) * step

    def change_kind(self, d: int | None = None, to: str | None = None) -> None:
        app, p = self.app, prefs(self.app)
        kind = to if to is not None else S._cycle(list(S.FREE_KINDS), S.free_kind(app), d)
        if kind == S.free_kind(app) and to is not None:
            return
        p["free_kind"] = kind
        if kind != "text":
            p["test_mode"] = kind
        app.audio.play("select")
        self.rows = self._rows()
        self.i = 0
        for k, sp in self.mode_press.items():
            sp.target = 1.0 if k == kind else 0.0
        for n, sp in enumerate(self.row_in):
            sp.value = 0.0 if n else 1.0
        self.flip.value = 0.9
        self.seed = random.randrange(1 << 30)

    def change(self, row: str, d: int) -> None:
        app, p = self.app, prefs(self.app)
        cfg = self.config()
        if row == "kind":
            self.change_kind(d)
            return
        if row == "amount":
            if cfg["mode"] == "time":
                p["test_time"] = S._cycle(S.TIMES, p.get("test_time", 30), d)
            else:
                p["test_words"] = S._cycle(S.COUNTS, p.get("test_words", 25), d)
        elif row == "punct" and cfg["kind"] == "test":
            p["test_punct"] = not p.get("test_punct", False)
        elif row in ("punct", "caps", "accents"):
            p["text_" + row] = not p.get("text_" + row, True)
        elif row == "lang":
            S.cycle_typing_lang(app, d)
        else:
            return
        app.audio.play("select")

    def set_amount(self, value: int) -> None:
        p = prefs(self.app)
        if self.config()["mode"] == "time":
            p["test_time"] = value
        else:
            p["test_words"] = value
        self.app.audio.play("select")

    def start(self) -> None:
        app = self.app
        app.save.write()
        app.audio.play("confirm")
        self.start_press.value = 1.0
        app.goto(TypingScene(app, self.config()), "ink", origin=(360, self._row_y(len(self.rows) - 1)))

    def back(self) -> None:
        from . import go_menu
        app = self.app
        app.audio.play("back")
        app.save.write()
        go_menu(app, select="free")

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        if key == "ESC":
            self.back()
        elif key in ("UP", "DOWN"):
            self.i = (self.i + (1 if key == "DOWN" else -1)) % len(self.rows)
            self.app.audio.play("select")
        elif key == "ENTER":
            self.start()
        elif key in ("LEFT", "RIGHT"):
            self.change(self.rows[self.i], -1 if key == "LEFT" else 1)
        elif key == "TAB":
            self.change_kind(1)

    def on_text(self, ch):
        if ch == " ":
            if self.rows[self.i] == "start":
                self.start()
            else:
                self.change(self.rows[self.i], 1)

    def on_mouse(self, kind, pos, button):
        hit = None
        for rect, act in self.hits:
            if rect.collidepoint(pos):
                hit = act
                break
        if kind == "move":
            self.hover = hit
            if hit is not None:
                row = hit[0]
                if row in self.rows and self.rows.index(row) != self.i:
                    self.i = self.rows.index(row)
                    self.app.audio.play("select", 0.5)
        elif kind == "up" and button == 1 and hit is not None:
            row, arg = hit
            if row == "kind" and arg is not None:
                self.change_kind(to=arg)
            elif row == "amount" and arg is not None:
                self.set_amount(arg)
            elif row == "lang":
                self.change("lang", arg or 1)
            elif row == "start":
                self.start()
            elif row in ("punct", "caps", "accents"):
                self.change(row, 1)
        elif kind == "up" and button == 3:
            self.back()
        elif kind == "wheel":
            self.i = (self.i - button) % len(self.rows)

    # ------------------------------------------------------------ frame
    def update(self, dt):
        for sp in self.mode_press.values():
            sp.update(dt)
        for n, sp in enumerate(self.row_in):
            if self.age > 0.08 + n * 0.05:
                sp.target = 1.0
            sp.update(dt)
        self.focus_y.target = self._row_y(self.i)
        self.focus_y.update(dt)
        self.flip.update(dt)
        self.start_press.update(dt)
        self.fx.update(dt)

    def draw(self, surf):
        self.hits = []
        cfg = self.config()
        kind = S.free_kind(self.app)
        S.title_block(surf, t("fr.title"), None, (44, 22), 40, seed=5)
        desc = fonts.wrap(t(f"fr.kind.{kind}.d"), 24, 640)
        for n, ln in enumerate(desc[:2]):
            fonts.draw(surf, ln, (48, 86 + n * 24), 24, C.SMOKE, "ui")
        # focus marker: a tangerine tab that slides along the rows
        fy = self.focus_y.value
        tab = pygame.Rect(30, int(fy) - 16, 8, 32)
        D.rrect(surf, C.TANGERINE, tab, 3)
        for n, row in enumerate(self.rows):
            k = self.row_in[n].value
            if k < 0.02:
                continue
            y = self._row_y(n)
            dx = int((1 - k) * -40)
            if row == "kind":
                self._draw_mode_row(surf, y, n == self.i)
            elif row == "start":
                self._draw_start(surf, y + dx * 0, n == self.i, dx)
            else:
                self._draw_option(surf, row, y, n == self.i, cfg, dx)
        self._draw_side(surf, cfg)
        self.fx.draw(surf)
        S.hint_row(surf, t("ts.hint"), (48, C.H - 14), "bottomleft")

    def _label(self, surf, text, y, sel, dx=0) -> None:
        fonts.draw(surf, text, (56 + dx, y), 28, C.BRASS if sel else C.CREAM, "ui", "midleft")

    def _draw_mode_row(self, surf, y, sel) -> None:
        fonts.draw(surf, t("fr.kind").upper(), (56, y - 69), 18, C.BRASS if sel else C.SMOKE, "title")
        x = 56
        w, h = 206, 88
        cur = S.free_kind(self.app)
        for kind in S.FREE_KINDS:
            r = pygame.Rect(x, y - 44, w, h)
            p = self.mode_press[kind].value
            on = kind == cur
            face = C.BRASS if on else C.CREAM
            if on and sel:
                face = C.mix(C.BRASS, C.TANGERINE, 0.35)
            fr = D.keycap(surf, r, face, None, depth=10, press=p * 0.8, shadow=5 if not on else 3, radius=7)
            D.icon(surf, MODE_ICONS[kind], (fr.x + 32, fr.centery), 40)
            label = t("fr.kind." + kind)
            lines = fonts.wrap(label, 24, fr.w - 70)
            for n, ln in enumerate(lines[:2]):
                fonts.draw_cap(surf, ln, fr.x + 62, fr.centery + (n - (len(lines[:2]) - 1) / 2) * 22, 24, C.INK, "ui")
            if on:
                led = (fr.right - 12, fr.y + 12)
                pygame.draw.circle(surf, C.INK, led, 6)
                pygame.draw.circle(surf, C.MINT, led, 4)
            self.hits.append((r, ("kind", kind)))
            x += w + 14

    def _chip(self, surf, rect, label, on, sel, act, size=24) -> None:
        face = C.BRASS if on else C.CREAM
        if on and sel:
            face = C.mix(C.BRASS, C.TANGERINE, 0.35)
        hov = self.hover == act
        D.keycap(surf, rect.move(0, -2 if hov and not on else 0), face, label, C.INK, depth=7,
                 press=0.75 if on else 0.0, shadow=4 if not on else 2, size=size, radius=6)
        self.hits.append((rect, act))

    def _draw_option(self, surf, row, y, sel, cfg, dx) -> None:
        test = cfg["kind"] == "test"
        labels = {"amount": t("ts.amount_t") if test and cfg["mode"] == "time" else t("ts.amount_w"),
                  "punct": t("ts.punct") if test else t("tx.punct"), "caps": t("tx.caps"),
                  "accents": t("tx.accents"), "lang": t("opt.type_lang")}
        self._label(surf, labels[row], y, sel, dx)
        x0 = 380 + dx
        row_rect = pygame.Rect(40, y - 28, 650, 56)
        self.hits.append((row_rect, (row, None)))
        if row == "amount":
            opts = S.TIMES if cfg["mode"] == "time" else S.COUNTS
            for n, v in enumerate(opts):
                label = f"{v} s" if cfg["mode"] == "time" else str(v)
                self._chip(surf, pygame.Rect(x0 + n * 76, y - 25, 68, 50), label, v == cfg["amount"], sel,
                           ("amount", v))
        elif row in ("punct", "caps", "accents"):
            on = bool(cfg[row])
            for n, (val, text) in enumerate(((True, t("yes")), (False, t("no")))):
                self._chip(surf, pygame.Rect(x0 + n * 110, y - 25, 100, 50), text, on == val, sel, (row, None))
        elif row == "lang":
            name = NATIVE_NAMES.get(cfg["lang"], cfg["lang"])
            self._chip(surf, pygame.Rect(x0, y - 25, 50, 50), "◀", False, sel, ("lang", -1))
            box = pygame.Rect(x0 + 58, y - 25, 196, 50)
            D.panel(surf, box, fill=C.shade(C.LACQUER, 1.15), shadow=3, radius=6)
            fonts.draw(surf, name, box.center, 26, C.BRASS if sel else C.CREAM, "ui", "center")
            self.hits.append((box, ("lang", 1)))
            self._chip(surf, pygame.Rect(x0 + 262, y - 25, 50, 50), "▶", False, sel, ("lang", 1))

    def _draw_start(self, surf, y, sel, dx) -> None:
        r = pygame.Rect(56 + dx, y - 26, 330, 62)
        face = C.TANGERINE if sel else C.BRASS
        D.keycap(surf, r, face, t("ts.start") + "  ⏎", C.INK, depth=9, press=self.start_press.value, shadow=6,
                 size=28, kind="title")
        self.hits.append((r, ("start", None)))

    def _draw_side(self, surf, cfg) -> None:
        k = self.flip.value
        side = pygame.Rect(744, 150, 492, 540)
        if k < 0.999:
            side = side.inflate(int(side.w * (k - 1)), int(side.h * (k - 1)))
        pb = S.pbs(self.app.save).get(S.pb_key(cfg))
        if cfg["kind"] == "text":
            # preview of the text you'll get, on a strip of paper
            key = (self.seed, cfg["lang"], cfg["caps"], cfg["punct"], cfg["accents"])
            if key != self.preview_key:
                stream = TR.TextStream(cfg["lang"], random.Random(self.seed), caps=cfg["caps"],
                                       punct=cfg["punct"], accents=cfg["accents"])
                self.preview = " ".join(stream.take(40))
                self.preview_key = key
            paper = pygame.Rect(side.x, side.y, side.w, 248)
            D.panel(surf, paper, fill=C.CREAM, shadow=7, radius=6, header=t("tx.preview").upper(),
                    header_fill=C.shade(C.TEAL, 0.62))
            y = paper.y + 56
            for ln in fonts.wrap(self.preview, 21, paper.w - 44, "mono")[:6]:
                fonts.draw(surf, ln, (paper.x + 22, y), 21, C.INK, "mono")
                y += 30
            self._pb_card(surf, pygame.Rect(side.x, paper.bottom + 18, side.w, 88), pb)
            hist = S.history(self.app.save, "text")[-2:][::-1]
            led = pygame.Rect(side.x, paper.bottom + 126, side.w, 48 * 2 + 58)
            self._ledger(surf, led, hist, 48)
        else:
            self._pb_card(surf, pygame.Rect(side.x, side.y, side.w, 92), pb)
            hist = S.history(self.app.save, "test")[-6:][::-1]
            led = pygame.Rect(side.x, side.y + 116, side.w, 52 * 6 + 58)
            self._ledger(surf, led, hist)

    def _ledger(self, surf, led, hist, row_h: int = 52) -> None:
        D.panel(surf, led, fill=C.CREAM, shadow=7, radius=6, header=t("ts.recent").upper(),
                header_fill=C.shade(C.TEAL, 0.62))
        if not hist:
            fonts.draw(surf, tg("sc.free.empty"), (led.centerx, led.centery + 18), 24, C.SMOKE, "ui", "center")
        y = led.y + 58
        for r in hist:
            fonts.draw(surf, f"{r['wpm']:.0f}", (led.x + 64, y), 34, C.INK, "title", "topright")
            fonts.draw(surf, t("rs.wpm"), (led.x + 70, y + 12), 20, C.SMOKE, "ui")
            fonts.draw(surf, f"{r['acc']:.1f}%", (led.x + 108, y + 6), 24, C.shade(C.TEAL, 0.7), "ui")
            fonts.draw(surf, fonts.clip(S.safe_describe(r), 22, 200), (led.x + 186, y + 6), 22, C.INK, "ui")
            fonts.draw(surf, str(r.get("date", ""))[5:], (led.right - 18, y + 6), 22, C.SMOKE, "ui", "topright")
            D.dashed_line(surf, C.shade(C.CREAM, 0.8), (led.x + 16, y + row_h - 6), (led.right - 16, y + row_h - 6), 4, 4, 1)
            y += row_h

    def _pb_card(self, surf, rect, pb) -> None:
        D.panel(surf, rect, fill=C.shade(C.LACQUER, 1.1), shadow=6, radius=6)
        D.icon(surf, "trophy" if pb else "star", (rect.x + 46, rect.centery), 46, None if pb else C.SMOKE)
        if pb:
            fonts.draw(surf, f"{pb['wpm']:.0f}", (rect.x + 92, rect.centery), 48, C.BRASS, "title", "midleft",
                       shadow=C.INK)
            fonts.draw(surf, t("ts.pb", wpm=round(pb["wpm"]), acc=round(pb.get("acc", 0))), (rect.x + 196, rect.centery - 12),
                       24, C.CREAM, "ui", "midleft")
            fonts.draw(surf, str(pb.get("date", "")), (rect.x + 196, rect.centery + 14), 20, C.SMOKE, "ui", "midleft")
        else:
            lines = fonts.wrap(t("ts.nopb"), 24, rect.w - 120)[:2]
            for n, ln in enumerate(lines):
                fonts.draw(surf, ln, (rect.x + 92, rect.centery + (n - (len(lines) - 1) / 2) * 24), 24, C.SMOKE,
                           "ui", "midleft")


# ===================================================================== typing
MONO = 32
LINE_H = 60
TEXT_PANEL = pygame.Rect(90, 132, 1100, 214)
KB_RECT = pygame.Rect(210, 376, 860, 292)


class TypingScene(Scene):
    palette = "school"
    music = None
    key_sounds = True

    def __init__(self, app, cfg: dict, rng: random.Random | None = None):
        super().__init__(app)
        self.cfg = cfg
        self.rng = rng
        self.layout = S.layout_of(app.save)
        self.kb = KeyboardView(design_from_save(app.save, self.layout), KB_RECT, shadow=7)
        self.fx = Particles()
        self.cw = fonts.measure("M", MONO, "mono")[0]
        self.cols = max(20, (TEXT_PANEL.w - 64) // self.cw)
        self.caret_x = Spring(0.0, 1100, 46)
        self.caret_y = Spring(0.0, 900, 40)
        self.scroll = Spring(0.0, 300, 28)
        self.counter_pop = Spring(1.0, 500, 18)
        self.panel_in = Spring(0.0, 300, 22)
        self.panel_in.target = 1.0
        self.done = False
        self.restart()

    def restart(self) -> None:
        """A fresh session with the same settings (terminal ``TypingTestScreen.restart``)."""
        cfg = self.cfg
        rng = self.rng or random.Random()
        self.rng = None
        if cfg["kind"] == "text":
            stream = TR.TextStream(cfg["lang"], rng, caps=cfg["caps"], punct=cfg["punct"], accents=cfg["accents"])
            self.session = TR.TestSession(stream.take(80), "zen", more=stream.take)
        elif cfg["mode"] == "time":
            more = lambda n: TR.test_words(cfg["lang"], n, rng, cfg["punct"])  # noqa: E731
            self.session = TR.TestSession(more(80), "time", float(cfg["amount"]), more=more)
        else:
            self.session = TR.TestSession(TR.test_words(cfg["lang"], cfg["amount"], rng, cfg["punct"]), "words")
        self.anchors = [0]
        self.typed_at: dict = {}       # (word, char) -> time typed: the stamp-in pop
        self.wrong_at: dict = {}
        self.last_secs = None
        self.done = False
        self._layout_lines()
        self.caret_x.snap(self.caret_x.target)
        self.caret_y.snap(self.caret_y.target)
        self.scroll.snap(0.0)
        self.panel_in.value = 0.6

    def enter(self):
        self.app.audio.keys.select_prefs(self.app.save["practice"], self.layout)

    @property
    def now(self) -> float:
        return S.clock(self.app)

    # ------------------------------------------------------------ text layout (terminal lines_from)
    def lines_from(self, start: int, max_lines: int) -> list:
        s = self.session
        lines, cur, cw = [], [], 0
        i = start
        width = self.cols
        while i < len(s.words) and len(lines) < max_lines:
            wlen = max(len(s.words[i]), len(s.typed[i])) + 1
            if cw + wlen > width and cur:
                lines.append(cur)
                cur, cw = [], 0
                continue
            cur.append(i)
            cw += wlen
            i += 1
        if cur and len(lines) < max_lines:
            lines.append(cur)
        return lines

    def _layout_lines(self) -> None:
        s = self.session
        while self.anchors and s.idx < self.anchors[-1]:
            self.anchors.pop()
            self.scroll.value -= LINE_H
            self.caret_y.value += LINE_H
        if not self.anchors:
            self.anchors = [0]
        lines = self.lines_from(self.anchors[-1], 6)
        cur = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        while cur >= 2 and len(lines) > 1:
            self.anchors.append(lines[1][0])
            self.scroll.value += LINE_H          # lines slide up into place
            self.caret_y.value -= LINE_H
            lines = self.lines_from(self.anchors[-1], 6)
            cur = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        self.lines = lines
        # caret target
        for n, ln in enumerate(lines[:4]):
            x = 0
            for i in ln:
                cells = len(max(s.words[i], s.typed[i], key=len)) if i < len(s.typed) else len(s.words[i])
                if i == s.idx:
                    self.caret_x.target = x + len(s.typed[i]) * self.cw
                    self.caret_y.target = n * LINE_H
                    return
                x += (max(len(s.words[i]), len(s.typed[i])) + 1) * self.cw
                del cells
        if lines:
            self.caret_y.target = (len(lines[:4]) - 1) * LINE_H

    def next_char(self) -> str:
        """The character the player should type now (a space once the word is complete)."""
        s = self.session
        if s.idx >= len(s.words):
            return ""
        word, typed = s.words[s.idx], s.typed[s.idx] if s.idx < len(s.typed) else ""
        return word[len(typed)] if len(typed) < len(word) else " "

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        s, app = self.session, self.app
        if self.done:
            return
        if key == "ESC":
            if self.cfg["kind"] == "text" and s.start is not None and s.done_words > 0:
                s.stop(self.now)
                self.finish(self.now)
                return
            app.audio.play("back")
            app.goto(FreeSetupScene(app), "keys")
            return
        if key == "TAB":
            app.audio.play("select")
            self.restart()
            return
        if key == "BACKSPACE":
            s.backspace()
        elif key == "CTRL_W":
            s.backspace(whole_word=True)
        self._layout_lines()

    def on_text(self, ch):
        if not self.done:
            self.type_char(ch, self.now)

    def type_char(self, ch: str, now: float) -> str:
        """One typed character (also used by tests / the harness with fake timestamps)."""
        s, app = self.session, self.app
        if self.done:
            return "ignored"
        expected = self.next_char()
        code = code_for(ch, self.layout)
        good = ch == expected
        if code:
            if good:
                self.kb.flash(code, C.MINT, 0.25)
                if code not in app.held_codes:
                    self.kb.tap(code)
                    self.kb.flash(code, C.MINT, 0.25)
            else:
                if code in app.held_codes:
                    self.kb.press(code, wrong=True)
                else:
                    self.kb.tap(code, wrong=True)
        idx, pos = s.idx, len(s.typed[s.idx]) if s.idx < len(s.typed) else 0
        res = s.type_char(ch, now)
        if ch != " " and res in ("correct", "wrong", "done"):
            self.typed_at[(idx, pos)] = self.age
            if res == "wrong":
                self.wrong_at[(idx, pos)] = self.age
        elif res == "space_bad":
            self.wrong_at[(idx, -1)] = self.age
        self._layout_lines()
        if res == "done":
            self.finish(now)
        return res

    def on_key_event(self, kind, code):
        if kind == "down":
            self.kb.press(code)
        else:
            self.kb.release(code)

    def on_mouse(self, kind, pos, button):
        if kind == "up" and button == 3 and not self.done:
            self.on_key("ESC", None)

    # ------------------------------------------------------------ finish
    def finish(self, now: float) -> None:
        """Exactly the terminal's ``TypingTestScreen.finish``: pbs, history, stats, save."""
        if self.done:
            return
        self.done = True
        s, app = self.session, self.app
        summary = s.summary(now)
        wpm, sec, err = s.per_second(now)
        record = {**{k: v for k, v in self.cfg.items()}, **summary, "date": date.today().isoformat()}
        key = S.pb_key(self.cfg)
        if not isinstance(app.save["pbs"], dict):
            app.save["pbs"] = {}
        if not isinstance(app.save["history"], list):
            app.save["history"] = []
        pb = S.pbs(app.save).get(key)
        valid = summary["time"] >= 5 and summary["acc"] >= 50
        new_pb = valid and (pb is None or summary["wpm"] > pb["wpm"])
        if new_pb:
            app.save["pbs"][key] = {"wpm": summary["wpm"], "acc": summary["acc"], "raw": summary["raw"],
                                    "date": record["date"]}
        if valid:
            app.save["history"] = (app.save["history"] + [record])[-60:]
            st = app.save["stats"]
            st["best_wpm"] = max(S.num(st.get("best_wpm")), summary["wpm"])
            st["words"] = int(S.num(st.get("words"))) + summary["words"]
        app.save.write()
        app.audio.play("win" if new_pb else "confirm")
        self.result = ResultScene(app, self.cfg, summary, wpm, err, new_pb, pb, sec, valid=valid)
        app.goto(self.result, "ink", origin=(TEXT_PANEL.x + 32 + self.caret_x.value,
                                             TEXT_PANEL.y + 30 + self.caret_y.value))

    # ------------------------------------------------------------ frame
    def update(self, dt):
        s = self.session
        if not self.done and s.tick(self.now):
            self.finish(self.now)
        self.kb.update(dt)
        self.fx.update(dt)
        self.caret_x.update(dt)
        self.caret_y.update(dt)
        self.scroll.update(dt)
        self.counter_pop.update(dt)
        self.panel_in.update(dt)
        nxt = self.next_char() if s.start is not None or True else ""
        self.kb.set_targets(S.stroke_codes(self.layout, nxt) if nxt and not self.done else ())
        if s.mode == "time" and s.start is not None:
            left = int(math.ceil(s.time_left(self.now) or 0))
            if left != self.last_secs:
                if self.last_secs is not None:
                    self.counter_pop.kick(0.18 if left > 5 else 0.35)
                    if left <= 5 and left > 0:
                        self.app.audio.play("tick0", 0.5)
                self.last_secs = left

    def draw(self, surf):
        s = self.session
        now = self.now
        fonts.draw(surf, S.describe(self.cfg), (54, 24), 24, C.SMOKE, "ui")
        # the big counter
        if self.cfg["kind"] == "text":
            top = f"{s.done_words}"
            sub = f"{t('ts.words').lower()} · {s.elapsed(now):.0f} s"
        elif s.mode == "time":
            left = s.time_left(now)
            top = f"{math.ceil(left - 1e-9):.0f}" if s.start is not None else f"{self.cfg['amount']}"
            sub = "s"
        else:
            top = f"{s.done_words}/{len(s.words)}"
            sub = t("ts.words").lower()
        sc = self.counter_pop.value
        warn = s.mode == "time" and s.start is not None and (s.time_left(now) or 0) <= 5
        img = fonts.text_shadow(top, 62, C.SIGNAL if warn else C.BRASS, C.INK, (0, 4), "title")
        if abs(sc - 1) > 0.01:
            img = pygame.transform.rotozoom(img, 0, sc)
        r = img.get_rect(midleft=(52, 88))
        surf.blit(img, r)
        fonts.draw(surf, sub, (r.right + 12, 100), 26, C.SMOKE, "ui", "midleft")
        if s.start is not None:
            live = f"{s.wpm(now):.0f} {t('rs.wpm')}   {s.accuracy() * 100:.0f}%"
            fonts.draw(surf, live, (TEXT_PANEL.right, 96), 30, C.CREAM, "ui", "midright")
        else:
            a = int(150 + 100 * math.sin(self.age * 3.2))
            fonts.draw(surf, t("ty.start"), (TEXT_PANEL.right, 96), 28, C.MINT, "ui", "midright", alpha=a)
        self._draw_text(surf, now)
        self.kb.draw(surf)
        self.fx.draw(surf)
        hint = t("ty.hint_text") if self.cfg["kind"] == "text" else t("ty.hint")
        S.hint_row(surf, hint, (54, C.H - 14), "bottomleft")
        fonts.draw(surf, "⌨ " + S.sound_name(self.app), (C.W - 18, C.H - 12), 20, C.SMOKE, "ui", "bottomright")

    def _draw_text(self, surf, now) -> None:
        s = self.session
        k = self.panel_in.value
        panel = TEXT_PANEL.move(0, int((1 - k) * 24))
        inner = D.panel(surf, panel, fill=C.shade(C.LACQUER, 1.02), shadow=7, radius=7)
        # progress along the top edge: time left / words done
        if s.mode == "time":
            prog = 1 - ((s.time_left(now) or 0) / max(1, self.cfg["amount"])) if s.start is not None else 0
        elif s.mode == "words":
            prog = s.done_words / max(1, len(s.words))
        else:
            prog = None
        if prog is not None:
            bar = pygame.Rect(inner.x + 10, inner.y + 8, inner.w - 20, 6)
            D.rrect(surf, C.INK, bar, 3)
            if prog > 0:
                D.rrect(surf, C.TANGERINE, (bar.x, bar.y, int(bar.w * min(1.0, prog)), bar.h), 3)
        x0 = panel.x + 32
        y0 = panel.y + 30
        off = self.scroll.value
        old = surf.get_clip()
        surf.set_clip(inner.inflate(0, -18))
        under = C.shade(C.SIGNAL, 0.8)
        extra_c = C.mix(C.SIGNAL, C.LACQUER, 0.35)
        dim = C.mix(C.SMOKE, C.LACQUER, 0.12)
        for n, ln in enumerate(self.lines[:4]):
            y = y0 + n * LINE_H + off
            x = x0
            for i in ln:
                word = s.words[i]
                typed = s.typed[i] if i < len(s.typed) else ""
                past = i < s.idx
                cur = i == s.idx
                wrong_word = past and typed != word
                n_cells = max(len(word), len(typed))
                for j in range(n_cells):
                    if j < len(typed) and j < len(word):
                        ch = word[j]
                        col = C.CREAM if typed[j] == word[j] else C.SIGNAL
                    elif j < len(typed):
                        ch = typed[j]
                        col = extra_c
                    else:
                        ch = word[j]
                        col = dim
                    img = fonts.text(ch, MONO, col, "mono")
                    tt = self.typed_at.get((i, j))
                    cx = x + j * self.cw
                    wt = self.wrong_at.get((i, j))
                    dx = 0
                    if wt is not None and self.age - wt < 0.25:
                        e = self.age - wt
                        dx = int(math.sin(e * 70) * 3 * (1 - e / 0.25))
                    if tt is not None and self.age - tt < 0.14 and (past or cur):
                        p = (self.age - tt) / 0.14
                        img = pygame.transform.rotozoom(img, 0, 1.0 + 0.3 * (1 - ease("out_cubic", p)))
                        surf.blit(img, img.get_rect(center=(cx + self.cw // 2 + dx, y + 24)))
                    else:
                        surf.blit(img, (cx + dx, y + 4))
                if wrong_word:
                    pygame.draw.line(surf, under, (x, y + 50), (x + n_cells * self.cw - 2, y + 50), 2)
                x += (n_cells + 1) * self.cw
        # caret
        if not self.done:
            blink = s.start is None and (self.age * 1.6) % 1 > 0.6
            if not blink:
                cx = x0 + self.caret_x.value
                cy = y0 + self.caret_y.value + off
                pygame.draw.rect(surf, C.TANGERINE, (int(cx) - 2, int(cy) + 6, 3, 42), 0, 1)
        surf.set_clip(old)


# ===================================================================== results
class ResultScene(Scene):
    palette = "results"
    music = None
    key_sounds = True

    def __init__(self, app, cfg, summary, wpm_series, err_series, new_pb, old_pb, raw_series=None,
                 valid: bool = True):
        super().__init__(app)
        self.cfg, self.s = cfg, summary
        self.series, self.errs, self.raw = list(wpm_series), list(err_series), list(raw_series or [])
        self.new_pb, self.old_pb = new_pb, old_pb
        self.valid = valid
        self.fx = Particles()
        self.wpm_roll = S.Roller(summary["wpm"], 0, 1.0, 0.2)
        self.acc_roll = S.Roller(summary["acc"], 0, 1.0, 0.35)
        self.stamp = Spring(0.0, 380, 15)
        self.stamped = False
        self.buttons = Row([("again", tg("sc.btn.again") + "  ⏎", {"face": C.BRASS, "hot_face": C.TANGERINE}),
                            ("setup", tg("sc.btn.setup") + "  Esc")], (60, 626), width=250, item_h=56, gap=16,
                           audio=app.audio, size=24)

    def again(self) -> None:
        self.app.audio.play("confirm")
        self.app.goto(TypingScene(self.app, self.cfg), "keys")

    def to_setup(self) -> None:
        self.app.audio.play("back")
        self.app.goto(FreeSetupScene(self.app), "keys")

    def on_key(self, key, mods):
        if self.age < 0.4:
            return
        if key == "TAB":
            self.again()
        elif key == "ESC":
            self.to_setup()
        elif key in ("LEFT", "RIGHT"):
            self.buttons.handle_key(key)
        elif key == "ENTER":
            act = self.buttons.handle_key(key)
            if act == "setup":
                self.to_setup()
            else:
                self.again()

    def on_text(self, ch):
        if ch == " " and self.age >= 0.4:
            self.on_key("ENTER", None)

    def on_mouse(self, kind, pos, button):
        if self.age < 0.4:
            return
        act = self.buttons.handle_mouse(kind, pos, button)
        if act == "again":
            self.again()
        elif act == "setup":
            self.to_setup()
        elif kind == "up" and button == 3:
            self.to_setup()

    def update(self, dt):
        self.wpm_roll.update(dt)
        self.acc_roll.update(dt)
        self.fx.update(dt)
        self.buttons.update(dt)
        if self.new_pb and not self.stamped and self.age > 1.15:
            self.stamped = True
            self.stamp.value = 0.0
            self.stamp.target = 1.0
            self.stamp.velocity = 6.0
            app = self.app
            app.audio.play("fanfare", 0.8)
            app.fx.impact(0.55)
            cx, cy = 300, 252
            self.fx.burst((cx, cy), 18, "cap", letters="PBWPM", colors=[C.BRASS, C.CREAM, C.TANGERINE],
                          speed=(220, 520), life=(0.7, 1.3))
            self.fx.burst((cx, cy), 26, "scrap", colors=[C.BRASS, C.MINT, C.CREAM, C.TANGERINE], speed=(160, 480))
            self.fx.burst((cx, cy), 10, "chip", colors=[C.COBALT, C.SIGNAL, C.BRASS], speed=(160, 400))
        self.stamp.update(dt)

    def draw(self, surf):
        s = self.s
        fonts.draw(surf, S.describe(self.cfg), (60, 26), 26, C.SMOKE, "ui")
        # big numbers on the left
        fonts.draw(surf, t("rs.wpm").upper(), (64, 70), 24, C.SMOKE, "title")
        fonts.draw(surf, f"{self.wpm_roll.shown:.0f}", (56, 92), 150, C.TANGERINE, "title", shadow=C.INK,
                   shadow_offset=(0, 7))
        fonts.draw(surf, t("rs.acc").upper(), (64, 298), 24, C.SMOKE, "title")
        fonts.draw(surf, f"{self.acc_roll.shown:.0f}%", (58, 320), 80, C.MINT, "title", shadow=C.INK,
                   shadow_offset=(0, 5))
        # pb line
        y = 414
        if self.new_pb:
            if self.old_pb:
                line = tg("sc.pb_up", d=f"{s['wpm'] - self.old_pb['wpm']:.1f}")
            else:
                line = tg("sc.pb_first")
            fonts.draw(surf, line, (64, y), 24, C.BRASS, "ui")
        elif self.old_pb:
            fonts.draw(surf, t("ts.pb", wpm=round(self.old_pb["wpm"]), acc=round(self.old_pb["acc"])), (64, y), 24,
                       C.SMOKE, "ui")
        if not self.valid:
            fonts.draw(surf, tg("sc.not_valid"), (64, y + 26), 22, C.shade(C.SIGNAL, 0.9), "ui")
        # the graph
        prog = ease("out_cubic", (self.age - 0.3) / 1.1)
        S.draw_wpm_graph(surf, pygame.Rect(476, 72, 760, 340), self.series, self.raw, self.errs, prog,
                         title=t("rs.graph"))
        # the ledger of small numbers
        cols = [(t("rs.raw"), f"{s['raw']:.0f}"), (t("rs.cons"), f"{s['consistency']:.0f}%"),
                (t("rs.time"), f"{s['time']:.0f}"),
                (t("rs.chars"), f"{s['correct']}/{s['incorrect']}/{s['extra']}/{s['missed']}")]
        x = 60
        gap = 20
        avail = C.W - 2 * 60 - gap * (len(cols) - 1)
        weights = (2, 2, 2, 4)
        widths = [int(avail * wt / sum(weights)) for wt in weights]
        for n, ((label, val), w) in enumerate(zip(cols, widths)):
            k = ease("out_back", (self.age - 0.5 - n * 0.08) / 0.35)
            if k <= 0:
                x += w + 20
                continue
            r = pygame.Rect(x, 470 + int((1 - k) * 30), w, 104)
            D.panel(surf, r, fill=C.shade(C.LACQUER, 1.1), shadow=6, radius=6)
            ls = fonts.fit_size(label.upper(), 18, w - 28, "title", 11)
            fonts.draw(surf, label.upper(), (r.x + 16, r.y + 12), ls, C.SMOKE, "title")
            vs = fonts.fit_size(val, 46, w - 28, "title", 18)
            vr = fonts.draw(surf, val, (r.x + 14, r.y + 38 + (46 - vs) // 2), vs, C.CREAM, "title", shadow=C.INK)
            if n == 2:          # seconds: a small lowercase unit in the UI font, like the run screens
                fonts.draw(surf, "s", (vr.right + 6, vr.bottom - 4), 30, C.SMOKE, "ui", "bottomleft")
            if n == 3:
                cap = t("rs.chars_d")
                lw = fonts.measure(label.upper(), ls, "title")[0]
                room = w - lw - 48
                cs = fonts.fit_size(cap, 20, room, "ui", 12)
                if fonts.measure(cap, cs, "ui")[0] <= room:
                    fonts.draw(surf, cap, (r.right - 14, r.y + 14), cs, C.SMOKE, "ui", "topright")
                else:
                    fonts.draw(surf, fonts.clip(cap, 18, w - 28), (r.x + 16, r.bottom - 8), 18, C.SMOKE, "ui",
                               "bottomleft")
            x += w + gap
        self.buttons.draw(surf)
        self._draw_stamp(surf)
        self.fx.draw(surf)

    def _draw_stamp(self, surf) -> None:
        if not self.stamped:
            return
        k = self.stamp.value
        sc = 1.0 + max(0.0, 1.0 - k) * 1.6
        text = t("rs.newpb").upper()
        img = fonts.text_outline(text, 28, C.CREAM, C.INK, 3, "title", shadow=3)
        pad = 18
        card = pygame.Surface((img.get_width() + pad * 2, img.get_height() + pad), pygame.SRCALPHA)
        D.panel(card, pygame.Rect(0, 0, card.get_width() - 6, card.get_height() - 6), fill=C.SIGNAL, shadow=5,
                radius=5, highlight=False)
        card.blit(img, (pad - 3, pad // 2 - 4))
        rot = pygame.transform.rotozoom(card, 6, max(0.2, sc))
        rot.set_alpha(int(255 * min(1.0, k * 1.5)))
        surf.blit(rot, rot.get_rect(center=(300, 252)))


# ------------------------------------------------------------------ open / debug
def open_free(app) -> None:
    app.goto(FreeSetupScene(app))


def simulate(scene: TypingScene, n_words: int, cps: float = 6.0, wrong_every: int = 0, finish: bool = False) -> None:
    """Type ``n_words`` words with fake timestamps that end now (tests, harness)."""
    s = scene.session
    chars = []
    k = 0
    for w in s.words[:n_words]:
        for ch in w:
            k += 1
            if wrong_every and k % wrong_every == 0:
                chars.append("x" if ch != "x" else "z")
            else:
                chars.append(ch)
        chars.append(" ")
    t0 = scene.now - len(chars) / cps
    for n, ch in enumerate(chars):
        if scene.done:
            break
        scene.type_char(ch, t0 + n / cps)
    scene._layout_lines()
    scene.caret_x.snap(scene.caret_x.target)
    scene.caret_y.snap(scene.caret_y.target)
    scene.scroll.snap(0.0)
    if finish and not scene.done:
        if s.mode == "zen":
            s.stop(scene.now)
        scene.finish(scene.now)


def _debug_setup(app, kind: str | None) -> FreeSetupScene:
    if kind:
        prefs(app)["free_kind"] = kind
        if kind != "text":
            prefs(app)["test_mode"] = kind
    return FreeSetupScene(app, 1)


def _debug_typing(app, kind: str) -> TypingScene:
    if kind == "text":
        cfg = {"kind": "text", "caps": True, "punct": True, "accents": True, "lang": app.typing_lang}
        sc = TypingScene(app, cfg, random.Random(5))
        simulate(sc, 17, cps=5.6, wrong_every=23)
    else:
        cfg = {"kind": "test", "mode": kind, "amount": 30 if kind == "time" else 25, "punct": False,
               "lang": app.typing_lang}
        sc = TypingScene(app, cfg, random.Random(5))
        simulate(sc, 12, cps=5.8, wrong_every=19)
        sc.session.typed[sc.session.idx] = sc.session.words[sc.session.idx][:2]
        sc._layout_lines()
        sc.caret_x.snap(sc.caret_x.target)
    return sc


def _debug_result(app, pb: bool) -> ResultScene:
    rng = random.Random(9)
    secs = 30
    wpm, raw, err = [], [], []
    acc = 0
    for i in range(secs):
        r = 70 + 14 * math.sin(i / 4) + rng.uniform(-10, 10)
        raw.append(max(0, r))
        acc += r
        wpm.append(acc / (i + 1) * 0.95)
        err.append(1 if rng.random() < 0.18 else 0)
    summary = {"wpm": round(wpm[-1], 1), "raw": round(sum(raw) / secs, 1), "acc": 96.4, "consistency": 78.2,
               "time": 30.0, "words": 36, "correct": 182, "incorrect": 6, "extra": 1, "missed": 2}
    cfg = {"kind": "test", "mode": "time", "amount": 30, "punct": False, "lang": app.typing_lang}
    old = {"wpm": 58.3, "acc": 95.0, "raw": 60, "date": "2026-12-01"}
    return ResultScene(app, cfg, summary, wpm, err, pb, old, raw)


DEBUG_SCENES = {
    "free": lambda app: FreeSetupScene(app),
    "free_text": lambda app: _debug_setup(app, "text"),
    "free_time": lambda app: _debug_setup(app, "time"),
    "free_words": lambda app: _debug_setup(app, "words"),
    "typing": lambda app: _debug_typing(app, "time"),
    "typing_words": lambda app: _debug_typing(app, "words"),
    "typing_text": lambda app: _debug_typing(app, "text"),
    "free_result": lambda app: _debug_result(app, True),
    "free_result_nopb": lambda app: _debug_result(app, False),
}
