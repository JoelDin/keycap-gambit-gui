"""Options: the terminal ``OptionsOverlay`` rows plus the desktop-only ones, as an overlay that
works over the home menu and over the run's pause menu.

    ↑ ↓            row (mouse: hover)
    ← → / Space    change (mouse: click ◀ ▶ or the control, wheel, drag a fader)
    Esc / Enter    close (as in the terminal; mouse: the Esc cap or a right click)

The language re-labels everything live. Desktop settings go through ``app.set_gui_pref``
(fullscreen, shaders, effects quality, CRT, screen shake) and live in ``save["gui"]``.
"""

from __future__ import annotations

import sys

import pygame

from keycap_gambit import words as W

from .. import config as C
from ..i18n import NATIVE_NAMES, UI_LANGS, get_lang, set_lang, t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.tween import Spring, clamp
from .base import Overlay
from .workshop import Dial, dial_rects, draw_dial, draw_hints

GAME = ["ui_lang", "typing_lang", "sound", "sfx_vol", "music_vol", "music_in_game", "error_sound"]
# a web page has no window to make fullscreen (F11 does that) and no OpenGL shaders
WINDOW = (["fx_quality", "crt", "shake"] if sys.platform == "emscripten"
          else ["fullscreen", "shaders", "fx_quality", "crt", "shake"])
LAYOUT = [("sec", "game")] + GAME + [("sec", "window")] + WINDOW
ITEMS = GAME + WINDOW
KIND = {"ui_lang": "choice", "typing_lang": "choice", "fx_quality": "choice", "sfx_vol": "fader",
        "music_vol": "fader"}
FX_LEVELS = ["high", "low"]

PANEL = pygame.Rect(0, 0, 820, 668 - 42 * (5 - len(WINDOW)))
PANEL.center = (640, 348)
ROW_H, SEC_H = 38, 34


