"""Home: the same items and progress lines as the terminal ``MenuScreen``, as a desk with your
keyboard on it. The description of the selected item gets typed on that keyboard."""

from __future__ import annotations

import math
import random
import sys

import pygame

from .. import __version__
from .. import config as C
from ..app import log_error, strict
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save, layout_of
from ..ui.logo import Logo
from ..ui.tween import Spring, ease
from ..ui.widgets import Menu, Row
from .base import Scene

MAIN = ("play", "learn", "free", "kb")
# a web page cannot be quit (the tab is closed instead): no Quit button there
MORE = ("howto", "stats", "options") if sys.platform == "emscripten" else ("howto", "stats", "options", "quit")
LAST = MORE[-1]                     # Esc from the main column jumps here (Quit on desktop)
ICONS = {"continue": "continue", "play": "play", "learn": "learn", "free": "free", "kb": "kb",
         "howto": "howto", "stats": "stats", "options": "options", "quit": "quit"}


class MenuScene(Scene):
    palette = "menu"
    music = "menu"
    key_sounds = True

    def __init__(self, app, select: str | None = None):
        super().__init__(app)
        self.saved = app.save.saved_run()
        self.main_ids = (["continue"] if self.saved else []) + list(MAIN)
        self.logo = Logo((52, 30), unit=50)
        n = len(self.main_ids)
        item_h, gap = (60, 11) if n > 4 else (64, 14)
        top = 212
        self.main = Menu([(i, self.label(i), {"icon": ICONS[i], "sub": self.status(i)}) for i in self.main_ids],
                         (56, top), width=486, item_h=item_h, gap=gap, audio=app.audio, align="left", size=30,
                         nudge=14, wrap=False)
        row_y = top + n * (item_h + gap) + 14
        widths = [max(96, fonts.measure(self.label(i), 22, "ui")[0] + 28) for i in MORE]
        gap_more = 10
        spare = 486 - sum(widths) - gap_more * (len(MORE) - 1)
        if spare > 0:                                # share what is left so the row spans the column
            widths = [w + spare // len(MORE) for w in widths]
        size_more = 22 if spare >= 0 else max(16, int(22 * (486 - gap_more * 3) / (486 - gap_more * 3 - spare)))
        self.more = Row([(i, self.label(i), {"w": w}) for i, w in zip(MORE, widths)], (56, row_y), width=114,
                        item_h=44, gap=gap_more, audio=app.audio, size=size_more, face=C.shade(C.CREAM, 0.9),
                        wrap=True)
        self.more.focused = False
        self.focus = "main"
        if select in self.main_ids:
            self.main.select(select)
        elif select in MORE:
            self.more.select(select)
            self.focus = "more"
        self._sync_focus()
        # the desk: description card + your keyboard
        self.layout = layout_of(app.save)
        self.kb = KeyboardView(design_from_save(app.save, self.layout), pygame.Rect(590, 372, 660, 300))
        self.card = pygame.Rect(600, 54, 636, 262)
        self.typed = 0.0
        self.typing_text = ""
        self.typing_for = None
        self._next_char = 0.0
        self.card_pop = Spring(1.0, 520, 20)
        self.rng = random.Random(7)
        self.ghost = 0.0
        self.new_player = self.is_new_player()

    # ------------------------------------------------------------ text
    def label(self, item: str) -> str:
        if item == "continue":
            return t("menu.continue")
        if item in MORE:
            return t("menu." + item)
        return t("home." + item)

    def status(self, item: str) -> str:
        """A short line of progress next to each main item (computed once per menu visit)."""
        cache = self.__dict__.setdefault("_status", {})
        if item not in cache:
            cache[item] = self._status_line(item)
        return cache[item]

    def _status_line(self, item: str) -> str:
        app, save = self.app, self.app.save
        try:
            if item == "continue":
                r = self.saved["run"]
                return f"Ante {r.get('ante', 1)} · {t('kb.' + r.get('keyboard', 'office'))} · ${r.get('money', 0)}"
            if item == "play":
                best = save["stats"].get("best_ante", 0)
                return t("home.best_ante", ante=best) if best else tg("gui.table_open")
            if item == "learn":
                from keycap_gambit import trainer as TR
                from keycap_gambit.practice import lesson_unlocked
                recs = save["lessons"]
                for n, les in enumerate(TR.LESSONS):
                    if not recs.get(les.id, {}).get("stars") and lesson_unlocked(app, n):
                        return t("home.next", n=n + 1)
                stars = sum(r.get("stars", 0) for r in recs.values())
                return t("home.course_done", stars=stars)
            if item == "free":
                best = max((pb.get("wpm", 0) for pb in save["pbs"].values()), default=0)
                return t("home.best_wpm", wpm=round(best)) if best else t("home.free_new")
            if item == "kb":
                from keycap_gambit.workshop import keyboard_summary
                return keyboard_summary(app)
        except Exception:
            if strict():
                raise
            log_error(f"menu status {item}")
            return ""
        return ""

    def is_new_player(self) -> bool:
        save = self.app.save
        return not (save["stats"].get("runs") or save["lessons"] or save["pbs"] or self.saved)

    @property
    def selected(self) -> str:
        return self.main.selected if self.focus == "main" else self.more.selected

    def _sync_focus(self) -> None:
        self.main.focused = self.focus == "main"
        self.more.focused = self.focus == "more"

    # ------------------------------------------------------------ lifecycle
    def enter(self):
        self.app.audio.keys.select_prefs(self.app.save["practice"], self.layout)

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        audio = self.app.audio
        if self.focus == "main":
            if key == "DOWN" and self.main.index == len(self.main_ids) - 1:
                self.focus = "more"
                audio.play("select")
            elif key in ("LEFT", "RIGHT"):
                self.focus = "more"
                audio.play("select")
            elif key == "ESC":
                self.focus = "more"
                self.more.select(LAST)
                audio.play("select")
            else:
                act = self.main.handle_key(key)
                if act:
                    self.open(act)
        else:
            if key in ("UP", "DOWN"):
                self.focus = "main"
                if key == "DOWN":
                    self.main.index = 0
                else:
                    self.main.index = len(self.main_ids) - 1
                audio.play("select")
            elif key == "ESC":
                if self.more.selected == "quit":
                    self.open("quit")
                elif self.more.selected != LAST:
                    self.more.select(LAST)
                    audio.play("select")
            else:
                act = self.more.handle_key(key)
                if act:
                    self.open(act)
        self._sync_focus()

    def on_text(self, ch):
        if ch == " ":
            act = (self.main if self.focus == "main" else self.more).handle_text(ch)
            if act:
                self.open(act)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.kb.press(code)
        else:
            self.kb.release(code)

    def on_mouse(self, kind, pos, button):
        if kind == "move":
            if any(b.hit(pos) for b in self.main.buttons):
                self.focus = "main"
            elif any(b.hit(pos) for b in self.more.buttons):
                self.focus = "more"
            self._sync_focus()
        act = self.main.handle_mouse(kind, pos, button) or self.more.handle_mouse(kind, pos, button)
        if act:
            self.open(act)
            return
        if kind == "down" and button == 1:
            code = self.kb.code_at(pos)
            if code:
                self.kb.press(code)
                self.app.audio.keys.down(code)
                self._mouse_key = code
            i = self.logo.index_at(pos)
            if i is not None:
                self.logo.tap(i)
                self.app.audio.play_switch("blue", gain=0.8)
        elif kind == "up":
            code = getattr(self, "_mouse_key", None)
            if code:
                self.kb.release(code)
                self.app.audio.keys.up(code)
                self._mouse_key = None

    def open(self, choice: str) -> None:
        app = self.app
        from . import continue_run, open_free, open_howto, open_learn, open_options, open_play, open_stats, \
            open_workshop
        if choice == "quit":
            app.quit()
            return
        actions = {"continue": continue_run, "play": open_play, "learn": open_learn, "free": open_free,
                   "kb": open_workshop, "howto": open_howto, "stats": open_stats, "options": open_options}
        fn = actions.get(choice)
        if fn:
            fn(app)

    # ------------------------------------------------------------ frame
    def update(self, dt):
        self.logo.update(dt)
        self.main.update(dt)
        self.more.update(dt)
        self.kb.update(dt)
        self.card_pop.update(dt)
        sel = self.selected
        if sel != self.typing_for:
            self.typing_for = sel
            dkey = "home.continue.d" if sel == "continue" else f"home.{sel}.d"
            self.typing_text = t(dkey)
            self.typed = 0.0
            self._next_char = 0.12
            self.card_pop.value = 0.94
            self.kb.set_targets(())
        # the ghost typist
        if self.typed < len(self.typing_text):
            self._next_char -= dt
            while self._next_char <= 0 and self.typed < len(self.typing_text):
                ch = self.typing_text[int(self.typed)]
                self.typed += 1
                code = code_for(ch, self.layout) if ch.strip() else "Space"
                self.kb.tap(code)
                gap = self.rng.uniform(0.022, 0.06)
                if ch in " ,.":
                    gap += self.rng.uniform(0.02, 0.08)
                self._next_char += gap
            nxt = self.typing_text[int(self.typed)] if self.typed < len(self.typing_text) else ""
            self.kb.set_targets([code_for(nxt, self.layout) if nxt.strip() else "Space"] if nxt else ())
        else:
            self.kb.set_targets(())
        # now and then the logo types itself
        self.ghost -= dt
        if self.ghost <= 0:
            self.ghost = self.rng.uniform(2.5, 5.0)
            self.logo.tap(self.rng.randrange(len(self.logo.caps)), 0.8)

    def draw(self, surf):
        self.logo.draw(surf)
        st = tg("gui.sticker")
        sw, sh = D.sticker_size(st, 20, 200, pad=(12, 8))
        sr = pygame.Rect(0, 0, sw, sh)
        sr.center = (488, 125)
        D.sticker(surf, sr, fill=C.SIGNAL, angle=7 + math.sin(self.age * 1.7) * 1.2, text=st, size=20,
                  color=C.CREAM, shadow=3)
        fonts.draw(surf, tg("gui.tagline"), (58, 168), 24, C.SMOKE, "ui")
        self.main.draw(surf)
        self.more.draw(surf)
        self._draw_card(surf)
        self.kb.draw(surf)
        if self.new_player:
            self._draw_tip(surf)
        hint = t("home.hint")
        items = [(p.split(" ", 1)[0], p.split(" ", 1)[1] if " " in p else "") for p in hint.split(" · ")]
        D.hint_row(surf, (56, C.H - 16), items, size=20, anchor="bottomleft")
        gfx = "OpenGL" if self.app.renderer.kind == "gl" else "soft"
        snd = "♪" if self.app.audio.active else "♪ —"
        fonts.draw(surf, f"v{__version__} · {gfx} · {snd}", (C.W - 14, C.H - 8), 18, C.HINT, "ui",
                   "bottomright")

    def _draw_card(self, surf):
        sel = self.selected
        k = self.card_pop.value
        r = self.card
        rr = pygame.Rect(0, 0, int(r.w * k), int(r.h * k))
        rr.center = r.center
        D.panel(surf, rr, fill=C.CREAM, shadow=7, radius=6)
        if k < 0.995:
            return
        # header strip like a printed ticket: icon, title, status
        D.icon(surf, ICONS[sel], (r.right - 64, r.y + 62), 84, angle=-6)
        title = self.label(sel).upper()
        fs = fonts.fit_size(title, 34, r.w - 170, "title")
        fonts.draw(surf, title, (r.x + 26, r.y + 24), fs, C.INK, "title")
        D.scribble_underline(surf, r.x + 26, r.x + 26 + fonts.measure(title, fs, "title")[0], r.y + 26 + fs + 8,
                             C.TANGERINE if sel != "quit" else C.SIGNAL, seed=len(title))
        st = self.status(sel) if sel in self.main_ids else ""
        if st:
            fonts.draw(surf, st, (r.x + 26, r.y + 92), 22, C.shade(C.PLUM, 1.25), "ui")
        # the typed description
        shown = self.typing_text[:int(self.typed)]
        lines = fonts.wrap(self.typing_text, 22, r.w - 60, "mono")
        y = r.y + 132
        left = len(shown)
        caret = None
        for ln in lines:
            part = ln[:max(0, left)]
            if part:
                img = fonts.text(part, 22, C.INK, "mono")
                surf.blit(img, (r.x + 28, y))
            if 0 <= left <= len(ln) and caret is None:
                caret = (r.x + 28 + fonts.measure(part, 22, "mono")[0] if part else r.x + 28, y)
            left -= len(ln) + 1
            y += 30
        if caret is None:
            caret = (r.x + 28, y)
        if (self.age * 2.2) % 1 < 0.6 or self.typed < len(self.typing_text):
            pygame.draw.rect(surf, C.TANGERINE, (caret[0] + 1, caret[1] + 3, 3, 24))

    def _draw_tip(self, surf):
        k = ease("out_back", (self.age - 0.6) / 0.5)
        if k <= 0:
            return
        # on the desk between the card and the keyboard, never over the card's text
        text = t("home.tip_new")
        size = 19
        w, h = D.sticker_size(text, size, 480, pad=(14, 8))
        while h > 86 and size > 14:
            size -= 1
            w, h = D.sticker_size(text, size, 480, pad=(14, 8))
        r = pygame.Rect(0, 0, w, h)
        r.center = (842, 369 + int((1 - k) * 30))
        D.sticker(surf, r, fill=C.BRASS, angle=-2 + math.sin(self.age * 1.1) * 0.6, text=text, size=size,
                  color=C.INK, shadow=4)
