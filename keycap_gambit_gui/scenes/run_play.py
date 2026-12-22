"""The hand (the terminal's PlayScreen): type the words, then watch the count.

Same rules, flow and save points as ``keycap_gambit/app.py`` ``PlayScreen``: the hand being typed
is saved with ``TypingSession.to_dict`` + ``Run.hand_tracking`` and restored with the clock stopped
until the next key; Tab discards before starting; bosses change the words, how they look, the
rules or the clock; the score breakdown is stepped through like ``advance_step``.
"""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import content as KC
from keycap_gambit import words as W
from keycap_gambit.engine import TypingSession, fmt_mult

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import code_for, layout_of
from ..ui.particles import Particles
from ..ui.tween import Spring, Spring2, clamp, ease, wobble
from ..ui.widgets import Tooltip
from . import run_common as R
from .base import Scene

MAIN_X = 304
MAIN_W = C.W - MAIN_X - 14
GADGET_Y = 74
TEXT = pygame.Rect(MAIN_X, 196, MAIN_W, 160)
BOARD = pygame.Rect(MAIN_X, 372, MAIN_W, 306)
FONT = 30
LINE_H = 46
SLIDE = C.H - 372 + 30   # the keyboard slides fully off screen during the count
STEP_COLORS = {"base": (C.PLUM, C.CREAM), "chips": (C.COBALT, C.CREAM), "mult": (C.SIGNAL, C.CREAM),
               "xmult": (C.OXBLOOD, C.CREAM), "money": (C.BRASS, C.INK), "acc": (C.CREAM, C.INK),
               "info": (C.MINT, C.INK)}
HOT = (25, 50, 100)


def step_value(st) -> str:
    if st.kind == "base":
        return f"{st.chips} × {fmt_mult(st.mult)}"
    if st.kind == "chips":
        return f"+{int(st.value)}"
    if st.kind == "mult":
        return f"+{fmt_mult(st.value)}"
    if st.kind == "xmult":
        return f"×{st.value:.2f}".rstrip("0").rstrip(".")
    if st.kind == "money":
        return f"+${int(st.value)}"
    if st.kind == "acc":
        return f"×{st.value:.2f}"
    return "✓"


class Floater:
    """A number or word that pops out of something and drifts up (+5, +4 mult, +$1...)."""

    __slots__ = ("text", "x", "y", "vy", "color", "size", "age", "life")

    def __init__(self, text, pos, color, size=26, vy=-70, life=0.9):
        self.text, self.color, self.size, self.vy, self.life = text, color, size, vy, life
        self.x, self.y = float(pos[0]), float(pos[1])
        self.age = 0.0

    def update(self, dt) -> bool:
        self.age += dt
        self.y += self.vy * dt
        self.vy *= math.exp(-2.5 * dt)
        return self.age < self.life

    def draw(self, surf) -> None:
        k = self.age / self.life
        sc = 1.0 + 0.5 * (1 - ease("out_back", min(1.0, self.age / 0.18)))
        img = fonts.text_outline(self.text, self.size, self.color, C.INK, 2, "title")
        if abs(sc - 1) > 0.01:
            img = pygame.transform.rotozoom(img, 0, sc)
        if k > 0.6:
            img = img.copy()
            img.set_alpha(int(255 * (1 - (k - 0.6) / 0.4)))
        surf.blit(img, img.get_rect(center=(int(self.x), int(self.y))))