class OptionsOverlay(Overlay):
    palette = "options"
    dim = 175

    def __init__(self, app):
        super().__init__(app)
        self.i = 0
        self.k = Spring(0.0, 360, 21)
        self.k.target = 1.0
        self.dials = {it: Dial() for it in ITEMS}
        self.knobs = {it: Spring(float(app.save[it]), 520, 26) for it in ("sfx_vol", "music_vol")}
        self.leds = {it: Spring(1.0 if self.flag(it) else 0.0, 600, 24) for it in ITEMS if self.kind(it) == "toggle"}
        self.nudge = {it: Spring(0.0, 420, 22) for it in ITEMS}
        self.lang0 = get_lang()
        self.closing = None
        self._drag = None
        self.stamp = Spring(0.0, 300, 12)

    # ------------------------------------------------------------------ model
    @staticmethod
    def kind(item: str) -> str:
        return KIND.get(item, "toggle")

    def flag(self, item: str) -> bool:
        app = self.app
        if item in ("sound", "music_in_game", "error_sound"):
            return bool(app.save[item])
        if item == "fullscreen":
            return bool(app.fullscreen if not app.headless else app.gui_pref("fullscreen"))
        if item == "shaders":
            return app.gui_pref("renderer") != "soft"
        return bool(app.gui_pref(item))

    def label(self, item: str) -> str:
        return {"ui_lang": t("opt.ui_lang"), "typing_lang": t("opt.type_lang"), "sound": t("opt.sound"),
                "sfx_vol": t("opt.sfx_vol"), "music_vol": t("opt.music_vol"), "music_in_game": t("opt.music_game"),
                "error_sound": t("opt.error_sound"), "fullscreen": tg("gui.opt.fullscreen"),
                "shaders": tg("gui.opt.shaders"),
                "fx_quality": tg("gui.opt.fx"), "crt": tg("gui.opt.crt"), "shake": tg("gui.opt.shake")}[item]

    def value(self, item: str) -> str:
        save = self.app.save
        if item == "ui_lang":
            return NATIVE_NAMES[get_lang()]
        if item == "typing_lang":
            lang = save["typing_lang"]
            return NATIVE_NAMES.get(lang, lang) if lang else t("opt.type_lang_same", lang=NATIVE_NAMES[get_lang()])
        if item == "fx_quality":
            q = self.app.gui_pref("fx_quality")
            return tg("gui.opt.fx." + (q if q in FX_LEVELS else "high"))
        if item in ("sfx_vol", "music_vol"):
            return f"{int(round(save[item] * 100))}%"
        return t("yes") if self.flag(item) else t("no")

    def change(self, item: str, d: int) -> None:
        """Same effects as the terminal OptionsOverlay (plus the desktop settings)."""
        app, save, audio = self.app, self.app.save, self.app.audio
        if item == "ui_lang":
            cur = UI_LANGS.index(get_lang()) if get_lang() in UI_LANGS else 0
            lang = UI_LANGS[(cur + d) % len(UI_LANGS)]
            set_lang(lang)
            save["ui_lang"] = lang
            self.stamp.value = 1.0
        elif item == "typing_lang":
            opts = [None] + list(W.LANGS_TYPING)
            cur = opts.index(save["typing_lang"]) if save["typing_lang"] in opts else 0
            save["typing_lang"] = opts[(cur + d) % len(opts)]
            if app.run:
                app.run.typing_lang = app.typing_lang
        elif item in ("sound", "music_in_game", "error_sound"):
            save[item] = not save[item]
            if item == "sound":
                audio.set_enabled(save["sound"] and not getattr(app.args, "mute", False))
        elif item in ("sfx_vol", "music_vol"):
            self.set_volume(item, save[item] + 0.1 * d)
            return
        elif item == "fullscreen":
            app.set_gui_pref("fullscreen", not self.flag("fullscreen"))
        elif item == "shaders":
            app.set_gui_pref("renderer", "soft" if self.flag("shaders") else "auto")
        elif item == "fx_quality":
            q = app.gui_pref("fx_quality")
            app.set_gui_pref("fx_quality", FX_LEVELS[(FX_LEVELS.index(q) + d) % 2] if q in FX_LEVELS else "low")
        elif item in ("crt", "shake"):
            app.set_gui_pref(item, not self.flag(item))
            if item == "shake" and self.flag("shake"):
                app.fx.shake(7)
        self.dials[item].hit(d)
        self._click()

    def set_volume(self, item: str, v: float) -> None:
        save, audio = self.app.save, self.app.audio
        v = round(clamp(v), 1)
        if abs(v - save[item]) < 1e-6:
            return
        d = 1 if v > save[item] else -1
        save[item] = v
        audio.set_volumes(sfx=save["sfx_vol"], music=save["music_vol"])
        self.dials[item].hit(d)
        self._click()

    def _click(self) -> None:
        app = self.app
        kb = getattr(getattr(app, "run", None), "kb", None)
        app.audio.play_switch(getattr(kb, "sound", "blue") or "blue")

    def close(self) -> None:
        if self.closing is not None:
            return
        self.app.save.write()
        self.app.audio.play("back")
        self.closing = 0.0
        self.k.target = 0.0

    def _finish(self) -> None:
        app = self.app
        changed = get_lang() != self.lang0
        if app.top is self:
            app.pop()
        if not changed:
            return
        for sc in [app.scene] + list(app.overlays):         # screens below re-label themselves if they can
            fn = getattr(sc, "relabel", None)
            if callable(fn):
                fn()
        from .menu import MenuScene
        if isinstance(app.scene, MenuScene) and not app.overlays:
            from . import go_menu
            go_menu(app, "options", "cut")

    # ------------------------------------------------------------------ geometry
    def rows(self) -> list:
        """[(item or None, rect)] for the current panel position (sections have item None)."""
        r = self.panel_rect()
        y = r.y + 54
        out = []
        for e in LAYOUT:
            if isinstance(e, tuple):
                out.append((None, pygame.Rect(r.x + 24, y, r.w - 48, SEC_H), e[1]))
                y += SEC_H
            else:
                out.append((e, pygame.Rect(r.x + 18, y, r.w - 36, ROW_H), None))
                y += ROW_H + 4
        return out

    def panel_rect(self) -> pygame.Rect:
        k = self.k.value
        return PANEL.move(0, int((1 - k) * 80))

    def control_rect(self, row: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(row.right - 330, row.y + 3, 322, row.h - 6)

    def close_rect(self) -> pygame.Rect:
        r = self.panel_rect()
        return pygame.Rect(r.right - 74, r.y + 7, 60, 30)

    def groove(self, ctl: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(ctl.x + 10, ctl.centery - 5, ctl.w - 90, 10)

    # ------------------------------------------------------------------ input
    def on_key(self, key, mods):
        if self.closing is not None:
            return
        if key in ("ESC", "ENTER"):
            self.close()
        elif key in ("UP", "DOWN"):
            self.i = (self.i + (-1 if key == "UP" else 1)) % len(ITEMS)
            self.app.audio.play("select")
        elif key in ("LEFT", "RIGHT"):
            self.change(ITEMS[self.i], -1 if key == "LEFT" else 1)

    def on_text(self, ch):
        if ch == " " and self.closing is None:
            self.change(ITEMS[self.i], 1)

    def on_mouse(self, kind, pos, button):
        if self.closing is not None:
            return
        if kind == "up":
            self._drag = None
        if kind == "down" and button == 3:
            self.close()
            return
        if kind == "down" and button == 1 and self.close_rect().collidepoint(pos):
            self.close()
            return
        hit = None
        for item, rect, _sec in self.rows():
            if item and rect.collidepoint(pos):
                hit = (item, rect)
                break
        if self._drag and kind == "move":
            item, ctl = self._drag
            g = self.groove(ctl)
            self.set_volume(item, (pos[0] - g.x) / max(1, g.w))
            return
        if hit is None:
            if kind == "down" and button == 1 and not self.panel_rect().collidepoint(pos):
                self.close()
            return
        item, rect = hit
        n = ITEMS.index(item)
        if kind == "move":
            if n != self.i:
                self.i = n
                self.app.audio.play("select", 0.5)
            return
        if kind == "wheel":
            self.i = n
            self.change(item, 1 if button > 0 else -1)
            return
        if kind == "down" and button == 1:
            self.i = n
            ctl = self.control_rect(rect)
            k = self.kind(item)
            if k == "fader":
                g = self.groove(ctl)
                if g.inflate(30, 30).collidepoint(pos):
                    self._drag = (item, ctl)
                    self.set_volume(item, (pos[0] - g.x) / max(1, g.w))
                elif pos[0] > g.right:
                    self.change(item, 1)
            elif k == "choice":
                left, _well, _right = dial_rects(ctl)
                self.change(item, -1 if left.collidepoint(pos) else 1)
            else:
                self.change(item, 1)

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        self.k.update(dt)
        self.stamp.update(dt)
        for d in self.dials.values():
            d.update(dt)
        for it, sp in self.knobs.items():
            sp.target = float(self.app.save[it])
            sp.update(dt)
        for it, sp in self.leds.items():
            sp.target = 1.0 if self.flag(it) else 0.0
            sp.update(dt)
        for n, it in enumerate(ITEMS):
            self.nudge[it].target = 8.0 if n == self.i else 0.0
            self.nudge[it].update(dt)
        if self.closing is not None:
            self.closing += dt
            if self.closing >= 0.16:
                self.closing = None
                self._finish()

    def draw(self, surf):
        a = self.dim
        if self.closing is not None:
            a = int(self.dim * max(0.0, 1 - self.closing / 0.16))
        self.draw_backdrop(surf, a)
        r = self.panel_rect()
        D.panel(surf, r, fill=C.LACQUER, shadow=8, header=t("opt.title"), header_fill=C.PLUM)
        cr = self.close_rect()
        D.keycap(surf, cr, C.shade(C.CREAM, 0.9), "Esc", C.INK, depth=5, size=18, radius=4)
        for item, rect, sec in self.rows():
            if item is None:
                lab = tg("gui.opt.sec." + sec).upper()
                img = fonts.text(lab, 17, C.TANGERINE, "title")
                surf.blit(img, (rect.x, rect.centery - img.get_height() // 2 + 2))
                D.dashed_line(surf, C.shade(C.TANGERINE, 0.5), (rect.x + img.get_width() + 12, rect.centery + 2),
                              (rect.right, rect.centery + 2), 6, 5, 2)
                continue
            self._draw_row(surf, item, rect)
        # what's under the hood
        audio = self.app.audio
        b = audio.backend if audio.backend else t("opt.no_audio")
        gfx = tg("gui.renderer." + ("gl" if self.app.renderer.kind == "gl" else "soft"))
        line = f"{tg('gui.opt.renderer', r=gfx)}   ·   {t('opt.backend', b=b)}"
        fonts.draw(surf, fonts.clip(line, 18, r.w - 40, "ui"), (r.x + 22, r.bottom - 14), 18, C.SMOKE, "ui",
                   "bottomleft")
        if self.stamp.value > 0.01:
            st = pygame.Rect(0, 0, 200, 46)
            st.center = (r.right - 150, r.y + 20)
            D.sticker(surf, st, fill=C.BRASS, angle=6 + 10 * self.stamp.value, text=NATIVE_NAMES[get_lang()],
                      size=24, color=C.INK, kind="title", shadow=4)
        draw_hints(surf, (C.W // 2, C.H - 5), t("opt.hint"), size=19, color=C.CREAM)

    def _draw_row(self, surf, item, rect):
        sel = ITEMS.index(item) == self.i
        if sel:
            D.rrect(surf, C.PLUM, rect, 6)
            pygame.draw.rect(surf, C.BRASS, (rect.x, rect.y + 6, 5, rect.h - 12), 0, 2)
        ctl = self.control_rect(rect)
        maxw = ctl.x - rect.x - 30
        lab = self.label(item)
        fs = fonts.fit_size(lab, 26, maxw, "ui", 17)
        fonts.draw_cap(surf, fonts.clip(lab, fs, maxw, "ui"), rect.x + 16 + self.nudge[item].value, rect.centery, fs,
                       C.BRASS if sel else C.CREAM, "ui")
        k = self.kind(item)
        if k == "choice":
            draw_dial(surf, ctl, self.value(item), sel, self.dials[item], size=23)
        elif k == "fader":
            g = self.groove(ctl)
            D.rrect(surf, C.INK, g.inflate(6, 6), 6)
            v = self.knobs[item].value
            fill = pygame.Rect(g.x, g.y, int(g.w * clamp(v)), g.h)
            if fill.w > 0:
                D.rrect(surf, C.BRASS if sel else C.SMOKE, fill, 4)
            for n in range(11):
                x = g.x + g.w * n // 10
                pygame.draw.line(surf, C.shade(C.SMOKE, 0.7), (x, g.bottom + 6), (x, g.bottom + 9), 2)
            kx = g.x + int(g.w * clamp(v))
            D.keycap(surf, pygame.Rect(kx - 12, g.centery - 16, 24, 30), C.BRASS if sel else C.CREAM, depth=6,
                     shadow=3, radius=5, press=self.dials[item].left.value * 0.5)
            fonts.draw_cap(surf, self.value(item), ctl.right - 6, ctl.centery, 23, C.BRASS if sel else C.CREAM, "ui",
                           "right")
        else:
            on = self.flag(item)
            cap = pygame.Rect(ctl.right - 112, ctl.y - 1, 54, ctl.h + 2)
            D.keycap(surf, cap, C.BRASS if sel else C.shade(C.CREAM, 0.9), None, depth=7,
                     press=0.85 * self.leds[item].value, shadow=3, radius=5)
            led = (cap.right + 20, cap.centery)
            pygame.draw.circle(surf, C.INK, led, 9)
            pygame.draw.circle(surf, C.mix(C.shade(C.SMOKE, 0.45), C.MINT, self.leds[item].value), led, 6)
            if on:
                pygame.draw.circle(surf, C.shade(C.MINT, 1.3), (led[0] - 2, led[1] - 2), 2)
            fonts.draw_cap(surf, self.value(item), cap.x - 14, ctl.centery, 23, C.BRASS if sel else C.SMOKE, "ui",
                           "right")


def open_options(app) -> None:
    app.push(OptionsOverlay(app))


def _over_home(app):
    from .menu import MenuScene

    class _Home(MenuScene):
        def enter(self):
            super().enter()
            self.app.push(OptionsOverlay(self.app))

    return _Home(app, "options")


DEBUG_SCENES = {"options": _over_home}
