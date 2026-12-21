"""Pieces shared by the roguelike scenes: the ledger (left sidebar), gadget keycap-cards, the game
keyboard (your design or the classic board), the deal-in loading screen and small helpers.

Everything mirrors the terminal edition (``keycap_gambit/app.py`` and ``workshop.py``)."""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import content as KC
from keycap_gambit import kbdesign as KD
from keycap_gambit.engine import fmt_mult

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save, layout_of, switch_colors
from ..ui.particles import Particles
from ..ui.tween import Spring, ease, wobble
from .base import Scene

# one colour per starting keyboard ("deck"), from the house palette
ART = {"white": C.CREAM, "red": C.SIGNAL, "blue": C.COBALT, "cyan": C.TEAL, "magenta": C.TANGERINE,
       "green": C.MINT, "yellow": C.BRASS}
BLIND_COLORS = (C.COBALT, C.TANGERINE, C.SIGNAL)
BLIND_ICONS = ("blind_small", "blind_big", "boss")
SIDEBAR = pygame.Rect(14, 12, 272, 696)


# ------------------------------------------------------------------ helpers
def blind_label(idx: int) -> str:
    return t(("blind.small", "blind.big", "blind.boss")[idx])


def ante_text(run) -> str:
    return f"{run.ante} ∞" if run.endless else f"{run.ante}/{KC.FINAL_ANTE}"


def num(n) -> str:
    return f"{int(n):,}"


def deck_color(kb_id: str) -> tuple:
    return ART.get(KC.KEYBOARD_BY_ID[kb_id].art_color, C.CREAM)


def switch_rgb(sid: str) -> tuple:
    sw = KC.SWITCH_BY_ID.get(sid)
    rgb = KD.SWITCH_RGB.get(sw.color) if sw else None
    return C.hex_rgb(rgb[0]) if rgb else C.SMOKE


def prefs(app) -> dict:
    return app.save["practice"]


def design_in_game(app) -> bool:
    """Draw the player's own keyboard in runs (My keyboard › In runs), else the classic board."""
    return bool(prefs(app).get("kb_game", True))


def real_sound_in_game(app) -> bool:
    return prefs(app).get("game_sound") == "keyboard"


def click(app, profile: str, space: bool = False, gain: float = 1.0) -> None:
    """Typing sound in a run: the game's switch sounds (the real recording plays on key-down by
    itself when the player chose 'sound of my keyboard')."""
    if not real_sound_in_game(app):
        app.audio.play_switch(profile, space=space, gain=gain)


def item_name(item: dict) -> str:
    if item["kind"] == "gadget":
        return t("g." + item["id"])
    if item["kind"] == "switch":
        return t("sw." + item["id"])
    return t("shop.manual_name", hand=t("hand." + item["id"]))


def item_desc(run, item: dict) -> str:
    if item["kind"] == "gadget":
        return run.gadget_desc(item["id"])
    if item["kind"] == "switch":
        return t("swd." + item["id"])
    hid = item["id"]
    lvl = run.hand_levels[hid] + 1
    c, m, dc, dm = KC.HAND_TYPES[hid]
    return t("shop.manual_desc", hand=t("hand." + hid), n=lvl, c=dc, m=fmt_mult(dm)) + \
        "  ·  " + t("handd." + hid, w=run.fast_threshold())


def apply_debug(run, args) -> None:
    """The terminal's hidden testing flags, if the launcher passed any."""
    ante = getattr(args, "debug_ante", None)
    if ante:
        run.ante = ante
        run.stats["max_ante"] = ante
    boss = getattr(args, "debug_boss", None)
    if boss:
        ids = boss.split("+")
        run.bosses[run.ante] = {"id": "final" if len(ids) > 1 else ids[0], "effects": ids}
        run.blind_idx = 2
    money = getattr(args, "debug_money", None)
    if money:
        run.money = money
    if getattr(args, "debug_easy", False):
        run.target_scale = 0.0001
    for gid in filter(None, (getattr(args, "debug_gadgets", None) or "").split(",")):
        run.add_gadget(gid)
    for pair in filter(None, (getattr(args, "debug_switches", None) or "").split(",")):
        key, sid = pair.split("=")
        run.switches[key] = sid