class PlayScene(Scene):
    music = "game"

    def __init__(self, app, hand: dict | None = None, autotype: float | None = None):
        super().__init__(app)
        run = app.run
        if not run.in_blind:
            run.start_blind()
        self.boss = run.blind_kind == "boss"
        self.palette = "boss" if self.boss else "play"
        if self.boss:
            self.music = "boss"
        self.music_scale = app.music_scale_game()
        self.layout = layout_of(app.save)
        self.state = "ready"
        self.display_score = float(run.score)
        self.score_from = run.score
        self.score_anim_t = None
        self.breakdown = None
        self.result = None
        self.step_i = 0
        self.next_step = 0.0
        self.fast = False
        self.chips_show = 0
        self.mult_show = 0.0
        self.chips_disp = 0.0
        self.mult_disp = 0.0
        self.hand_name = ""
        self.end_reason = None
        self.paused_at = None
        self.outcome = None
        self.result_t = 0.0
        self.total_t = None
        self.total_landed = False
        self.resume_elapsed: float | None = None
        self.autotype = autotype
        self._auto_t = 0.6
        self._auto_rng = random.Random(3)
        # look and feel
        self.board = R.make_board(app, BOARD, frow=False)
        self.board_slide = Spring(0.0, 160, 20)
        self._colors_key = None
        self.fx = Particles(700)
        self.floaters: list = []
        self.stamps: dict = {}
        self.shakes: dict = {}
        self.word_shake: dict = {}
        self.caret = Spring2(TEXT.x + 24, TEXT.y + 20, 900, 46)
        self.scroll = Spring(0.0, 260, 26)
        self.deal_t = 0.0
        self.old_text = None
        self.old_t = 0.0
        self.combo = 0
        self.best_combo_shown = 0
        self.combo_pop = Spring(1.0, 520, 14)
        self.chips_pop = Spring(1.0, 520, 14)
        self.mult_pop = Spring(1.0, 520, 14)
        self.score_pop = Spring(1.0, 520, 14)
        self.money_pop = Spring(1.0, 520, 14)
        self.hands_pop = Spring(1.0, 520, 14)
        self.disc_pop = Spring(1.0, 520, 14)
        self.hot_label = None
        self.hot_t = 0.0
        self.rows: list = []
        self.rows_scroll = Spring(0.0, 240, 24)
        self.money_last = run.money
        self.cards: list = []
        self._cards_key = None
        self.tip = Tooltip(300, 22)
        self.buttons: dict = {}
        self.btn_press = {k: Spring(0.0, 700, 26) for k in ("discard", "pause", "go")}
        self._down = None
        self.mouse = (0, 0)
        self.text_surf = pygame.Surface(TEXT.size, pygame.SRCALPHA)
        self._cw = fonts.measure("M", FONT, "mono")[0]
        if not (hand and self.restore_hand(hand)):
            self.new_hand()
        self._build_cards()

    # ================================================================ save / restore (as the terminal)
    @property
    def now(self) -> float:
        """The typing clock: the app's uncapped monotonic seconds (falls back to the animation clock)."""
        return getattr(self.app, "now", self.app.time)

    def restore_hand(self, hand: dict) -> bool:
        """Put back the hand that was being typed when the run was saved."""
        try:
            self.session = TypingSession.from_dict(hand["session"])
            self.display = dict(hand.get("display") or {})
            self.app.run.restore_hand_tracking(hand.get("track") or {})
        except (KeyError, TypeError, ValueError):
            return False
        for k in ("mirror", "fog", "ghost"):
            self.display.setdefault(k, False)
        elapsed = hand["session"].get("elapsed")
        self.state = "ready"
        if elapsed is not None:
            # the clock stays stopped at the saved time and runs again with your next key
            self.state = "typing"
            self.resume_elapsed = float(elapsed)
            now = self.now
            self.session.start, self.session.end = now - self.resume_elapsed, now
            self.app.toast(tg("run.resumed"), "info", 3.2)
        self.breakdown = None
        self.hand_name = ""
        self.end_reason = None
        self.deal_t = self.age
        self.save_point()
        return True

    def save_point(self):
        hand = None
        if self.state in ("ready", "typing") and not self.session.finished:
            now = self.now
            if self.paused_at is not None and self.session.started:
                now = self.paused_at          # the time in the pause menu doesn't count
            d = self.session.to_dict(now)
            if self.resume_elapsed is not None:
                d["elapsed"] = self.resume_elapsed
            hand = {"session": d, "display": self.display, "track": self.app.run.hand_tracking()}
        self.app.checkpoint("play", hand=hand)

    def new_hand(self):
        self.session, self.display = self.app.run.make_session()
        self.state = "ready"
        self.resume_elapsed = None
        self.breakdown = None
        self.result = None
        self.hand_name = ""
        self.chips_show = 0
        self.mult_show = 0.0
        self.end_reason = None
        self.outcome = None
        self.total_t = None
        self.rows = []
        self.stamps.clear()
        self.shakes.clear()
        self.word_shake.clear()
        self.combo = 0
        self.best_combo_shown = 0
        self.deal_t = self.age
        self.scroll.snap(0.0)
        self.save_point()

    # ================================================================ lifecycle
    @property
    def key_sounds(self) -> bool:
        return self.state in ("ready", "typing") and R.real_sound_in_game(self.app)

    def enter(self):
        if R.real_sound_in_game(self.app):
            self.app.audio.keys.select_prefs(self.app.save["practice"], self.layout)
        if self.boss:
            self.app.audio.play("boss")
            self.app.fx.base_energy = 0.35
            self.app.fx.pulse(0.8)

    def leave(self):
        self.app.fx.base_energy = 0.0
        self.board.release_all()

    def resumed(self):
        if self.paused_at is not None and self.session.started and not self.session.finished \
                and self.resume_elapsed is None:
            self.session.start += self.now - self.paused_at
        self.paused_at = None
        self.music_scale = self.app.music_scale_game()
        self.app.audio.music(self.music, self.music_scale)

    def pause(self):
        from .run_pause import PauseOverlay
        self.paused_at = self.now
        self.app.audio.play("select")
        self.app.push(PauseOverlay(self.app))

    # ================================================================ input
    def on_key(self, key, mods):
        app, run, audio = self.app, self.app.run, self.app.audio
        if key == "ESC":
            self.pause()
            return
        if self.state == "ready" and key == "TAB":
            self.discard()
            return
        if self.state in ("ready", "typing"):
            if key in ("BACKSPACE", "CTRL_W"):
                self.typing(key)
            return
        if self.state in ("scoring", "total"):
            if key == "ENTER":
                self.fast = True
            return
        if self.state == "result" and key == "ENTER":
            self.go_on()
        del app, run, audio

    def on_text(self, ch):
        if self.state in ("ready", "typing"):
            self.typing(ch)
        elif self.state in ("scoring", "total") and ch == " ":
            self.fast = True
        elif self.state == "result" and ch == " ":
            self.go_on()

    def on_key_event(self, kind, code):
        if kind == "down":
            if self.state in ("ready", "typing"):
                self.board.press(code)
        else:
            self.board.release(code)

    def on_mouse(self, kind, pos, button):
        self.mouse = pos
        if kind == "down" and button == 1:
            for name, r in self.buttons.items():
                if r.collidepoint(pos):
                    self._down = name
                    self.btn_press[name].target = 1.0
                    return
            if self.state in ("scoring", "total") and pos[0] > MAIN_X:
                self.fast = True
        elif kind == "up" and button == 1:
            was, self._down = self._down, None
            for s in self.btn_press.values():
                s.target = 0.0
            if was and was in self.buttons and self.buttons[was].collidepoint(pos):
                if was == "pause":
                    self.pause()
                elif was == "discard" and self.state == "ready":
                    self.discard()
                elif was == "go" and self.state == "result":
                    self.go_on()
        elif kind == "up" and button == 3:
            self.pause()

    def discard(self):
        run, audio = self.app.run, self.app.audio
        if run.discard():
            audio.play("discard")
            self.old_text = self.text_surf.copy()
            self.old_t = self.age
            self.disc_pop.kick(0.4)
            self.new_hand()
            self.fx.burst((TEXT.right - 60, TEXT.centery), 14, "scrap", colors=[C.CREAM, C.SMOKE], speed=(160, 420),
                          angle=(-60, 30))
        else:
            audio.play("error")
            self.app.toast(t("play.no_discards"), "error")

    def go_on(self):
        if self.age - self.result_t <= 0.35:
            return
        app = self.app
        if self.outcome == "won":
            from .run_cashout import CashOutScene
            app.audio.play("confirm")
            app.goto(CashOutScene(app), "keys")
        elif self.outcome == "lost":
            from .run_end import GameOverScene
            app.goto(GameOverScene(app), "ink", (C.W // 2, C.H // 2))
        else:
            app.audio.play("confirm")
            self.new_hand()

    # ---------------------------------------------------------------- typing (terminal typing_key)
    def typing(self, k):
        s, run, audio = self.session, self.app.run, self.app.audio
        now = self.now
        if self.resume_elapsed is not None:
            s.start, s.end = now - self.resume_elapsed, None
            self.resume_elapsed = None
        if k in ("BACKSPACE", "CTRL_W"):
            if s.backspace(whole_word=(k == "CTRL_W")):
                R.click(self.app, run.kb.sound)
                self._tap("Backspace")
            elif s.no_backspace and s.started:
                audio.play("error", 0.5)
                self._tap("Backspace", True)
                self.word_shake[s.idx] = 0.3
            return
        if len(k) != 1:
            return
        i0 = s.idx
        j0 = len(s.typed[i0])
        res = s.type_char(k, now)
        if res == "ignored":
            return
        self.state = "typing"
        if k == " ":
            R.click(self.app, run.kb.sound, space=True)
            self._tap("Space")
            if res == "space_ok":
                self.combo += 1
                word = s.words[i0]
                c = len(word) * (2 if run.has("dictionary") and len(word) >= 7 else 1)
                pos = self._word_pos(i0)
                if pos:
                    self.floaters.append(Floater(f"+{c}", (pos[0], pos[1] - 6), C.COBALT, 22, -90, 0.8))
                    if self.combo >= 10:
                        self.fx.burst(pos, 3, "chip", colors=[C.COBALT], speed=(60, 160), angle=(-120, -60),
                                      size=(10, 14), gravity=500, life=(0.4, 0.7))
            else:
                self.combo = 0
                self.word_shake[i0] = 0.35
        else:
            base = W.strip_accents(k)
            code = code_for(base, self.layout) or code_for(k, self.layout)
            if res == "correct":
                self.combo += 1
                self.stamps[(i0, j0)] = self.age
                ev = run.press_key(k)
                R.click(self.app, ev["sound"])
                self._tap(code)
                if ev.get("money"):
                    audio.play("money", 0.6)
                    kr = self.board.key_rect(code) if code else None
                    at = kr.center if kr else (TEXT.centerx, TEXT.bottom)
                    at = (at[0], at[1] + int(self.board_slide.value))
                    self.fx.burst(at, 5, "coin", speed=(120, 260), angle=(-150, -30), size=(14, 18))
                    self.floaters.append(Floater("+$1", (at[0], at[1] - 20), C.BRASS, 24))
                if ev.get("broke"):
                    audio.play("shatter")
                    self.app.toast(t("play.broke", name=t("sw.glass"), k=ev["broke"].upper()), "bad")
                    kr = self.board.key_rect(code) if code else None
                    if kr:
                        self.fx.burst(kr.center, 16, "scrap", colors=[C.hex_rgb("#5fffff"), C.CREAM],
                                      speed=(120, 380))
                if ev.get("forgive"):
                    s.forgive()
                if self.combo >= 20 and self.combo % 2 == 0 and self.app.gui_pref("fx_quality") != "low":
                    cx, cy = self.caret.value
                    self.fx.burst((cx, cy), 1, "letter", letters=k.upper(), colors=[C.BRASS, C.CREAM],
                                  speed=(40, 110), angle=(-110, -70), gravity=-60, size=(14, 18), life=(0.4, 0.6))
            else:
                self.combo = 0
                self.shakes[(i0, j0)] = self.age
                R.click(self.app, run.sound_for(k))
                self._tap(code, True)
                if self.app.save["error_sound"]:
                    audio.play("error", 0.45)
        if res == "space_bad" and self.app.save["error_sound"]:
            audio.play("error", 0.45)
        if res in ("wrong", "space_bad") and s.sudden_death and not s.finished:
            self.app.toast(t("play.slip", n=s.slips_left()), "bad")
        self._combo_feedback()
        if s.finished:
            self.end_hand(now)

    def _tap(self, code, wrong=False):
        if not code:
            return
        if code in self.app.held_codes:
            self.board.press(code, wrong)
        else:
            self.board.tap(code, wrong)

    def _combo_feedback(self):
        c = self.combo
        if c:
            self.combo_pop.kick(0.12 if c < 25 else 0.2)
        for n, lvl in enumerate(HOT):
            if c == lvl and lvl > self.best_combo_shown:
                self.best_combo_shown = lvl
                self.hot_label = tg(f"run.hot.{n + 1}")
                self.hot_t = self.age
                self.app.fx.pulse(0.25 + 0.2 * n)
                self.app.audio.play("mult", 0.45)
                cx, cy = self.caret.value
                self.fx.burst((cx, cy), 10 + 6 * n, "letter", letters="★♦♠", colors=[C.TANGERINE, C.BRASS],
                              speed=(120, 300), angle=(-160, -20), gravity=600, size=(16, 24))

    # ================================================================ flow (terminal update / end_hand)
    def on_focus(self, focused):
        """Losing the window mid-hand pauses it (the clock stops like in the pause menu)."""
        if not focused and self.app.run and self.state in ("ready", "typing") and not self.app.overlays \
                and self.app.top is self:
            self.pause()

    def update(self, dt):
        if self.app.run is None:
            return
        self.age_anim(dt)
        if self.app.overlays:
            return
        now = self.now
        if self.autotype and self.state in ("ready", "typing"):
            self._auto(dt)
        if self.state == "typing" and self.resume_elapsed is None and self.session.tick(now):
            self.end_hand(now)
        if self.state == "scoring" and now >= self.next_step:
            self.advance_step(now)
        if self.state == "total":
            self._total_phase(now)
        if self.score_anim_t is not None:
            p = clamp((now - self.score_anim_t) / 0.7)
            self.display_score = self.score_from + (self.app.run.score - self.score_from) * ease("out_cubic", p)
            if p >= 1.0:
                self.score_anim_t = None
                self.display_score = float(self.app.run.score)

    def age_anim(self, dt):
        run = self.app.run
        if self.app.overlays:
            return
        self.board.update(dt)
        self.board_slide.target = SLIDE if self.state in ("scoring", "total", "result") else 0.0
        self.board_slide.update(dt)
        self.fx.update(dt)
        self.floaters = [f for f in self.floaters if f.update(dt)]
        for sp in (self.combo_pop, self.chips_pop, self.mult_pop, self.score_pop, self.money_pop, self.hands_pop,
                   self.disc_pop, self.scroll, self.rows_scroll):
            sp.update(dt)
        for d in (self.word_shake,):
            for k in list(d):
                d[k] -= dt
                if d[k] <= 0:
                    del d[k]
        self.chips_disp += (self.chips_show - self.chips_disp) * (1 - math.exp(-14 * dt))
        self.mult_disp += (self.mult_show - self.mult_disp) * (1 - math.exp(-14 * dt))
        if run.money != self.money_last:
            self.money_pop.kick(0.35)
            self.money_last = run.money
        # gadget cards follow the run's gadgets
        key = tuple((g["id"], g.get("n", 0)) for g in run.gadgets)
        if key != self._cards_key:
            self._build_cards()
        hover = None
        for c in self.cards:
            c.update(dt, self.mouse)
            if c.hover:
                hover = c
        if hover is not None:
            g = run.gadget(hover.gid)
            self.tip.show(f"{t('g.' + hover.gid)}: {run.gadget_desc(g or hover.gid)}", hover.rect.bottomleft)
        else:
            self.tip.hide()
        self.tip.update(dt)
        for s in self.btn_press.values():
            s.update(dt)
        # the keyboard: switch colours and the next key
        ck = (tuple(sorted(run.switches.items())), run.switches_active())
        if ck != self._colors_key:
            self._colors_key = ck
            self.board.set_colors(R.board_colors(self.app, run.switches, dim=not run.switches_active()))
        self.board.set_targets([self._next_code()] if self.state in ("ready", "typing") else ())
        self.board.dim = 0.3 if self.state in ("scoring", "total", "result") else 0.0

    def _build_cards(self):
        run = self.app.run
        self._cards_key = tuple((g["id"], g.get("n", 0)) for g in run.gadgets)
        old = {c.gid: c for c in self.cards}
        cards = []
        for i, g in enumerate(run.gadgets):
            cx = MAIN_X + 58 + i * 116
            counter = R.gadget_counter(g)
            c = old.get(g["id"]) or R.GadgetCard(g["id"], (cx, GADGET_Y), 100, 118, seed=i * 1.7, counter=counter)
            c.home = [cx, GADGET_Y]
            c.counter = counter
            cards.append(c)
        self.cards = cards

    def _next_code(self):
        s = self.session
        if s.finished:
            return None
        word, typed = s.words[s.idx], s.typed[s.idx]
        if typed != word[:len(typed)]:
            return None if s.no_backspace else "Backspace"
        if len(typed) >= len(word):
            return "Space"
        return code_for(W.strip_accents(word[len(typed)]), self.layout) or code_for(word[len(typed)], self.layout)

    def end_hand(self, now):
        s, run = self.session, self.app.run
        self.end_reason = s.ended_by
        if s.ended_by == "sudden":
            self.app.audio.play("error")
            self.app.toast(t("play.sudden"), "error")
            self.app.fx.shake(10, 0.3)
        elif s.ended_by == "timeout":
            self.app.audio.play("error")
            self.app.toast(t("play.timeout"), "error")
            self.app.fx.shake(8, 0.3)
        if run.kb.id == "typewriter":
            self.app.audio.play("bell")
        result = s.result(now)
        self.result = result
        self.score_from = run.score
        old_best = self.app.save["stats"].get("best_hand", 0)
        self.breakdown = run.score_hand(result, forgiven=s.forgiven)
        self.app.save.record_hand(result.wpm, self.breakdown.total, len(result.correct_words))
        self.app.checkpoint("play")
        self.new_best = old_best > 0 and self.breakdown.total > old_best
        for msg in self.breakdown.messages:
            self.app.toast(msg, "money")
        self.hands_pop.kick(0.4)
        self.state = "scoring"
        self.step_i = 0
        self.rows = []
        self.rows_scroll.snap(0.0)
        self.fast = False
        self.chips_show, self.mult_show = 0, 0.0
        self.chips_disp, self.mult_disp = 0.0, 0.0
        self.next_step = now + 0.55

    def advance_step(self, now):
        bd = self.breakdown
        audio = self.app.audio
        run = self.app.run
        if self.step_i < len(bd.steps):
            st = bd.steps[self.step_i]
            self.chips_show = st.chips
            self.mult_show = st.mult
            self.rows.append([st, self.age])
            tile_c, tile_m = self._tile_rects()
            if st.kind == "base":
                self.hand_name = st.label
                self.hand_base = (st.chips, st.mult)
                audio.play("select")
                self.chips_pop.kick(0.3)
                self.mult_pop.kick(0.3)
            elif st.kind == "chips":
                audio.play(f"tick{min(11, self.step_i)}")
                self.chips_pop.kick(0.35)
                self.fx.burst(tile_c.midtop, 8, "chip", colors=[C.COBALT, C.CREAM], speed=(120, 300), size=(12, 18),
                              angle=(-170, -100), life=(0.35, 0.6), gravity=500)
            elif st.kind == "mult":
                audio.play("mult")
                self.mult_pop.kick(0.4)
                self.fx.burst(tile_m.midtop, 8, "chip", colors=[C.SIGNAL, C.CREAM], speed=(120, 300), size=(12, 18),
                              angle=(-80, -10), life=(0.35, 0.6), gravity=500)
            elif st.kind == "xmult":
                audio.play("xmult")
                self.mult_pop.kick(0.6)
                self.app.fx.shake(4, 0.18)
                self.app.fx.aberration(3)
                self.fx.burst(tile_m.midtop, 14, "chip", colors=[C.SIGNAL, C.OXBLOOD, C.BRASS], speed=(160, 380),
                              size=(12, 20), angle=(-80, -10), life=(0.35, 0.6), gravity=500)
            elif st.kind == "money":
                audio.play("money")
                mr = self._money_rect()
                self.fx.burst(mr.center, 8, "coin", speed=(120, 280), angle=(-160, -20), size=(14, 20))
            elif st.kind == "acc":
                audio.play("select")
            # the gadget that triggered wiggles
            for c in self.cards:
                if st.label == t("g." + c.gid):
                    c.trigger(1.2 if st.kind == "xmult" else 1.0)
                    fc, _ = STEP_COLORS.get(st.kind, (C.CREAM, C.INK))
                    self.floaters.append(Floater(step_value(st), (c.pos[0], c.pos[1] - 70),
                                                 C.BRASS if st.kind == "money" else C.mix(fc, C.CREAM, 0.15), 26))
                    self.fx.burst((c.pos[0], c.pos[1] - 20), 6, "cap", letters="+", colors=[C.CREAM, C.BRASS],
                                  speed=(100, 240), angle=(-150, -30), size=(12, 16))
            # flash the keys of the switch being scored
            for sid in KC.SWITCH_BY_ID:
                if st.label.startswith(t("sw." + sid)):
                    col = R.switch_rgb(sid)
                    for key, s2 in run.switches.items():
                        if s2 == sid:
                            code = code_for(key, self.layout)
                            self.board.flash(code, C.mix(col, (255, 255, 255), 0.35), 0.5)
                            self.board.tap(code)
            self.step_i += 1
            gap = 0.5 - min(0.2, 0.025 * self.step_i)
            self.next_step = now + (0.08 if self.fast else gap)
            n = len(self.rows)
            if n > 9:
                self.rows_scroll.target = (n - 9) * 34
            return
        # every step shown: the total slams in
        self.state = "total"
        self.total_t = now
        self.total_landed = False
        self.total_flown = False

    def _strength(self) -> float:
        bd = self.breakdown
        tgt = max(1, self.app.run.target())
        return clamp(0.15 + 0.85 * math.log10(1 + bd.total) / math.log10(1 + tgt), 0.1, 1.4)

    def _total_phase(self, now):
        sp = 0.45 if self.fast else 1.0
        el = now - self.total_t
        bd = self.breakdown
        run = self.app.run
        if not self.total_landed and el >= 0.28 * sp:
            self.total_landed = True
            s = self._strength()
            self.app.fx.impact(s)
            if s > 0.75:
                self.app.fx.hitstop(0.04 + 0.04 * s)
            self.app.audio.play("chips", 0.8)
            cx, cy = self._total_pos()
            q = self.app.gui_pref("fx_quality") != "low"
            self.fx.burst((cx, cy), int((10 + 34 * s) * (1 if q else 0.5)), "chip",
                          colors=[C.COBALT, C.SIGNAL, C.BRASS, C.CREAM], speed=(200, 520 + 200 * s), size=(12, 22))
            if s > 0.9:
                self.fx.burst((cx, cy), int(24 * s), "scrap", colors=[C.BRASS, C.CREAM, C.TANGERINE], speed=(200, 600))
        if not self.total_flown and el >= 0.95 * sp:
            self.total_flown = True
            # the total reaches the score (terminal: "score" + score animation + outcome)
            self.app.audio.play("score")
            self.score_anim_t = now
            self.score_pop.kick(0.45)
            sr = self._score_rect()
            self.fx.burst(sr.midtop, 16, "chip", colors=[C.BRASS, C.CREAM, C.COBALT], speed=(120, 360), size=(12, 18),
                          angle=(-160, -20), life=(0.35, 0.6), gravity=500)
            self.state = "result"
            self.result_t = self.age
            audio = self.app.audio
            if run.blind_beaten():
                self.outcome = "won"
                audio.play("win")
                self.app.fx.flash(0.18, C.MINT)
                card = self._card_rect()
                for x0, ang in ((card.x + 16, (-160, -100)), (card.right - 16, (-80, -20))):
                    # confetti pops out of the card's top corners and falls away, never over the numbers
                    self.fx.burst((x0, card.y + 4), 30, "scrap", colors=[C.MINT, C.BRASS, C.CREAM, C.TEAL],
                                  speed=(260, 620), angle=ang, gravity=900, life=(0.7, 1.1))
            elif run.hands_left <= 0:
                self.outcome = "lost"
                audio.play("lose")
                audio.music(None)
                self.app.fx.shake(10, 0.5)
            else:
                self.outcome = None
            if getattr(self, "new_best", False):
                self.app.toast(tg("run.new_best"), "money", 2.6)
        del bd

    # ---------------------------------------------------------------- the ghost typist (debug / harness)
    def _auto(self, dt):
        self._auto_t -= dt
        guard = 0
        while self._auto_t <= 0 and self.state in ("ready", "typing") and guard < 8:
            guard += 1
            s = self.session
            rng = self._auto_rng
            self._auto_t += 60 / (self.autotype * 5) * rng.uniform(0.6, 1.4)
            word, typed = s.words[s.idx], s.typed[s.idx]
            if typed != word[:len(typed)]:
                if s.no_backspace:
                    self.typing(" ")
                else:
                    self.typing("BACKSPACE")
            elif len(typed) >= len(word):
                self.typing(" ")
            elif rng.random() < 0.03 and not s.sudden_death:
                self.typing(rng.choice("qxzv"))
            else:
                self.typing(word[len(typed)])

    def debug_finish(self, wpm: float = 72, errors: int = 1) -> None:
        """Type the whole hand at ``wpm`` (for screenshots): the count starts right away."""
        s = self.session
        t0 = self.now - 0.001
        step = 60 / (wpm * 5)
        tt = t0 - step * sum(len(w) + 1 for w in s.words)
        s.start = None
        made = 0
        for i, w in enumerate(s.words):
            for j, ch in enumerate(w):
                if made < errors and j == 1 and i % 5 == 2:
                    s.type_char("x", tt)
                    s.backspace()
                    made += 1
                s.type_char(ch, tt)
                if (i, j) != (len(s.words) - 1, len(w) - 1):
                    self.app.run.press_key(ch)
                tt += step
            if i < len(s.words) - 1:
                s.type_char(" ", tt)
                tt += step
        if not s.finished:
            s.abort(self.now, "complete")
        self.state = "typing"
        self.end_hand(self.now)

    # ================================================================ geometry
    def _tile_rects(self):
        return pygame.Rect(30, 322, 104, 72), pygame.Rect(166, 322, 104, 72)

    def _score_rect(self):
        return pygame.Rect(28, 182, 244, 90)

    def _money_rect(self):
        return pygame.Rect(28, 540, 244, 56)

    def _total_pos(self):
        card = self._card_rect()
        return (card.centerx, card.y + 262)

    @staticmethod
    def _card_rect():
        return pygame.Rect(MAIN_X + 560, 150, MAIN_W - 560, 404)

    def _word_pos(self, i):
        """Centre of word ``i`` on screen (for floaters), or None if it's scrolled away."""
        info = getattr(self, "_word_xy", {}).get(i)
        return info

    # ================================================================ drawing
    def draw(self, surf):
        if self.app.run is None:
            return
        self._draw_sidebar(surf)
        self._draw_gadgets(surf)
        self._draw_board(surf)
        if self.state in ("ready", "typing"):
            self._draw_live(surf)
            self._draw_text(surf)
        else:
            self._draw_count(surf)
        for f in self.floaters:
            f.draw(surf)
        self.fx.draw(surf)
        self.tip.draw(surf)
        self._draw_hint(surf)

    # ---------------------------------------------------------------- sidebar
    def _draw_sidebar(self, surf):
        run = self.app.run
        side = R.SIDEBAR
        D.panel(surf, side, fill=C.LACQUER, shadow=7, radius=8)
        # the blind
        col = R.BLIND_COLORS[run.blind_idx]
        card = pygame.Rect(side.x + 12, side.y + 12, side.w - 24, 150)
        D.panel(surf, card, fill=C.PLUM, shadow=4, radius=6)
        band = pygame.Rect(card.x, card.y, card.w, 38)
        D.rrect(surf, col, band, 6)
        pygame.draw.rect(surf, col, (band.x, band.y + 16, band.w, band.h - 16))
        pygame.draw.line(surf, C.INK, (band.x, band.bottom), (band.right - 1, band.bottom), 2)
        D.rrect(surf, C.INK, card, 6, 2)
        ink = C.INK if C.luma(col) > 0.5 else C.CREAM
        fonts.draw(surf, R.blind_label(run.blind_idx).upper(), (band.x + 14, band.centery + 1), 20, ink, "title",
                   "midleft")
        D.icon(surf, R.BLIND_ICONS[run.blind_idx], (band.right - 26, band.centery + 2), 34,
               angle=wobble(self.age, 1, 0.7) * 6)
        y = band.bottom + 10
        if self.boss:
            name = run.boss_name(run.boss_for(run.ante))
            fonts.draw(surf, fonts.clip(name, 22, card.w - 24), (card.x + 14, y), 22, C.BRASS, "title")
            y += 30
        fonts.draw(surf, t("blind.target"), (card.x + 14, y + 4), 22, C.SMOKE, "ui")
        fonts.draw(surf, R.num(run.target()), (card.right - 14, y), 30 if not self.boss else 26, C.CREAM, "title",
                   "topright")
        y = card.bottom - 30
        fonts.draw(surf, t("blind.reward"), (card.x + 14, y + 2), 22, C.SMOKE, "ui")
        for k in range(run.reward()):
            D.icon(surf, "coin", (card.right - 24 - k * 22, y + 12), 24)
        # score
        sr = self._score_rect()
        D.panel(surf, sr, fill=C.INK, shadow=0, radius=6)
        fonts.draw(surf, t("play.score").upper(), (sr.x + 12, sr.y + 8), 16, C.SMOKE, "title")
        tgt = max(1, run.target())
        pct = self.display_score / tgt
        sc_col = C.MINT if pct >= 1 else C.CREAM
        img = fonts.text_shadow(R.num(self.display_score), 40, sc_col, C.shade(sc_col, 0.35), (0, 3))
        if abs(self.score_pop.value - 1) > 0.01:
            img = pygame.transform.rotozoom(img, 0, max(0.3, self.score_pop.value))
        surf.blit(img, img.get_rect(midright=(sr.right - 12, sr.y + 42)))
        D.progress_bar(surf, pygame.Rect(sr.x + 10, sr.bottom - 22, sr.w - 20, 14), min(1.0, pct),
                       fill=C.MINT if pct >= 1 else C.BRASS)
        # the hand: name, chips × mult
        hr = pygame.Rect(28, 282, 244, 124)
        D.panel(surf, hr, fill=C.INK, shadow=0, radius=6)
        name = self.hand_name or ("· · ·" if self.state != "typing" else "")
        if name:
            fs = fonts.fit_size(name, 24, hr.w - 20, "ui", 14)
            fonts.draw(surf, name, (hr.centerx, hr.y + 18), fs, C.BRASS if self.hand_name else C.SMOKE, "ui",
                       "center")
        tc, tm = self._tile_rects()
        D.tile(surf, tc, R.num(round(self.chips_disp)), "chips", scale=self.chips_pop.value,
               size=32 if self.chips_disp < 1000 else 24)
        D.tile(surf, tm, fmt_mult(round(self.mult_disp, 2)) if self.mult_disp else "0", "mult",
               scale=self.mult_pop.value, size=32 if self.mult_disp < 100 else 24)
        fonts.draw(surf, "×", (150, tc.centery - 2), 30, C.CREAM, "title", "center")
        # hands / discards
        y = 420
        for n, (label, val, face, pop) in enumerate(((t("play.hands"), run.hands_left, C.COBALT, self.hands_pop),
                                                     (t("play.discards"), run.discards_left, C.SIGNAL,
                                                      self.disc_pop))):
            x = 28 + n * 128
            fonts.draw(surf, label, (x + 58, y), 22, C.SMOKE, "ui", "midtop")
            kr = pygame.Rect(x, y + 26, 116, 66)
            D.keycap(surf, kr, face, None, depth=8, shadow=4)
            img = fonts.text_shadow(str(val), 34, C.CREAM, C.shade(face, 0.5), (0, 3))
            if abs(pop.value - 1) > 0.01:
                img = pygame.transform.rotozoom(img, 0, max(0.3, pop.value))
            surf.blit(img, img.get_rect(center=(kr.centerx, kr.y + 26)))
        # money
        mr = self._money_rect()
        D.panel(surf, mr, fill=C.INK, shadow=0, radius=6)
        D.icon(surf, "coin", (mr.x + 30, mr.centery), 38)
        img = fonts.text_shadow(f"${run.money}", 38, C.BRASS, C.shade(C.BRASS, 0.4), (0, 3))
        if abs(self.money_pop.value - 1) > 0.01:
            img = pygame.transform.rotozoom(img, 0, max(0.3, self.money_pop.value))
        surf.blit(img, img.get_rect(midleft=(mr.x + 58, mr.centery + 1)))
        fonts.draw(surf, f"Ante {R.ante_text(run)}", (mr.right - 10, mr.y + 6), 22, C.CREAM, "ui", "topright")
        fonts.draw(surf, f"{t('play.round')} {run.round}", (mr.right - 10, mr.bottom - 6), 20, C.SMOKE, "ui",
                   "bottomright")
        # keyboard + pause
        fonts.draw(surf, fonts.clip(t("kb." + run.kb.id), 22, 240), (30, 606), 22, R.deck_color(run.kb.id), "ui")
        pr = pygame.Rect(28, 640, 244, 56)
        self.buttons["pause"] = pr
        D.keycap(surf, pr, C.shade(C.CREAM, 0.9), tg("run.pause"), C.INK, depth=7, press=self.btn_press["pause"].value,
                 shadow=4, size=24, sub="Esc")

    # ---------------------------------------------------------------- gadgets + boss / perk strip
    def _draw_gadgets(self, surf):
        run = self.app.run
        for i in range(KC.MAX_GADGETS):
            if i >= len(run.gadgets):
                r = pygame.Rect(0, 0, 100, 118)
                r.center = (MAIN_X + 58 + i * 116, GADGET_Y)
                R.empty_slot(surf, r.inflate(-6, -6))
        for c in self.cards:
            c.draw(surf, self.age)
        # right of the gadgets: the boss and what it does, or the keyboard's perk
        r = pygame.Rect(MAIN_X + 590, 14, MAIN_W - 590, 122)
        if self.boss:
            spec = run.boss_for(run.ante)
            D.panel(surf, r, fill=C.OXBLOOD, shadow=5, radius=6)
            D.icon(surf, "skull", (r.x + 34, r.y + 36), 44, angle=math.sin(self.age * 2.2) * 6)
            fonts.draw(surf, fonts.clip(run.boss_name(spec).upper(), 22, r.w - 74), (r.x + 64, r.y + 14), 22, C.BRASS,
                       "title")
            lines = []
            for ln in run.boss_desc_lines(spec):
                lines += fonts.wrap(ln, 20, r.w - 28)
            for j, ln in enumerate(lines[:3]):
                fonts.draw(surf, ln, (r.x + 14, r.y + 52 + j * 21), 20, C.CREAM, "ui")
        else:
            D.panel(surf, r, fill=C.LACQUER, shadow=5, radius=6)
            col = R.deck_color(run.kb.id)
            pygame.draw.rect(surf, col, (r.x + 2, r.y + 2, 10, r.h - 4), 0, 4)
            fonts.draw(surf, fonts.clip(t("kb." + run.kb.id).upper(), 20, r.w - 34), (r.x + 22, r.y + 12), 20, col,
                       "title")
            for j, ln in enumerate(fonts.wrap(t("kbd." + run.kb.id), 20, r.w - 34)[:4]):
                fonts.draw(surf, ln, (r.x + 22, r.y + 42 + j * 20), 20, C.SMOKE, "ui")

    # ---------------------------------------------------------------- live stats
    def _draw_live(self, surf):
        s = self.session
        now = self.now
        y = 150
        wpm = int(s.live_wpm(now))
        heat = C.CREAM if wpm < 40 else C.BRASS if wpm < 60 else C.TANGERINE if wpm < 80 else C.SIGNAL
        x = MAIN_X + 6
        r = fonts.draw(surf, str(wpm), (x, y), 36, heat, "title", shadow=C.INK, shadow_offset=(0, 3))
        r = fonts.draw(surf, t("play.wpm"), (r.right + 8, y + 12), 22, C.SMOKE, "ui")
        acc = int(round(s.accuracy() * 100)) if (s.correct_keys or s.wrong_keys) else 100
        r = fonts.draw(surf, f"{acc}%", (r.right + 26, y), 36, C.CREAM if acc >= 95 else C.TANGERINE if acc >= 85
                       else C.SIGNAL, "title", shadow=C.INK, shadow_offset=(0, 3))
        r = fonts.draw(surf, t("play.acc"), (r.right + 8, y + 12), 22, C.SMOKE, "ui")
        tl = s.time_left(now)
        x = r.right + 26
        if tl is not None:
            col = C.SIGNAL if tl < 6 else C.BRASS
            pulse = 1 + (0.08 * math.sin(self.age * 14) if tl < 6 and s.started else 0)
            D.icon(surf, "clock", (x + 16, y + 20), int(30 * pulse))
            r = fonts.draw(surf, f"{tl:4.1f}", (x + 38, y), 36, col, "title", shadow=C.INK, shadow_offset=(0, 3))
            r = fonts.draw(surf, "s", (r.right + 3, y + 12), 22, C.SMOKE, "ui")
            bar = pygame.Rect(x, y + 44, 150, 8)
            D.progress_bar(surf, bar, tl / max(1e-6, s.time_limit or 1), fill=col)
        else:
            r = fonts.draw(surf, f"{s.elapsed(now):4.1f}", (x, y), 36, C.CREAM, "title", shadow=C.INK,
                           shadow_offset=(0, 3))
            r = fonts.draw(surf, "s", (r.right + 3, y + 12), 22, C.SMOKE, "ui")
        if self.resume_elapsed is not None:
            r = fonts.draw(surf, tg("run.frozen"), (r.right + 10, y + 12), 22, C.TEAL, "ui")
        r = fonts.draw(surf, f"{s.idx}/{len(s.words)}", (r.right + 26, y + 6), 28, C.SMOKE, "title")
        # badges for rules
        bx = r.right + 18
        badges = []
        if s.no_backspace:
            badges.append(tg("run.nobs"))
        if s.sudden_death:
            badges.append(tg("run.sudden", n=s.slips_left()))
        for b in badges:
            w = fonts.measure(b, 20, "ui")[0] + 18
            br = pygame.Rect(bx, y + 8, w, 28)
            D.panel(surf, br, fill=C.OXBLOOD, shadow=2, radius=4, highlight=False)
            fonts.draw(surf, b, br.center, 20, C.CREAM, "ui", "center")
            bx += w + 8
        # combo / streak
        if self.combo >= 5:
            cx = TEXT.right - (190 if self.state == "ready" else 70)
            sc = self.combo_pop.value
            lvl = sum(1 for h in HOT if self.combo >= h)
            fl = 30 + 6 * lvl
            D.icon(surf, "flame", (cx - 44, y + 20), int(fl * sc), color=(C.BRASS, C.TANGERINE, C.SIGNAL,
                                                                         C.SIGNAL)[lvl],
                   angle=wobble(self.age * 3, 2, 2) * 8)
            img = fonts.text_outline(f"×{self.combo}", 30, C.CREAM if lvl == 0 else C.BRASS, C.INK, 2, "title")
            if abs(sc - 1) > 0.01:
                img = pygame.transform.rotozoom(img, 0, sc)
            surf.blit(img, img.get_rect(midleft=(cx - 22, y + 22)))
        if self.hot_label and self.age - self.hot_t < 1.4:
            k = (self.age - self.hot_t) / 1.4
            a = ease("out_back", min(1.0, k * 5))
            rr = pygame.Rect(0, 0, 230, 46)
            rr.center = (TEXT.right - 140, int(TEXT.y - 6 - 30 * ease("out_cubic", k)))
            if a > 0.05:
                D.sticker(surf, rr, fill=C.TANGERINE, angle=6 * (1 - a) + 4, text=self.hot_label, size=24,
                          color=C.INK, shadow=4)
        # discard button (before the first key)
        if self.state == "ready":
            run = self.app.run
            dr = pygame.Rect(TEXT.right - 170, y - 2, 170, 50)
            self.buttons["discard"] = dr
            face = C.CREAM if run.discards_left else C.mix(C.SMOKE, C.PLUM, 0.5)
            D.keycap(surf, dr, face, f"{tg('run.discard')} ({run.discards_left})", C.INK, depth=7,
                     press=self.btn_press["discard"].value, shadow=4, size=22, sub="Tab")
        else:
            self.buttons.pop("discard", None)

    # ---------------------------------------------------------------- the words
    def _layout_lines(self, width_chars):
        s = self.session
        lines, cur, cw = [], [], 0
        for i, word in enumerate(s.words):
            ln = max(len(word), len(s.typed[i])) + 1
            if cur and cw + ln > width_chars:
                lines.append(cur)
                cur, cw = [], 0
            cur.append(i)
            cw += ln
        if cur:
            lines.append(cur)
        return lines

    def _cells(self, i):
        s = self.session
        word, typed = s.words[i], s.typed[i]
        fog, ghost, mirror = self.display.get("fog"), self.display.get("ghost"), self.display.get("mirror")
        hidden = fog and i > s.idx + 1
        cells = []
        for j, ch in enumerate(word):
            if j < len(typed):
                kind = "ok" if typed[j] == ch else "bad"
            else:
                kind = "todo"
                if hidden or (ghost and i == s.idx and typed and j > len(typed)):
                    ch, kind = "·", "hidden"
            cells.append([ch, kind, j])
        if mirror:
            cells.reverse()
        for k, ch in enumerate(typed[len(word):]):
            cells.append([ch, "extra", len(word) + k])
        return cells

    def _draw_text(self, surf):
        s = self.session
        panel = TEXT
        D.panel(surf, panel, fill=C.LACQUER, shadow=6, radius=8)
        ts = self.text_surf
        ts.fill((0, 0, 0, 0))
        cw = self._cw
        pad_x, pad_y = 24, 14
        width_chars = max(10, (panel.w - 2 * pad_x) // cw)
        lines = self._layout_lines(width_chars)
        cur_line = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        first = max(0, cur_line - 1)
        if first + 3 > len(lines):
            first = max(0, len(lines) - 3)
        self.scroll.target = first
        sc = self.scroll.value
        age = self.age
        deal = age - self.deal_t
        word_xy = {}
        caret_target = None
        for row, ln in enumerate(lines):
            yy = pad_y + (row - sc) * LINE_H
            if yy < -LINE_H or yy > panel.h:
                continue
            col = 0
            for i in ln:
                cells = self._cells(i)
                wlen = max(len(s.words[i]), len(s.typed[i]))
                x0 = pad_x + col * cw
                kdeal = ease("out_back", (deal - i * 0.022) / 0.28)
                if kdeal <= 0:
                    col += wlen + 1
                    continue
                dy = int((1 - kdeal) * -22)
                dx = 0
                if i in self.word_shake:
                    dx = int(math.sin(self.word_shake[i] * 70) * 6)
                if i == s.idx and not s.finished:
                    hl = pygame.Rect(x0 - 6, int(yy) + 2, wlen * cw + 12, LINE_H - 6)
                    pygame.draw.rect(ts, C.shade(C.PLUM, 1.15), hl, 0, 6)
                for n, (ch, kind, src) in enumerate(cells):
                    color = {"ok": C.CREAM, "bad": C.SIGNAL, "extra": C.mix(C.SIGNAL, C.INK, 0.35),
                             "todo": C.SMOKE, "hidden": C.shade(C.SMOKE, 0.55)}[kind]
                    if self.display.get("mirror") and kind == "todo":
                        color = C.mix(C.SMOKE, C.TEAL, 0.25)
                    img = fonts.text(ch, FONT, color, "mono")
                    cx = x0 + n * cw + dx
                    cy = int(yy) + dy + (LINE_H - img.get_height()) // 2
                    st = self.stamps.get((i, src)) if kind == "ok" else None
                    sh = self.shakes.get((i, src)) if kind in ("bad", "extra") else None
                    if st is not None and age - st < 0.16:
                        k = (age - st) / 0.16
                        scl = 1 + 0.55 * (1 - ease("out_cubic", k))
                        im2 = pygame.transform.rotozoom(img, 0, scl)
                        ts.blit(im2, im2.get_rect(center=(cx + img.get_width() // 2, cy + img.get_height() // 2 - 3)))
                        continue
                    if sh is not None and age - sh < 0.25:
                        cx += int(math.sin((age - sh) * 80) * 4 * (1 - (age - sh) / 0.25))
                    ts.blit(img, (cx, cy))
                if s.committed[i] is False:
                    y_u = int(yy) + LINE_H - 8 + dy
                    pts = [(x0 + k * 4 + dx, y_u + (2 if k % 2 else -1)) for k in range(max(2, wlen * cw // 4 + 1))]
                    pygame.draw.lines(ts, C.SIGNAL, False, pts, 2)
                if i == s.idx and not s.finished:
                    pos = len(s.typed[i])
                    if self.display.get("mirror") and pos < len(s.words[i]):
                        pos = len(s.words[i]) - 1 - pos
                    caret_target = (panel.x + x0 + pos * cw - 1, panel.y + int(yy) + 8)
                word_xy[i] = (panel.x + x0 + wlen * cw // 2, panel.y + int(yy) + 8)
                col += wlen + 1
        self._word_xy = word_xy
        # the old hand flying off after a discard
        if self.old_text is not None:
            k = (age - self.old_t) / 0.4
            if k >= 1:
                self.old_text = None
            else:
                img = pygame.transform.rotozoom(self.old_text, -8 * k, 1.0)
                img.set_alpha(int(255 * (1 - k)))
                ts.blit(img, (int(ease("in_cubic", k) * 500), int(-30 * k)))
        surf.blit(ts, panel.topleft)
        # the caret slides between letters
        if caret_target:
            self.caret.set_target(*caret_target)
            self.caret.update(self.app.dt if not self.app.overlays else 0)
            cx, cy = self.caret.value
            blink = self.state == "ready" and not s.started
            if not blink or (age * 2.0) % 1 < 0.6:
                pygame.draw.rect(surf, C.TANGERINE, (int(cx), int(cy), 3, LINE_H - 14))
                pygame.draw.rect(surf, C.INK, (int(cx) + 3, int(cy) + 2, 1, LINE_H - 14))

    # ---------------------------------------------------------------- keyboard
    def _draw_board(self, surf):
        off = int(round(self.board_slide.value))
        if off <= 0:
            self.board.draw(surf)
            return
        if off >= C.H - 10:
            return
        sub = surf.subsurface(pygame.Rect(0, off, C.W, C.H - off))
        self.board.draw(sub)

    # ---------------------------------------------------------------- the count
    def _draw_count(self, surf):
        bd = self.breakdown
        r = self.result
        if not bd or not r:
            return
        # the receipt: every step of the breakdown
        rec = pygame.Rect(MAIN_X, 150, 540, 404)
        D.panel(surf, rec, fill=C.CREAM, shadow=7, radius=6)
        fonts.draw(surf, tg("run.receipt").upper(), (rec.x + 20, rec.y + 14), 20, C.shade(C.PLUM, 1.3), "title")
        D.dashed_line(surf, C.shade(C.CREAM, 0.7), (rec.x + 16, rec.y + 44), (rec.right - 16, rec.y + 44), 6, 5, 2)
        clip = pygame.Rect(rec.x + 8, rec.y + 47, rec.w - 16, rec.h - 57)   # starts below the dashed rule
        old = surf.get_clip()
        surf.set_clip(clip)
        y0 = clip.y + 4 - int(self.rows_scroll.value)
        for n, (st, t0) in enumerate(self.rows):
            k = ease("out_back", (self.age - t0) / 0.25)
            yy = y0 + n * 34
            if yy < clip.y - 2 or yy > clip.bottom:   # only whole rows: no sliver under the rule
                continue
            dx = int((1 - k) * 60)
            label = fonts.clip(st.label, 24, 330)
            fonts.draw(surf, label, (rec.x + 22 + dx, yy + 4), 24, C.INK if st.kind != "base" else C.PLUM, "ui")
            face, ink = STEP_COLORS.get(st.kind, (C.CREAM, C.INK))
            val = step_value(st)
            vw = fonts.measure(val, 22, "title")[0] + 22
            pr = pygame.Rect(rec.right - 22 - vw + dx, yy, vw, 30)
            pop = 1 + 0.3 * (1 - ease("out_cubic", (self.age - t0) / 0.2))
            if pop > 1.01:
                pr = pr.inflate(int(vw * (pop - 1)), int(30 * (pop - 1)))
            D.panel(surf, pr, fill=face, shadow=2, radius=5, highlight=False)
            fonts.draw(surf, val, pr.center, 22, ink, "title", "center")
        surf.set_clip(old)
        # the hand card: how you typed, then the total
        card = self._card_rect()
        D.panel(surf, card, fill=C.LACQUER, shadow=7, radius=6)
        fonts.draw(surf, tg("run.hand").upper(), (card.x + 20, card.y + 14), 20, C.SMOKE, "title")
        if self.end_reason in ("sudden", "timeout"):
            msg = t("play.sudden") if self.end_reason == "sudden" else t("play.timeout")
            fonts.draw(surf, fonts.clip(msg, 22, card.w - 40), (card.right - 18, card.y + 16), 22, C.SIGNAL, "ui",
                       "topright")
        stats = [(str(int(round(r.wpm))), t("play.wpm")), (f"{int(round(r.accuracy * 100))}%", t("play.acc")),
                 (f"{r.elapsed:.1f}", tg("run.time")), (f"{len(r.correct_words)}/{r.total_words}", tg("run.words"))]
        cw = (card.w - 40) // 4
        for n, (v, lab) in enumerate(stats):
            x = card.x + 20 + n * cw + cw // 2
            col = C.BRASS if n == 0 else C.CREAM
            if n == 2:   # seconds: the unit in the UI font, lowercase
                fs = fonts.fit_size(v + "0", 30, cw - 8, "title")
                vw = fonts.measure(v, fs, "title")[0]
                uw = fonts.measure("s", max(18, int(fs * 0.7)), "ui")[0] + 3
                vr = fonts.draw(surf, v, (x - (vw + uw) // 2, card.y + 52), fs, col, "title", shadow=C.INK,
                                shadow_offset=(0, 3))
                fonts.draw(surf, "s", (vr.right + 3, vr.bottom - 2), max(18, int(fs * 0.7)), C.SMOKE, "ui", "bottomleft")
            else:
                fonts.draw(surf, v, (x, card.y + 52), fonts.fit_size(v, 30, cw - 8, "title"), col, "title", "midtop",
                           shadow=C.INK, shadow_offset=(0, 3))
            fonts.draw(surf, lab, (x, card.y + 92), 20, C.SMOKE, "ui", "midtop")
        if self.hand_name:
            fs = fonts.fit_size(self.hand_name, 30, card.w - 40, "title")
            fonts.draw(surf, self.hand_name, (card.centerx, card.y + 128), fs, C.BRASS, "title", "midtop",
                       shadow=C.INK, shadow_offset=(0, 3))
        if self.hand_name and self.state == "scoring":
            # while the receipt prints: what this hand is, and what it is worth before the bonuses
            run = self.app.run
            hid = run.classify(r)
            desc = t("handd." + hid, w=run.fast_threshold())
            for j, ln in enumerate(fonts.wrap(desc, 22, card.w - 60, "ui")[:2]):
                fonts.draw(surf, ln, (card.centerx, card.y + 172 + j * 26), 22, C.SMOKE, "ui", "midtop")
            chips, mult = getattr(self, "hand_base", (0, 0))
            tw, th = 116, 62
            tc = pygame.Rect(0, 0, tw, th)
            tc.midright = (card.centerx - 24, card.y + 272)
            tm = pygame.Rect(0, 0, tw, th)
            tm.midleft = (card.centerx + 24, card.y + 272)
            D.tile(surf, tc, R.num(chips), "chips", size=30)
            D.tile(surf, tm, fmt_mult(round(mult, 2)), "mult", size=30)
            fonts.draw(surf, "×", (card.centerx, card.y + 272), 30, C.CREAM, "title", "center")
        # the equation, then the total
        cx, cy = self._total_pos()
        eq = f"{R.num(bd.chips)} × {fmt_mult(round(bd.mult, 2))} × {bd.acc_factor:.2f}"
        stamped = self.state == "result" and self.outcome in ("won", "lost")
        if self.state in ("total", "result"):
            if not stamped:
                fonts.draw(surf, eq, (cx, card.y + 186), fonts.fit_size(eq, 26, card.w - 40, "title"), C.SMOKE,
                           "title", "midtop")
            el = self.now - (self.total_t or self.now)
            sp = 0.45 if self.fast else 1.0
            k = clamp(el / (0.28 * sp))
            if self.state == "result" or k >= 1:
                fly = clamp((el - 0.6 * sp) / (0.35 * sp)) if self.state == "total" else 1.0
                if fly < 1:
                    sx, sy = self._score_rect().center
                    p = ease("in_cubic", fly)
                    px, py = cx + (sx - cx) * p, cy + (sy - cy) * p
                    size = int(64 - 30 * p)
                    img = fonts.text_outline(R.num(bd.total), size, C.CREAM, C.INK, 3, "title", shadow=4)
                    surf.blit(img, img.get_rect(center=(int(px), int(py))))
                else:
                    img = fonts.text_outline(R.num(bd.total), 54, C.CREAM, C.INK, 3, "title", shadow=4)
                    surf.blit(img, img.get_rect(center=(cx, cy)))
                    fonts.draw(surf, t("play.total"), (cx, cy + 40), 22, C.SMOKE, "ui", "midtop")
            else:
                sc = 1 + 1.6 * (1 - ease("in_cubic", k))
                img = fonts.text_outline(R.num(bd.total), 64, C.CREAM, C.INK, 3, "title", shadow=4)
                img = pygame.transform.rotozoom(img, (1 - k) * -14, sc)
                img.set_alpha(int(255 * min(1.0, k * 2 + 0.2)))
                surf.blit(img, img.get_rect(center=(cx, cy)))
        if self.state == "result":
            k = clamp((self.age - self.result_t) / 0.3)
            if self.outcome == "won":
                R.stamp(surf, t("play.won"), (cx + 36, cy - 54), 26, C.MINT, angle=-8, k=k)
            elif self.outcome == "lost":
                R.stamp(surf, t("play.lost"), (cx + 36, cy - 54), 24, C.SIGNAL, angle=-8, k=k)
            label = {"won": t("play.hint_won"), "lost": t("play.hint_lost")}.get(self.outcome, t("play.hint_next"))
            key, text = (R.split_hint(label) or [("Enter", label)])[0]
            br = pygame.Rect(card.x + 40, card.bottom - 76, card.w - 80, 60)
            self.buttons["go"] = br
            face = C.MINT if self.outcome == "won" else C.SIGNAL if self.outcome == "lost" else C.BRASS
            pulse = 1 + 0.025 * math.sin(self.age * 5)
            rr = br.inflate(int(br.w * (pulse - 1)), int(br.h * (pulse - 1)))
            D.keycap(surf, rr, face, text.upper(), C.INK, depth=9, press=self.btn_press["go"].value, shadow=5,
                     size=26, kind="title", sub=key or "Enter")
        else:
            self.buttons.pop("go", None)

    def _draw_hint(self, surf):
        if getattr(self, "covered", False):
            return   # an overlay (pause...) has its own hint row
        run = self.app.run
        if self.state == "ready":
            h = t("play.hint_ready", n=run.discards_left)
        elif self.state == "typing":
            h = t("play.hint_typing")
        elif self.state in ("scoring", "total"):
            h = t("play.hint_scoring")
        elif self.outcome == "won":
            h = t("play.hint_won")
        elif self.outcome == "lost":
            h = t("play.hint_lost")
        else:
            h = t("play.hint_next")
        R.hint(surf, h, (MAIN_X + MAIN_W // 2, C.H - 6))


# ================================================================== debug / harness
def _debug(app, autotype=None, finish=None, resume=False, **kw):
    from .run_select import _debug_run
    run = _debug_run(app, **kw)
    if kw.get("boss"):
        ids = kw["boss"].split("+")
        run.bosses[run.ante] = {"id": "final" if len(ids) > 1 else ids[0], "effects": ids}
        run.blind_idx = 2
    if resume:
        sc = PlayScene(app)
        s = sc.session
        for ch in " ".join(s.words[:4]) + " " + s.words[4][:2]:
            sc.typing(ch)
        sc.session.start -= 6.4
        sc.save_point()
        snap = app.save.saved_run()
        return PlayScene(app, snap["hand"])
    sc = PlayScene(app, autotype=autotype)
    if finish:
        sc.debug_finish(finish)
    return sc


DEBUG_SCENES = {
    "run_play": lambda app: _debug(app, gadgets=("coffee", "duck", "plant"), switches={"s": "blue", "o": "panda"}),
    "run_typing": lambda app: _debug(app, autotype=78, gadgets=("coffee", "rgb", "metronome"),
                                     switches={"s": "blue", "n": "glass", "r": "brown"}),
    "run_scoring": lambda app: _debug(app, finish=74, gadgets=("coffee", "rgb", "coil", "wristrest", "energy"),
                                      switches={"e": "red", "a": "red", "s": "blue", "o": "panda", "n": "glass"}),
    "run_boss": lambda app: _debug(app, autotype=60, boss="mirror", ante=2, gadgets=("headphones", "corrector")),
    "run_boss_fog": lambda app: _debug(app, autotype=60, boss="fog", ante=2, gadgets=("headphones",)),
    "run_boss_clock": lambda app: _debug(app, autotype=70, boss="clock+ghost", ante=8, money=30,
                                         gadgets=("headphones", "cat", "chair")),
    "run_resume": lambda app: _debug(app, resume=True, gadgets=("coffee",)),
    "run_classic": lambda app: (app.save["practice"].__setitem__("kb_game", False),
                                _debug(app, autotype=70, gadgets=("bin",), switches={"e": "red", "t": "silent"}))[1],
}

__all__ = ["PlayScene", "DEBUG_SCENES"]
