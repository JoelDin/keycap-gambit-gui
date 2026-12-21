"""Play: choose your keyboard (the terminal's KeyboardSelectScreen) and the registry hooks
``open_play`` / ``continue_run`` (the terminal's ``App.resume_run``)."""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import content as KC
from keycap_gambit import words as W
from keycap_gambit.engine import Run, Shop

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import code_for, layout_of
from ..ui.particles import Particles
from ..ui.tween import Spring, ease, wobble
from . import run_common as R
from .base import Scene


# ================================================================== registry hooks
def open_play(app) -> None:
    app.goto(KeyboardSelectScene(app))


def continue_run(app) -> None:
    """Resume the saved run exactly where it was (same rules as the terminal ``resume_run``)."""
    from .run_blind import BlindSelectScene
    from .run_cashout import CashOutScene
    from .run_end import GameOverScene, VictoryScene
    from .run_play import PlayScene
    from .run_shop import ShopScene
    snap = app.save.saved_run()
    run = app.load_saved_run()
    if run is None:
        from . import go_menu
        go_menu(app, "play")
        return
    app.run = run
    phase = snap.get("phase")
    if phase == "victory":
        nxt = lambda: app.goto(VictoryScene(app))  # noqa: E731
    elif phase == "shop":
        shop = Shop.from_dict(run, snap["shop"]) if snap.get("shop") else None
        nxt = lambda: app.goto(ShopScene(app, shop))  # noqa: E731
    elif phase == "play" and run.in_blind and run.blind_beaten():
        nxt = lambda: app.goto(CashOutScene(app))  # noqa: E731
    elif phase == "play" and run.in_blind and run.hands_left <= 0:
        nxt = lambda: app.goto(GameOverScene(app))  # noqa: E731
    elif phase == "play" and run.in_blind:
        hand = snap.get("hand")
        nxt = lambda: app.goto(PlayScene(app, hand), "ink")  # noqa: E731
    else:
        nxt = lambda: app.goto(BlindSelectScene(app))  # noqa: E731
    app.goto(R.RunLoading(app, f"ANTE {run.ante} · {t('kb.' + run.kb.id)}", nxt, duration=0.9,
                          color=R.deck_color(run.kb.id)))


def start_run(app, kb_id: str) -> None:
    """A brand new run with ``kb_id`` (abandons the saved one, like the terminal)."""
    from .run_blind import BlindSelectScene
    app.discard_saved_run()
    seed = app.args.seed if getattr(app.args, "seed", None) is not None else random.randrange(1 << 30)
    app.run = Run(kb_id, app.typing_lang, seed=seed)
    R.apply_debug(app.run, app.args)
    app.goto(R.RunLoading(app, f"ANTE 1 · {t('kb.' + kb_id)}", lambda: app.goto(BlindSelectScene(app)),
                          color=R.deck_color(kb_id)))