def title(surf, text: str, pos, size: int = 46, color=C.BRASS, anchor="topleft", underline=None) -> pygame.Rect:
    """A Bungee heading with an ink drop shadow and an optional marker underline."""
    r = fonts.draw(surf, text, pos, size, color, "title", anchor, shadow=C.INK, shadow_offset=(0, 4))
    if underline:
        D.scribble_underline(surf, r.x + 2, r.right - 4, r.bottom + 2, underline, seed=len(text), width=3)
    return r


def stamp(surf, text: str, center, size: int, color, angle: float = -6, k: float = 1.0, ink=C.INK) -> None:
    """A rubber stamp: outlined Bungee in a rounded frame, rotated; ``k`` 0..1 slams it in."""
    if k <= 0:
        return
    img = fonts.text_outline(text, size, color, ink, 3, "title")
    pad = 18
    frame = pygame.Surface((img.get_width() + pad * 2, img.get_height() + pad), pygame.SRCALPHA)
    fr = frame.get_rect()
    pygame.draw.rect(frame, ink, fr, 0, 10)
    pygame.draw.rect(frame, color, fr.inflate(-6, -6), 3, 8)
    frame.blit(img, img.get_rect(center=fr.center))
    sc = 1.0 + (1 - ease("out_back", k)) * 1.4 if k < 1 else 1.0
    rot = pygame.transform.rotozoom(frame, angle, sc)
    if k < 1:
        rot.set_alpha(int(255 * min(1.0, k * 2)))
    surf.blit(rot, rot.get_rect(center=(int(center[0]), int(center[1]))))


