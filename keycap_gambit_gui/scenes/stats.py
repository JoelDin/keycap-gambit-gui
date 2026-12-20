"""Stats (the terminal ``StatsScreen``) printed as the house ledger.

Left page: the roguelike numbers the terminal shows (runs, wins, best ante, best wpm, best
hand, hands, words, keyboards unlocked). Right page: the school (course progress with one
star slot per lesson, best result per mode, recent tests with a little hand-inked trend).
Esc / Enter go home with "stats" selected.
"""

from __future__ import annotations

import math

import pygame

from keycap_gambit import content as KC
from keycap_gambit import trainer as TR

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.tween import Spring, ease
from . import school_common as S
from .base import Scene

PAPER = C.CREAM
RULE = C.mix(C.CREAM, C.TEAL, 0.25)
MARGIN = C.mix(C.CREAM, C.SIGNAL, 0.4)


class StatsScene(Scene):
    palette = "stats"
    music = "menu"
    key_sounds = True

    def __init__(self, app):
        super().__init__(app)
        self.book = Spring(0.0, 240, 20)
        self.book.target = 1.0

    def back(self) -> None:
        from . import go_menu
        self.app.audio.play("back")
        go_menu(self.app, select="stats")

    def on_key(self, key, mods):
        if key in ("ESC", "ENTER"):
            self.back()

    def on_text(self, ch):
        if ch == " ":
            self.back()

    def on_mouse(self, kind, pos, button):
        if kind == "up" and button in (1, 3) and self.age > 0.3:
            self.back()

    def update(self, dt):
        self.book.update(dt)

    # ------------------------------------------------------------ draw
    def draw(self, surf):
        S.title_block(surf, t("stats.title"), None, (44, 20), 40, seed=17)
        fonts.draw(surf, tg("sc.st.sub"), (48, 82), 24, C.SMOKE, "ui")
        k = self.book.value
        book = pygame.Rect(40, 118 + int((1 - k) * 60), 1200, 552)
        D.hard_shadow(surf, book, 8, 8)
        left = pygame.Rect(book.x, book.y, book.w // 2, book.h)
        right = pygame.Rect(book.centerx, book.y, book.w - book.w // 2, book.h)
        for page in (left, right):
            D.rrect(surf, PAPER, page, 6)
        # ruled lines + red margin, like an accounts book
        for y in range(book.y + 64, book.bottom - 10, 34):
            pygame.draw.line(surf, RULE, (book.x + 12, y), (book.right - 12, y), 1)
        for page in (left, right):
            pygame.draw.line(surf, MARGIN, (page.x + 44, page.y + 8), (page.x + 44, page.bottom - 8), 2)
        pygame.draw.line(surf, C.shade(PAPER, 0.7), (book.centerx, book.y), (book.centerx, book.bottom), 3)
        D.rrect(surf, C.INK, book, 6, 2)
        self._table(surf, left.inflate(-20, -16))
        self._school(surf, right.inflate(-20, -16))
        fonts.draw(surf, tg("sc.st.signed"), (book.right - 30, book.bottom - 12), 22, C.shade(C.PLUM, 1.2), "ui",
                   "bottomright")
        D.scribble_underline(surf, book.right - 210, book.right - 30, book.bottom - 10, C.shade(C.PLUM, 1.2), 4, 2)
        S.hint_row(surf, t("back"), (48, C.H - 6), "bottomleft")

    def _head(self, surf, page, text) -> None:
        fonts.draw(surf, text.upper(), (page.x + 44, page.y + 12), 24, C.shade(C.TEAL, 0.6), "title")

    def _ledger_row(self, surf, page, y, label, value, n, strong=False) -> None:
        kk = ease("out_cubic", (self.age - 0.2 - n * 0.05) / 0.3)
        if kk <= 0:
            return
        x0, x1 = page.x + 44, page.right - 14
        lr = fonts.draw(surf, label, (x0, y), 24, C.INK, "ui", "bottomleft")
        val = str(value)
        vr = fonts.text(val, 26 if strong else 24, C.INK if not strong else C.shade(C.TANGERINE, 0.8),
                        "title" if strong else "ui")
        vx = x1 - vr.get_width()
        surf.blit(vr, (vx + int((1 - kk) * 30), y - vr.get_height()))
        # dotted leaders between label and value
        x = lr.right + 8
        while x < vx - 10:
            pygame.draw.circle(surf, C.shade(PAPER, 0.62), (x, y - 7), 1)
            x += 7

    def _table(self, surf, page) -> None:
        raw = self.app.save["stats"]
        raw = raw if isinstance(raw, dict) else {}
        st = {k: S.num(raw.get(k)) for k in ("runs", "wins", "best_ante", "best_wpm", "best_hand", "hands", "words")}
        for k in ("runs", "wins", "best_ante", "best_hand", "hands", "words"):
            st[k] = int(st[k])
        unlocked = self.app.save["unlocked"] if isinstance(self.app.save["unlocked"], list) else []
        self._head(surf, page, tg("sc.st.table"))
        rows = [(t("stats.runs"), st["runs"]), (t("stats.wins"), st["wins"]),
                (t("stats.best_ante"), st["best_ante"]),
                (t("stats.best_wpm"), f"{st['best_wpm']:.0f} {t('play.wpm')}"),
                (t("stats.best_hand"), S.fmt_int(st["best_hand"])), (t("stats.hands"), st["hands"]),
                (t("stats.words"), S.fmt_int(st["words"])),
                (t("stats.unlocked"), f"{len(unlocked)}/{len(KC.KEYBOARDS)}")]
        y = page.y + 82
        for n, (label, val) in enumerate(rows):
            self._ledger_row(surf, page, y + 34 * n, label, val, n, strong=n in (2, 3))
        # a rubber stamp if the house has been beaten
        if st["wins"]:
            a = ease("out_back", (self.age - 0.7) / 0.3)
            if a > 0:
                img = fonts.text_outline(t("stats.wins").upper() + f" ×{st['wins']}", 30, C.shade(C.SIGNAL, 0.9),
                                         PAPER, 2, "title")
                rot = pygame.transform.rotozoom(img, 12, 0.6 + 0.4 * a)
                rot.set_alpha(200)
                surf.blit(rot, rot.get_rect(center=(page.right - 130, page.bottom - 80)))
        D.icon(surf, "knight", (page.x + 100, page.bottom - 66), 64, C.BRASS, angle=math.sin(self.age) * 3)

    def _school(self, surf, page) -> None:
        save = self.app.save
        self._head(surf, page, tg("sc.st.school"))
        done, stars = S.course_progress(save)
        n_les = len(TR.LESSONS)
        y = page.y + 82
        self._ledger_row(surf, page, y, tg("sc.st.lessons"), f"{done}/{n_les}", 0)
        self._ledger_row(surf, page, y + 34, tg("sc.st.stars"), f"{stars}/{3 * n_les} ★", 1)
        # one slot per lesson
        x0 = page.x + 50
        sy = y + 52
        cell = (page.w - 66) / n_les
        for i, les in enumerate(TR.LESSONS):
            s = S.lesson_rec(save, les.id).get("stars", 0)
            r = pygame.Rect(int(x0 + i * cell), sy, int(cell) - 3, 22)
            face = C.mix(C.shade(PAPER, 0.85), C.BRASS, s / 3) if s else C.shade(PAPER, 0.88)
            D.rrect(surf, face, r, 3)
            D.rrect(surf, C.INK, r, 3, 1)
        # best per mode
        hist = S.history(save)
        y2 = sy + 58
        self._ledger_row(surf, page, y2, tg("sc.st.tests"), len(hist), 2)
        pbs = sorted(S.pbs(save).items(), key=lambda kv: -kv[1]["wpm"])[:3]
        fonts.draw(surf, tg("sc.st.pbs"), (page.x + 44, y2 + 30), 20, C.SMOKE, "ui", "bottomleft")
        for n, (key, pb) in enumerate(pbs):
            self._ledger_row(surf, page, y2 + 64 + 34 * n, self._describe_key(key), f"{pb['wpm']:.0f} {t('rs.wpm')}",
                             3 + n, strong=n == 0)
        # trend of recent tests
        g = pygame.Rect(page.x + 44, page.bottom - 118, page.w - 60, 96)
        recent = [float(r["wpm"]) for r in hist][-20:]
        fonts.draw(surf, t("ts.recent"), (g.x, g.y - 4), 20, C.SMOKE, "ui", "bottomleft")
        if len(recent) < 2:
            fonts.draw(surf, tg("sc.st.empty"), g.center, 24, C.SMOKE, "ui", "center")
            return
        hi, lo = max(recent), min(recent)
        span = max(5.0, hi - lo)
        prog = ease("out_cubic", (self.age - 0.4) / 1.0)
        pts = []
        for i, v in enumerate(recent):
            x = g.x + i / (len(recent) - 1) * g.w
            yv = g.bottom - 8 - (v - lo) / span * (g.h - 22)
            pts.append((x, yv))
        cut = max(2, int(len(pts) * prog))
        pygame.draw.lines(surf, C.INK, False, [(x + 2, yv + 2) for x, yv in pts[:cut]], 4)
        pygame.draw.lines(surf, C.TANGERINE, False, pts[:cut], 4)
        for x, yv in pts[:cut]:
            pygame.draw.circle(surf, C.INK, (int(x), int(yv)), 4)
            pygame.draw.circle(surf, C.BRASS, (int(x), int(yv)), 2)
        fonts.draw(surf, f"max {hi:.0f}", (g.right, g.y - 4), 20, C.shade(C.SMOKE, 0.7), "ui", "bottomright")

    @staticmethod
    def _describe_key(key: str) -> str:
        parts = str(key).split(":")
        if parts[0] == "text":
            return S.safe_describe({"kind": "text", "lang": parts[1] if len(parts) > 1 else ""})
        try:
            return S.describe({"kind": "test", "mode": parts[0], "amount": int(parts[1]), "lang": parts[2],
                               "punct": parts[3] == "1"})
        except (IndexError, ValueError):
            return key


def open_stats(app) -> None:
    app.goto(StatsScene(app))


DEBUG_SCENES = {"stats": lambda app: StatsScene(app)}