# ================================================================== keyboard select
class KeyboardSelectScene(Scene):
    """Seven keyboards as seven keycaps in a row; the chosen one's perk on a card; your keyboard
    below with its starting switches, so you can type to hear how it sounds."""

    palette = "blind"
    music = "menu"

    CAP_W, CAP_H, GAP = 128, 104, 20

    def __init__(self, app):
        super().__init__(app)
        self.i = 0
        n = len(KC.KEYBOARDS)
        x0 = C.W // 2 - (n * self.CAP_W + (n - 1) * self.GAP) // 2
        self.caps = [pygame.Rect(x0 + k * (self.CAP_W + self.GAP), 108, self.CAP_W, self.CAP_H) for k in range(n)]
        self.lifts = [Spring(0.0, 420, 18) for _ in range(n)]
        self.press = [Spring(0.0, 700, 26) for _ in range(n)]
        self.card_pop = Spring(1.0, 500, 18)
        self.play_press = Spring(0.0, 700, 26)
        self.play_rect = pygame.Rect(908, 270, 248, 92)
        self.layout = layout_of(app.save)
        self.board = R.make_board(app, pygame.Rect(116, 444, 1048, 240), frow=False)
        self.fx = Particles(300)
        self.saved = app.save.saved_run() is not None
        self._down = None
        self._sync_board()

    @property
    def kb(self):
        return KC.KEYBOARDS[self.i]

    def unlocked(self, k=None) -> bool:
        return self.app.save.is_unlocked((k or self.kb).id)

    def _sync_board(self) -> None:
        kb = self.kb
        self.board.set_colors(R.board_colors(self.app, kb.start_switches))
        self.board.dim = 0.0 if self.unlocked() else 0.55

    def select(self, i: int) -> None:
        i %= len(KC.KEYBOARDS)
        if i != self.i:
            self.i = i
            self.app.audio.play("select")
            self.card_pop.value = 0.93
            self.lifts[i].push(6)
            self._sync_board()

    # ------------------------------------------------------------ input
    def start(self) -> None:
        if not self.unlocked():
            self.app.audio.play("error")
            self.lifts[self.i].push(-14)
            self.app.toast(t("kb.locked"), "bad", 1.2)
            return
        self.app.audio.play("confirm")
        self.play_press.value = 1.0
        r = self.caps[self.i]
        self.fx.burst(r.center, 18, "cap", letters="KEYCAP", colors=[R.deck_color(self.kb.id), C.CREAM, C.BRASS])
        start_run(self.app, self.kb.id)

    def on_key(self, key, mods):
        if key == "LEFT":
            self.select(self.i - 1)
        elif key == "RIGHT":
            self.select(self.i + 1)
        elif key == "ESC":
            from . import go_menu
            self.app.audio.play("back")
            go_menu(self.app, "play", "ink")
        elif key == "ENTER":
            self.start()

    def on_text(self, ch):
        """Type to hear the keyboard (the starting switches sound on their keys)."""
        kb = self.kb
        base = W.strip_accents(ch)
        sid = kb.start_switches.get(base)
        prof = KC.SWITCH_BY_ID[sid].sound if sid else kb.sound
        self.app.audio.play_switch(prof, space=(ch == " "))
        code = "Space" if ch == " " else code_for(ch, self.layout)
        if code and code not in self.app.held_codes:
            self.board.tap(code)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.board.press(code)
        else:
            self.board.release(code)

    def on_mouse(self, kind, pos, button):
        if kind == "move":
            for k, r in enumerate(self.caps):
                if r.collidepoint(pos):
                    self.select(k)
        elif kind == "down" and button == 1:
            for k, r in enumerate(self.caps):
                if r.collidepoint(pos):
                    self._down = k
                    self.press[k].target = 1.0
            if self.play_rect.collidepoint(pos):
                self._down = "play"
                self.play_press.target = 1.0
            code = self.board.code_at(pos)
            if code:
                self.board.press(code)
                self._mkey = code
                kb = self.kb
                ch = next((c for c in KC.ALL_KEYS if code_for(c, self.layout) == code), None)
                sid = kb.start_switches.get(ch) if ch else None
                self.app.audio.play_switch(KC.SWITCH_BY_ID[sid].sound if sid else kb.sound, space=code == "Space")
        elif kind == "up" and button == 1:
            was, self._down = self._down, None
            for s in self.press:
                s.target = 0.0
            self.play_press.target = 0.0
            if was == "play" and self.play_rect.collidepoint(pos):
                self.start()
            elif isinstance(was, int) and self.caps[was].collidepoint(pos):
                if was == self.i:
                    self.start()
                else:
                    self.select(was)
            mk = getattr(self, "_mkey", None)
            if mk:
                self.board.release(mk)
                self._mkey = None
        elif kind == "up" and button == 3:
            self.on_key("ESC", None)

    # ------------------------------------------------------------ frame
    def update(self, dt):
        for k in range(len(self.caps)):
            self.lifts[k].target = 1.0 if k == self.i else 0.0
            self.lifts[k].update(dt)
            self.press[k].update(dt)
        self.card_pop.update(dt)
        self.play_press.update(dt)
        self.board.update(dt)
        self.fx.update(dt)

    def draw(self, surf):
        R.title(surf, t("kb.title").upper(), (60, 26), 42, C.BRASS, underline=C.TANGERINE)
        n = len(KC.KEYBOARDS)
        fonts.draw(surf, f"{self.i + 1}/{n}", (C.W - 60, 40), 26, C.SMOKE, "title", "topright")
        # the seven decks as keycaps
        for k, kb in enumerate(KC.KEYBOARDS):
            r = self.caps[k]
            lift = self.lifts[k].value
            sel = k == self.i
            un = self.unlocked(kb)
            face = R.deck_color(kb.id) if un else C.shade(C.PLUM, 0.9)
            rr = r.move(0, -int(14 * lift))
            ang = wobble(self.age, k * 1.7, 0.8) * 1.2 * lift
            img = pygame.Surface((r.w + 12, r.h + 12), pygame.SRCALPHA)
            fr = D.keycap(img, pygame.Rect(2, 2, r.w, r.h), face, None, depth=10, press=self.press[k].value,
                          shadow=5 + int(3 * lift), radius=8)
            D.icon(img, "kb" if un else "lock", (fr.centerx, fr.centery - 2), int(fr.h * 0.62),
                   color=None if un else C.SMOKE)
            if abs(ang) > 0.05:
                img = pygame.transform.rotozoom(img, ang, 1.0)
            surf.blit(img, img.get_rect(center=(rr.centerx + 4, rr.centery + 4)))
            if sel:
                pygame.draw.rect(surf, C.BRASS, rr.inflate(12, 12), 3, 10)
            name = t("kb." + kb.id)
            ncol = C.CREAM if sel else (C.SMOKE if un else C.shade(C.SMOKE, 0.7))
            if fonts.measure(name, 20, "ui")[0] <= r.w + 14:
                fonts.draw(surf, name, (r.centerx, r.bottom + 12), 20, ncol, "ui", "midtop")
            else:   # long names ("Machine à Écrire") go on two lines
                lines = fonts.wrap(name, 18, r.w + 14, "ui")
                if len(lines) > 2:
                    lines = [lines[0], fonts.clip(" ".join(lines[1:]), 18, r.w + 14)]
                for j, ln in enumerate(lines):
                    fonts.draw(surf, fonts.clip(ln, 18, r.w + 18), (r.centerx, r.bottom + 8 + j * 19), 18, ncol,
                               "ui", "midtop")
        self._draw_card(surf)
        self._draw_play(surf)
        self.board.draw(surf)
        if not self.unlocked():
            br = self.board.rect
            R.stamp(surf, t("kb.locked"), br.center, 40, C.SIGNAL, angle=-8)
        self.fx.draw(surf)
        R.hint(surf, t("kb.hint"))

    def _draw_card(self, surf):
        kb = self.kb
        un = self.unlocked()
        k = self.card_pop.value
        base = pygame.Rect(116, 262, 770, 166)
        r = pygame.Rect(0, 0, int(base.w * k), int(base.h * k))
        r.center = base.center
        D.panel(surf, r, fill=C.CREAM, shadow=7, radius=6)
        if k < 0.99:
            return
        col = R.deck_color(kb.id)
        pygame.draw.rect(surf, col, (r.x + 2, r.y + 2, 14, r.h - 4), 0, 4)
        pygame.draw.line(surf, C.INK, (r.x + 16, r.y + 2), (r.x + 16, r.bottom - 3), 2)
        name = t("kb." + kb.id).upper()
        fs = fonts.fit_size(name, 32, r.w - 80, "title")
        fonts.draw(surf, name, (r.x + 34, r.y + 16), fs, C.INK, "title")
        if un:
            fonts.draw(surf, R.tg("run.perk").upper(), (r.x + 34, r.y + 64), 18, C.shade(C.PLUM, 1.3), "title")
            for j, ln in enumerate(fonts.wrap(t("kbd." + kb.id), 26, r.w - 70)[:3]):
                fonts.draw(surf, ln, (r.x + 34, r.y + 88 + j * 26), 26, C.INK, "ui")
        else:
            D.icon(surf, "lock", (r.right - 56, r.y + 52), 56)
            un_ = kb.unlock
            msg = t("kb.unlock_win") if un_ and un_[0] == "win" else t("kb.unlock_ante", n=un_[1] if un_ else 0)
            fonts.draw(surf, msg, (r.x + 34, r.y + 74), 28, C.OXBLOOD, "ui")
            for j, ln in enumerate(fonts.wrap(t("kbd." + kb.id), 22, r.w - 70)[:2]):
                fonts.draw(surf, ln, (r.x + 34, r.y + 108 + j * 24), 22, C.shade(C.SMOKE, 0.7), "ui")

    def _draw_play(self, surf):
        r = self.play_rect
        un = self.unlocked()
        face = C.BRASS if un else C.mix(C.SMOKE, C.PLUM, 0.5)
        pulse = 1 + 0.03 * math.sin(self.age * 4) if un else 1
        rr = pygame.Rect(0, 0, int(r.w * pulse), int(r.h * pulse))
        rr.center = r.center
        D.keycap(surf, rr, face, t("home.play").upper(), C.INK, depth=10, press=self.play_press.value, shadow=6,
                 size=34, kind="title", sub="Enter", radius=8)
        y = r.bottom + 22
        lang = self.app.typing_lang
        fonts.draw(surf, R.tg("run.typing_lang", lang=t("langname." + lang)), (r.centerx, y), 22, C.SMOKE, "ui",
                   "midtop")
        if self.saved:
            note = pygame.Rect(0, 0, 250, 74)
            note.midtop = (r.centerx, y + 32)
            D.sticker(surf, note, fill=C.SIGNAL, angle=-3 + math.sin(self.age * 1.3) * 0.8, text=t("kb.overwrite"),
                      size=18, color=C.CREAM, shadow=4)


# ================================================================== debug / harness
def _debug_run(app, kb="redmech", **kw):
    run = Run(kb, app.typing_lang, seed=kw.get("seed", 7))
    run.money = kw.get("money", 9)
    for gid in kw.get("gadgets", ()):
        run.add_gadget(gid)
    run.switches.update(kw.get("switches", {}))
    if kw.get("ante"):
        run.ante = kw["ante"]
        run.stats["max_ante"] = kw["ante"]
    if kw.get("blind") is not None:
        run.blind_idx = kw["blind"]
    app.run = run
    return run


def _loading(app):
    _debug_run(app)
    return R.RunLoading(app, f"ANTE 1 · {t('kb.redmech')}", lambda: None, duration=4)


DEBUG_SCENES = {
    "run_select": KeyboardSelectScene,
    "run_loading": _loading,
}

__all__ = ["open_play", "continue_run", "start_run", "KeyboardSelectScene", "DEBUG_SCENES", "tg", "ease"]