# ================================================================== the classic board
class ClassicBoard:
    """The terminal's classic three-row board (plus a space bar) as keycaps, with the same API as
    ``KeyboardView`` (codes, colours, targets, press / tap / flash). Used when the player turned
    off 'my keyboard in runs'."""

    def __init__(self, rect, layout):
        self.layout = layout
        self.area = pygame.Rect(rect)
        self.colors: dict = {}
        self.targets: set = set()
        self._press: dict = {}
        self._flash: dict = {}
        self._shake: dict = {}
        self._dim = 0.0
        self._t = 0.0
        self.keys: list = []
        self._by_code: dict = {}
        self.unit = 40
        self.rect = pygame.Rect(self.area)
        self._layout()

    def _layout(self) -> None:
        a = self.area
        u = min(a.w / 11.4, a.h / 4.7)
        self.unit = u
        w, h = int(u * 10.9), int(u * 4.4)
        x0, y0 = a.centerx - w // 2, a.centery - h // 2
        self.rect = pygame.Rect(x0, y0, w, h)
        self.keys, self._by_code = [], {}
        offs = (0.25, 0.55, 1.05)
        for r, row in enumerate(KC.KEY_ROWS):
            for i, ch in enumerate(row):
                kr = pygame.Rect(int(x0 + u * (offs[r] + i)), int(y0 + u * (0.25 + r)), int(u * 0.94), int(u * 0.94))
                code = code_for(ch, self.layout) or ch
                self.keys.append((code, ch.upper(), kr))
                self._by_code[code] = kr
        sp = pygame.Rect(int(x0 + u * 2.6), int(y0 + u * 3.28), int(u * 5.6), int(u * 0.86))
        self.keys.append(("Space", "", sp))
        self._by_code["Space"] = sp

    def set_rect(self, rect) -> None:
        self.area = pygame.Rect(rect)
        self._layout()

    def set_design(self, design) -> None:
        pass

    def set_colors(self, mapping) -> None:
        self.colors = {k: (_rgb(v[0]), _rgb(v[1])) for k, v in (mapping or {}).items()}

    def set_targets(self, codes) -> None:
        self.targets = set(c for c in (codes or ()) if c)

    @property
    def dim(self) -> float:
        return self._dim

    @dim.setter
    def dim(self, v: float) -> None:
        self._dim = max(0.0, min(1.0, v))

    def press(self, code, wrong: bool = False) -> None:
        if not code:
            return
        sp = self._press.setdefault(code, Spring(0.0, 900, 30))
        sp.target = 1.0
        sp.value = max(sp.value, 0.55)
        self._flash[code] = [C.SIGNAL if wrong else (255, 252, 240), 0.3, 0.3]
        if wrong:
            self._shake[code] = 0.25

    def release(self, code) -> None:
        sp = self._press.get(code)
        if sp is not None:
            sp.target = 0.0

    def release_all(self) -> None:
        for c in list(self._press):
            self.release(c)

    def tap(self, code, wrong: bool = False) -> None:
        if not code:
            return
        self.press(code, wrong)
        sp = self._press[code]
        sp.value, sp.target = 1.0, 0.0

    def flash(self, code, color=(255, 252, 240), dur: float = 0.3) -> None:
        if code:
            self._flash[code] = [_rgb(color), dur, dur]

    def key_rect(self, code):
        r = self._by_code.get(code)
        return r.copy() if r else None

    def code_at(self, pos):
        for code, _l, r in self.keys:
            if r.collidepoint(pos):
                return code
        return None

    def update(self, dt: float) -> None:
        self._t += dt
        for code in list(self._press):
            sp = self._press[code]
            sp.update(dt)
            if sp.target == 0 and abs(sp.value) < 0.005:
                del self._press[code]
        for d in (self._flash,):
            for code in list(d):
                d[code][1] -= dt
                if d[code][1] <= 0:
                    del d[code]
        for code in list(self._shake):
            self._shake[code] -= dt
            if self._shake[code] <= 0:
                del self._shake[code]

    def draw(self, surf) -> None:
        u = self.unit
        case = self.rect.inflate(int(u * 0.3), int(u * 0.2))
        D.panel(surf, case, fill=C.mix(C.LACQUER, C.INK, self._dim * 0.5), shadow=7, radius=10)
        D.rrect(surf, C.shade(C.LACQUER, 0.7), case.inflate(-int(u * 0.3), -int(u * 0.3)), 6)
        pulse = 0.75 + 0.25 * math.sin(self._t * 7.0)
        for code, label, r in self.keys:
            face, leg = self.colors.get(code, (C.CREAM, C.INK))
            if code in self.targets:
                face, leg = C.mix(face, C.TANGERINE, pulse), C.INK
            fl = self._flash.get(code)
            if fl:
                face = C.mix(face, fl[0], max(0.0, fl[1] / fl[2]))
            if self._dim:
                face = C.mix(face, C.INK, self._dim * 0.55)
                leg = C.mix(leg, C.INK, self._dim * 0.4)
            sp = self._press.get(code)
            sh = self._shake.get(code, 0.0)
            dx = int(math.sin(sh * 90) * 3 * (sh / 0.25)) if sh else 0
            D.keycap(surf, r.move(dx, 0), face, label or None, leg, depth=max(4, int(u * 0.16)),
                     press=sp.value if sp else 0.0, size=max(10, int(u * 0.4)), kind="title", radius=5)


def gadget_counter(g: dict):
    """The badge on a gadget card: the Plant's current +mult, the Energy Drink's hands left."""
    if g["id"] == "plant":
        return 2 * g.get("n", 0)
    if g["id"] == "energy":
        return g.get("n", 0)
    return None


def _rgb(c) -> tuple:
    return C.hex_rgb(c) if isinstance(c, str) else tuple(c[:3])


def make_board(app, rect, frow: bool = False):
    """The keyboard drawn in runs: the player's design, or the classic board."""
    layout = layout_of(app.save)
    if design_in_game(app):
        return KeyboardView(design_from_save(app.save, layout), rect, frow=frow, shadow=7)
    return ClassicBoard(rect, layout)


def board_colors(app, switches: dict, dim: bool = False) -> dict:
    """{code: (cap, legend)} for the run's switches (``workshop.game_colors`` without the flashes)."""
    return switch_colors(switches, layout_of(app.save), dim)


# ================================================================== gadget keycap-cards
RARITY = {4: C.SMOKE, 5: C.TEAL, 6: C.COBALT, 7: C.BRASS}


def card_name_lines(name: str, size: int, width: int, min_size: int = 13) -> tuple:
    """(size, up to two lines) for a card name: shrink a little, then break long single words
    ("Repose-poignets", "Reposamuñecas") on their hyphen or with one, instead of cutting them."""
    for sz in range(size, max(min_size, size - 1) - 1, -1):   # shrink one step at most, then break
        lines = fonts.wrap(name, sz, width)
        if len(lines) <= 2 and all(fonts.measure(ln, sz, "ui")[0] <= width for ln in lines):
            return sz, lines
    sz = max(min_size, size - 1)
    words = name.split(" ")
    if len(words) == 1 and len(words[0]) > 3:
        w = words[0]
        if "-" in w:
            i = w.index("-") + 1
            return sz, [w[:i], w[i:]]
        i = (len(w) + 1) // 2
        return sz, [w[:i] + "-", w[i:]]
    return sz, fonts.wrap(name, sz, width)[:2]


class GadgetCard:
    """A gadget as a tall keycap-card with its pictogram: idle sway (each card its own phase), lift
    and tilt toward the mouse on hover, a wiggle + pop when it triggers, a sheen on rare ones."""

    def __init__(self, gid: str, center, w: int = 112, h: int = 136, seed: float = 0.0, counter=None,
                 face=C.CREAM, price: int | None = None):
        self.gid = gid
        self.w, self.h = w, h
        self.home = [float(center[0]), float(center[1])]
        self.pos = [float(center[0]), float(center[1])]
        self.seed = seed
        self.counter = counter
        self.face = face
        self.price = price if price is not None else KC.GADGET_BY_ID[gid].price if gid in KC.GADGET_BY_ID else 4
        self.lift = Spring(0.0, 380, 20)
        self.tilt = Spring(0.0, 240, 14)
        self.wig = Spring(0.0, 420, 7)
        self.pop = Spring(1.0, 520, 15)
        self.hover = False
        self.selected = False
        self.faded = False
        self.age = random.random() * 3
        self._base = None
        self._key = None

    @property
    def rect(self) -> pygame.Rect:
        r = pygame.Rect(0, 0, self.w, self.h)
        r.center = (int(self.pos[0]), int(self.pos[1]))
        return r

    def hit(self, pos) -> bool:
        return self.rect.inflate(6, 6).collidepoint(pos)

    def trigger(self, strength: float = 1.0) -> None:
        self.wig.push(260 * strength * (1 if random.random() < 0.5 else -1))
        self.pop.kick(0.28 * strength)
        self.lift.value = max(self.lift.value, 0.8)

    def update(self, dt: float, mouse=None) -> None:
        self.age += dt
        if mouse is not None:
            self.hover = self.hit(mouse)
        hot = self.hover or self.selected
        self.lift.target = 1.0 if hot else 0.0
        if self.hover and mouse is not None:
            self.tilt.target = max(-9.0, min(9.0, -(mouse[0] - self.pos[0]) / self.w * 14))
        else:
            self.tilt.target = 0.0
        for s in (self.lift, self.tilt, self.wig, self.pop):
            s.update(dt)
        k = 1 - math.exp(-14 * dt)
        self.pos[0] += (self.home[0] - self.pos[0]) * k
        self.pos[1] += (self.home[1] - self.pos[1]) * k

    def _build(self) -> pygame.Surface:
        w, h = self.w, self.h
        s = pygame.Surface((w + 10, h + 10), pygame.SRCALPHA)
        face = self.face
        fr = D.keycap(s, pygame.Rect(2, 2, w, h), face, None, depth=9, shadow=5, radius=8)
        band = RARITY.get(self.price, C.SMOKE)
        pygame.draw.rect(s, band, (fr.x + 6, fr.y + 6, fr.w - 12, 6), 0, 3)
        isz = int(min(fr.w, fr.h) * 0.56)
        D.icon(s, self.gid, (fr.centerx, fr.y + 14 + isz // 2 + 2), isz)
        name = t("g." + self.gid) if self.gid in KC.GADGET_BY_ID else self.gid
        size = 18 if w >= 100 else 15
        size, lines = card_name_lines(name, size, fr.w - 10)
        lh = fonts.line_height(size)
        y = fr.bottom - 6 - lh * len(lines)
        for ln in lines:
            fonts.draw(s, fonts.clip(ln, size, fr.w - 8), (fr.centerx, y), size, C.INK, "ui", "midtop")
            y += lh - 2
        if self.counter is not None:
            badge = pygame.Rect(fr.right - 30, fr.y - 2, 32, 26)
            D.panel(s, badge, fill=C.BRASS, shadow=2, radius=5, highlight=False)
            fonts.draw(s, str(self.counter), badge.center, 20, C.INK, "title", "center")
        return s

    def draw(self, surf, t_now: float = 0.0) -> pygame.Rect:
        key = (self.counter, self.face, self.w, self.h)
        if self._base is None or self._key != key:
            self._base = self._build()
            self._key = key
        img = self._base
        if self.price >= 7:                     # rare: a slow sheen sweeps across
            ph = (t_now * 0.35 + self.seed) % 1.6
            if ph < 1.0:
                img = img.copy()
                x = int(-40 + ph * (self.w + 80))
                sheen = pygame.Surface(img.get_size(), pygame.SRCALPHA)
                pygame.draw.polygon(sheen, (255, 255, 255, 70), [(x, 0), (x + 22, 0), (x - 30, img.get_height()),
                                                                 (x - 52, img.get_height())])
                sheen.blit(self._base, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
                img.blit(sheen, (0, 0))
        ang = wobble(self.age, self.seed, 0.55) * 1.8 + self.tilt.value + self.wig.value * 0.06
        sc = max(0.3, self.pop.value * (1 + 0.05 * self.lift.value))
        if abs(ang) > 0.05 or abs(sc - 1) > 0.005:
            img = pygame.transform.rotozoom(img, ang, sc)
        if self.faded:
            img = img.copy()
            img.set_alpha(120)
        cx = self.pos[0]
        cy = self.pos[1] - 12 * self.lift.value + wobble(self.age * 0.7, self.seed + 3, 0.9) * 2
        r = img.get_rect(center=(int(cx), int(cy)))
        surf.blit(img, r)
        return r


def empty_slot(surf, rect) -> None:
    """A free gadget slot: a dashed outline printed on the table."""
    r = pygame.Rect(rect)
    col = C.mix(C.SMOKE, C.INK, 0.45)
    for a, b in ((r.topleft, r.topright), (r.topright, r.bottomright), (r.bottomright, r.bottomleft),
                 (r.bottomleft, r.topleft)):
        D.dashed_line(surf, col, a, b, 9, 7, 2)


# ================================================================== the ledger (sidebar)
class Ledger:
    """Left sidebar outside the hands: ante / round / keyboard, the money and the hand types."""

    def __init__(self, app, rect=SIDEBAR):
        self.app = app
        self.rect = pygame.Rect(rect)
        run = app.run
        self.money_shown = float(run.money) if run else 0.0
        self.money_last = run.money if run else 0
        self.money_pop = Spring(1.0, 520, 14)
        self.money_target = None   # set to count towards a value other than run.money (the cash-out)
        self.fx = Particles(200)

    def money_rect(self) -> pygame.Rect:
        return pygame.Rect(self.rect.x + 14, self.rect.y + 188, self.rect.w - 28, 86)

    def update(self, dt: float) -> None:
        run = self.app.run
        if run is None:
            return
        if run.money != self.money_last:
            up = run.money > self.money_last
            self.money_pop.kick(0.35 if up else 0.18)
            if up:
                mr = self.money_rect()
                self.fx.burst((mr.centerx, mr.centery), 8, "coin", speed=(120, 300), angle=(-160, -20),
                              size=(14, 20), gravity=900)
            self.money_last = run.money
        goal = run.money if self.money_target is None else self.money_target
        self.money_shown += (goal - self.money_shown) * (1 - math.exp(-10 * dt))
        if abs(goal - self.money_shown) < 0.05:
            self.money_shown = float(goal)
        self.money_pop.update(dt)
        self.fx.update(dt)

    def draw(self, surf) -> None:
        run = self.app.run
        if run is None:
            return
        r = self.rect
        D.panel(surf, r, fill=C.LACQUER, shadow=7, radius=8)
        # the run card: ante, round, keyboard
        card = pygame.Rect(r.x + 14, r.y + 14, r.w - 28, 160)
        D.panel(surf, card, fill=C.PLUM, shadow=4, radius=6)
        fonts.draw(surf, "ANTE", (card.x + 16, card.y + 12), 22, C.SMOKE, "title")
        fonts.draw(surf, ante_text(run), (card.x + 16, card.y + 36), 50, C.BRASS, "title", shadow=C.INK,
                   shadow_offset=(0, 4))
        fonts.draw(surf, f"{t('play.round')} {run.round}", (card.right - 14, card.y + 18), 26, C.CREAM, "ui",
                   "topright")
        col = deck_color(run.kb.id)
        dot = pygame.Rect(card.x + 16, card.bottom - 40, 26, 26)
        D.keycap(surf, dot, col, None, depth=5, radius=4)
        name = fonts.clip(t("kb." + run.kb.id), 24, card.w - 64)
        fonts.draw(surf, name, (dot.right + 10, dot.centery), 24, C.CREAM, "ui", "midleft")
        # money
        mr = self.money_rect()
        D.panel(surf, mr, fill=C.INK, shadow=0, radius=6, border=2)
        D.icon(surf, "coin", (mr.x + 38, mr.centery), 46)
        img = fonts.text_shadow(f"${int(round(self.money_shown))}", 52, C.BRASS, C.shade(C.BRASS, 0.4), (0, 4))
        if abs(self.money_pop.value - 1) > 0.01:
            img = pygame.transform.rotozoom(img, 0, max(0.3, self.money_pop.value))
        surf.blit(img, img.get_rect(midleft=(mr.x + 74, mr.centery + 2)))
        # hand types and their levels (handy in the shop with manuals)
        y = mr.bottom + 20
        fonts.draw(surf, t("hands.title"), (r.x + 18, y), 20, C.SMOKE, "title")
        y += 32
        for hid in KC.HAND_ORDER:
            lvl = run.hand_levels[hid]
            c, m = KC.hand_values(hid, lvl)
            up = lvl > 1
            name = t("hand." + hid)
            fs = fonts.fit_size(name, 22, 130, "ui", min_size=16)
            fonts.draw(surf, fonts.clip(name, fs, 130), (r.x + 16, y + (22 - fs) // 2), fs,
                       C.BRASS if up else C.CREAM, "ui")
            fonts.draw(surf, str(lvl), (r.x + 156, y), 20, C.BRASS if up else C.SMOKE, "ui", "midtop")
            chip = pygame.Rect(r.x + 168, y - 1, 44, 26)
            mul = pygame.Rect(r.x + 216, y - 1, 44, 26)
            D.rrect(surf, C.COBALT, chip, 4)
            D.rrect(surf, C.SIGNAL, mul, 4)
            fonts.draw(surf, str(c), chip.center, 20, C.CREAM, "ui", "center")
            fonts.draw(surf, fmt_mult(m), mul.center, 20, C.CREAM, "ui", "center")
            y += 34
        # best of the run
        st = run.stats
        y += 6
        D.dashed_line(surf, C.shade(C.SMOKE, 0.6), (r.x + 18, y), (r.right - 18, y), 6, 5, 2)
        y += 12
        for label, val in ((t("over.best_hand"), num(st["best_hand"])),
                           (t("over.best_wpm"), f"{st['best_wpm']:.0f} {t('play.wpm')}")):
            fonts.draw(surf, label, (r.x + 18, y), 22, C.SMOKE, "ui")
            fonts.draw(surf, val, (r.right - 18, y), 22, C.CREAM, "ui", "topright")
            y += 28
        self.fx.draw(surf)


# ================================================================== deal-in (loading)
class RunLoading(Scene):
    """The terminal's LoadingScreen as a croupier dealing keycaps: a title, a progress bar with the
    loading steps and a tip. Any key skips it after 0.25 s; then ``after()`` runs."""

    palette = "boot"
    music = "loading"

    def __init__(self, app, heading: str, after, duration: float = 1.3, color=C.BRASS):
        super().__init__(app)
        self.heading = heading
        self.after = after
        self.duration = duration
        self.color = color
        self.tip = t(f"tip.{random.randint(1, 10)}")
        self.steps = [t("loading.tune"), t("loading.lube"), t("loading.shuffle"), t("loading.music")]
        self.done = False
        self.rng = random.Random(len(heading))
        self.caps = []
        letters = "KEYCAPGAMBIT"
        for i in range(12):
            self.caps.append({"ch": letters[i], "delay": 0.05 * i, "ang": self.rng.uniform(-14, 14),
                              "face": self.rng.choice([C.CREAM, C.CREAM, C.BRASS, C.PLUM, self.color])})

    def progress(self) -> float:
        return min(1.0, self.age / self.duration)

    def finish(self) -> None:
        if not self.done:
            self.done = True
            self.after()

    def on_key(self, key, mods):
        if self.age > 0.25:
            self.finish()

    def on_text(self, ch):
        if self.age > 0.25:
            self.finish()

    def on_mouse(self, kind, pos, button):
        if kind == "up" and self.age > 0.25:
            self.finish()

    # the sizes the play / shop / cash-out screens draw with (warmed behind the card: no first-frame hitch)
    WARM = {"title": (18, 20, 22, 24, 26, 28, 30, 32, 36, 40, 54, 64), "ui": (18, 20, 22, 24, 26, 28),
            "mono": (30,)}

    def update(self, dt):
        if not getattr(self, "_warm", False) and self.age > 0.1:
            self._warm = True   # after the first frames, so the card is already on screen
            fonts.prewarm(self.WARM)
        if self.progress() >= 1.0:
            self.finish()

    def draw(self, surf):
        cx = C.W // 2
        # the dealt keycaps: KEYCAP over GAMBIT, two gently curved rows, every cap clear of its neighbour
        cw, ch, pitch = 62, 66, 72
        for i, cap in enumerate(self.caps):
            k = ease("out_back", (self.age - cap["delay"]) / 0.45)
            if k <= 0:
                continue
            row, j = divmod(i, 6)
            off = j - 2.5
            a = off * 3.0
            tx, ty = cx + off * pitch, 118 + row * 88 + off * off * 2.4
            sx, sy = cx, C.H + 120
            x, y = sx + (tx - sx) * k, sy + (ty - sy) * k
            face = cap["face"]
            img = D.keycap_surface(cw, ch, face, cap["ch"], C.INK if C.luma(face) > 0.5 else C.CREAM, depth=8,
                                   size=32, kind="title", shadow=5)
            spin = (1 - k) * 160
            rot = pygame.transform.rotozoom(img, -a + spin + math.sin(self.age * 2 + i) * 1.5, 1.0)
            surf.blit(rot, rot.get_rect(center=(int(x), int(y))))
        title(surf, self.heading, (cx, 300), 50, self.color, "midtop")
        p = self.progress()
        bar = pygame.Rect(cx - 260, 392, 520, 22)
        D.rrect(surf, C.shade(C.SMOKE, 0.55), bar.inflate(6, 6), 6)   # a visible rim around the ink well
        D.progress_bar(surf, bar, max(0.02, p), fill=C.BRASS, back=C.INK, notches=4)
        step = self.steps[min(len(self.steps) - 1, int(p * len(self.steps)))]
        fonts.draw(surf, step, (cx, bar.bottom + 12), 24, C.SMOKE, "ui", "midtop")
        # the tip, on a slip of paper
        tip = pygame.Rect(cx - 330, 500, 660, 120)
        D.panel(surf, tip, fill=C.CREAM, shadow=6, radius=5, ticket=True)
        fonts.draw(surf, t("loading.tip"), (tip.x + 26, tip.y + 14), 22, C.OXBLOOD, "title")
        for i, ln in enumerate(fonts.wrap(self.tip, 26, tip.w - 52)[:3]):
            fonts.draw(surf, ln, (tip.x + 26, tip.y + 46 + i * 26), 26, C.INK, "ui")
        if self.age > 0.25:
            a = int(160 + 90 * math.sin(self.age * 4))
            fonts.draw(surf, t("loading.skip"), (cx, C.H - 26), 22, C.SMOKE, "ui", "midbottom", alpha=a)


# ================================================================== hand type rows
def draw_hand_row(surf, run, hid: str, rect, size: int = 26, desc: bool = True, sel: bool = False) -> None:
    """One row of the hand types table: name, level, chips × mult tiles and what it needs."""
    r = pygame.Rect(rect)
    lvl = run.hand_levels[hid] if run else 1
    c, m = KC.hand_values(hid, lvl)
    if sel:
        D.rrect(surf, C.PLUM, r.inflate(10, 6), 6)
    fonts.draw(surf, t("hand." + hid), (r.x + 8, r.y + 4), size, C.BRASS if lvl > 1 else C.CREAM, "ui")
    fonts.draw(surf, t("play.lvl", n=lvl), (r.x + 300, r.y + 6), size - 4, C.SMOKE, "ui")
    D.tile(surf, pygame.Rect(r.x + 380, r.y, 84, 46), str(c), "chips")
    fonts.draw(surf, "×", (r.x + 478, r.y + 20), 30, C.CREAM, "title", "center")
    D.tile(surf, pygame.Rect(r.x + 494, r.y, 84, 46), fmt_mult(m), "mult")
    if desc:
        d = t("handd." + hid, w=run.fast_threshold() if run else 60)
        fonts.draw(surf, fonts.clip(d, size - 6, 280), (r.x + 8, r.y + 30), size - 6, C.SMOKE, "ui")


KEYWORDS = {"enter", "esc", "tab", "entrée", "échap", "espacio", "space", "espaço", "espace", "←→", "↑↓",
            "shift+tab", "f1", "ctrl+w", "retroceso", "backspace"}


def split_hint(text: str) -> list:
    """'Enter jugar · Esc pausa' -> [("Enter", "jugar"), ("Esc", "pausa")]; parts without a key
    ("Empieza a escribir") get an empty key."""
    out = []
    for part in text.split(" · "):
        part = part.strip()
        head = part.split(" ")[0]
        if ":" in head or (":" in part and part.index(":") < 14):
            k, rest = part.split(":", 1)
            out.append((k.strip(), rest.strip()))
        elif head.lower() in KEYWORDS or (head and not any(ch.isalpha() for ch in head)):
            out.append((head, part[len(head):].strip()))
        else:
            out.append(("", part))
    return out


def hint(surf, items, pos=None, size: int = 20, color=C.SMOKE, anchor: str = "midbottom") -> pygame.Rect:
    """A row of key hints at the bottom; items are (key, label) and an empty key draws text only."""
    if isinstance(items, str):
        items = split_hint(items)
    pos = pos or (C.W // 2, C.H - 8)
    gap = 22
    widths = []
    for key, label in items:
        kw = (max(size + 6, fonts.measure(key, size - 4, "ui")[0] + 14) + 8) if key else 0
        widths.append(kw + fonts.measure(label, size, "ui")[0])
    total = pygame.Rect(0, 0, sum(widths) + gap * (len(items) - 1), size + 6)
    setattr(total, anchor, pos)
    x = total.x
    for (key, label), w in zip(items, widths):
        if key:
            D.key_hint(surf, (x, total.y), key, label, size, color)
        else:
            fonts.draw(surf, label, (x, total.centery), size, color, "ui", "midleft")
        x += w + gap
    return total


__all__ = ["ART", "BLIND_COLORS", "BLIND_ICONS", "SIDEBAR", "blind_label", "ante_text", "num", "deck_color",
           "switch_rgb", "design_in_game", "real_sound_in_game", "click", "item_name", "item_desc", "apply_debug",
           "title", "stamp", "ClassicBoard", "make_board", "board_colors", "GadgetCard", "empty_slot", "Ledger",
           "RunLoading", "draw_hand_row", "hint", "split_hint", "tg"]
