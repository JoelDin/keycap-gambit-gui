"""How to play: illustrated pages (the terminal's ``howto.*`` texts, each with a little moving
diagram drawn with the house helpers: keycaps, tiles, icons and the keyboard view).

    ← → / Enter / Space   page (mouse: the ◀ ▶ caps, the page dots, wheel)
    Esc                   back home ("How to play" selected)
"""

from __future__ import annotations

import math

import pygame

from keycap_gambit import content as KC
from keycap_gambit import kbdesign as KD
from keycap_gambit.engine import gadget_desc, speed_mult

from .. import config as C
from ..i18n import get_lang, t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, finger_colors, layout_of, switch_colors
from ..ui.particles import Particles
from ..ui.tween import Spring, ease
from ..ui.widgets import Button
from .base import Scene
from .workshop import SAMPLE_SWITCHES, draw_hints

PAGES = ("blinds", "hand", "hands", "switches", "gadgets1", "gadgets2", "shop", "bosses", "controls", "school")
TEXT_RECT = pygame.Rect(48, 104, 420, 520)
STAGE = pygame.Rect(492, 92, 748, 536)
SWITCH_HEX = {sid: KD.SWITCH_RGB.get(KC.SWITCH_BY_ID[sid].color, ("#888888", "#ffffff")) for sid in
              (s.id for s in KC.SWITCHES)}
DEMO_TEXT = {"es": "el gato duerme sobre el teclado", "en": "the cat sleeps on the keyboard",
             "pt": "o gato dorme sobre o teclado", "fr": "le chat dort sur le clavier",
             "gl": "o gato dorme sobre o teclado"}


def _hex(c) -> tuple:
    return C.hex_rgb(c) if isinstance(c, str) else tuple(c[:3])


class HowToScene(Scene):
    palette = "howto"
    music = "menu"
    key_sounds = True

    def __init__(self, app, page: int = 0):
        super().__init__(app)
        self.page = page % len(PAGES)
        self.pt = 0.0                         # seconds on this page
        self.slide = Spring(0.0, 300, 24)
        self.fx = Particles(200)
        self.layout = layout_of(app.save)
        self.kb = None
        self.kb_page = None
        self.mouse = (0, 0)
        self.b_prev = Button(pygame.Rect(STAGE.x, STAGE.bottom + 14, 56, 42), "◀", "prev", size=22, shadow=4)
        self.b_next = Button(pygame.Rect(STAGE.right - 56, STAGE.bottom + 14, 56, 42), "▶", "next", size=22,
                             shadow=4)
        self._tick = 0.0
        self._prepare()

    # ------------------------------------------------------------------ pages
    def go(self, d: int) -> None:
        self.page = (self.page + d) % len(PAGES)
        self.pt = 0.0
        self.slide.value = 90.0 * (1 if d > 0 else -1)
        self.slide.velocity = 0.0
        self.fx.clear()
        self.app.audio.play("select")
        self._prepare()

    def _prepare(self) -> None:
        pid = PAGES[self.page]
        self.kb = None
        if pid in ("switches", "controls", "school"):
            d = KD.design_for({"kb_model": "custom", "kb_size": "60" if pid != "controls" else "65",
                               "kb_theme": "gambit", "kb_art": "none"}, self.layout)
            area = {"switches": pygame.Rect(0, 0, 680, 250), "controls": pygame.Rect(0, 0, 700, 300),
                    "school": pygame.Rect(0, 0, 680, 280)}[pid]
            self.kb = KeyboardView(d, area, art=False, frow=False, shadow=6)
            if pid == "switches":
                self.kb.set_colors(switch_colors(SAMPLE_SWITCHES, self.layout))
            elif pid == "school":
                self.kb.set_colors(finger_colors(self.layout))
        self.kb_page = pid

    def heading(self, pid: str) -> str:
        return {"blinds": tg("ht.blinds"), "hand": tg("ht.hand"), "hands": t("hands.title").capitalize(),
                "switches": tg("ht.switches"), "gadgets1": tg("ht.gadgets"), "gadgets2": tg("ht.gadgets"),
                "shop": tg("ht.shop"), "bosses": tg("ht.bosses"), "controls": tg("ht.controls"),
                "school": tg("ht.school")}[pid]

    def body(self, pid: str) -> list:
        """Paragraphs for the text column."""
        return {"blinds": [t("howto.1")], "hand": [t("howto.2")], "hands": [t("howto.3")],
                "switches": [t("howto.4")], "gadgets1": [tg("ht.gadgets.d")], "gadgets2": [tg("ht.gadgets.d")],
                "shop": [t("howto.5")], "bosses": [tg("ht.bosses.d")], "controls": [t("howto.6")],
                "school": [tg("ht.school.d"), f"{t('home.learn')}: {t('home.learn.d')}",
                           f"{t('home.free')}: {t('home.free.d')}"]}[pid]

    # ------------------------------------------------------------------ input
    def back(self) -> None:
        from . import go_menu
        self.app.audio.play("back")
        go_menu(self.app, "howto", "ink")

    def on_key(self, key, mods):
        if key == "ESC":
            self.back()
        elif key in ("RIGHT", "ENTER", "TAB", "PGDN"):
            self.go(1)
        elif key in ("LEFT", "BTAB", "PGUP"):
            self.go(-1)

    def on_text(self, ch):
        if ch == " ":
            self.go(1)

    def on_mouse(self, kind, pos, button):
        self.mouse = pos
        for b in (self.b_prev, self.b_next):
            act = b.handle_mouse(kind, pos, button)
            if act:
                self.go(-1 if act == "prev" else 1)
                return
        if kind == "wheel":
            self.go(-1 if button > 0 else 1)
        elif kind == "down" and button == 1:
            for n in range(len(PAGES)):
                if self.dot_rect(n).collidepoint(pos) and n != self.page:
                    self.go(n - self.page)
                    return
        elif kind == "down" and button == 3:
            self.back()

    def dot_rect(self, n: int) -> pygame.Rect:
        w = 30
        total = len(PAGES) * (w + 8) - 8
        x0 = STAGE.centerx - total // 2
        return pygame.Rect(x0 + n * (w + 8), STAGE.bottom + 18, w, 32)

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        self.pt += dt
        self.slide.update(dt)
        self.fx.update(dt)
        self.b_prev.update(dt)
        self.b_next.update(dt)
        if self.kb is not None:
            self.kb.update(dt)
            self._animate_kb(dt)

    def _animate_kb(self, dt) -> None:
        pid = PAGES[self.page]
        self._tick -= dt
        if self._tick > 0:
            return
        if pid == "switches":
            self._tick = 0.55
            ch = list(SAMPLE_SWITCHES)[int(self.pt / 0.55) % len(SAMPLE_SWITCHES)]
            code = code_for(ch, self.layout)
            self.kb.tap(code)
            r = self.kb.key_rect(code)
            if r is not None:
                sw = SAMPLE_SWITCHES[ch]
                bonus = {"red": "+3", "blue": "+.3", "brown": "$", "panda": "x1.03", "glass": "x1.1",
                         "silent": "✓"}[sw]
                col = C.COBALT if sw == "red" else C.MINT if sw == "silent" else C.BRASS if sw == "brown" \
                    else C.SIGNAL
                p = self._kb_pos().move(r.x, r.y)
                self.fx.burst((p.x + r.w // 2, p.y), 1, "letter", letters=bonus, colors=[col], speed=(40, 70),
                              angle=(-100, -80), gravity=-120, life=(0.8, 1.0), size=(22, 24), spin=(-20, 20),
                              drag=2.5)
        elif pid == "controls":
            self._tick = 1.1
        elif pid == "school":
            self._tick = 0.22
            seq = "fjfjdkdkslsl"
            self.kb.tap(code_for(seq[int(self.pt / 0.22) % len(seq)], self.layout))

    def _kb_pos(self) -> pygame.Rect:
        pid = PAGES[self.page]
        ox = int(self.slide.value)
        if pid == "switches":
            return pygame.Rect(STAGE.x + 34 + ox, STAGE.y + 20, 0, 0)
        if pid == "controls":
            return pygame.Rect(STAGE.x + 24 + ox, STAGE.y + 150, 0, 0)
        return pygame.Rect(STAGE.x + 34 + ox, STAGE.y + 210, 0, 0)

    def draw(self, surf):
        r = fonts.draw(surf, t("howto.title"), (44, 16), 42, C.BRASS, "title", shadow=C.INK, shadow_offset=(0, 4))
        D.scribble_underline(surf, r.x + 2, r.right - 4, r.bottom + 2, C.COBALT, seed=11)
        fonts.draw(surf, tg("ht.page", n=self.page + 1, m=len(PAGES)), (r.right + 20, r.centery + 6), 24, C.SMOKE,
                   "ui", "midleft")
        pid = PAGES[self.page]
        ox = int(self.slide.value)
        k = 1.0 - min(1.0, abs(self.slide.value) / 90.0)
        # text column
        x, y = TEXT_RECT.x + ox // 2, TEXT_RECT.y
        head = self.heading(pid)
        fs = fonts.fit_size(head.upper(), 30, TEXT_RECT.w, "title", 18)
        fonts.draw(surf, head.upper(), (x, y), fs, C.CREAM, "title", shadow=C.INK, shadow_offset=(0, 3))
        y += fs + 22
        for para in self.body(pid):
            size = 26 if len(self.body(pid)) == 1 else 24
            for ln in fonts.wrap(para, size, TEXT_RECT.w):
                fonts.draw(surf, ln, (x, y), size, C.mix(C.LACQUER, C.CREAM, 0.4 + 0.6 * k), "ui")
                y += size + 3
            y += 12
        # the illustration
        stage = STAGE.move(ox, 0)
        D.panel(surf, stage, fill=C.mix(C.INK, C.LACQUER, 0.6), shadow=7, radius=10)
        D.rrect(surf, C.shade(C.COBALT, 0.4), stage.inflate(-14, -14), 7, 1)
        getattr(self, "_p_" + pid.rstrip("12"))(surf, stage)
        self.fx.draw(surf)
        # navigation
        self.b_prev.draw(surf)
        self.b_next.draw(surf)
        for n in range(len(PAGES)):
            dr = self.dot_rect(n)
            on = n == self.page
            D.keycap(surf, dr, C.BRASS if on else C.PLUM, str(n + 1), C.INK if on else C.SMOKE, depth=5,
                     press=0.0 if on else 0.5, size=16, radius=4)
        draw_hints(surf, (C.W // 2, C.H - 5), t("howto.hint"), size=19)

    # ------------------------------------------------------------------ illustrations
    def _p_blinds(self, surf, st):
        kinds = (("small", "blind_small", C.COBALT), ("big", "blind_big", C.TANGERINE), ("boss", "boss", C.SIGNAL))
        cw = 200
        x0 = st.centerx - (3 * cw + 2 * 26) // 2
        for n, (kind, ic, col) in enumerate(kinds):
            delay = n * 0.18
            k = ease("out_back", (self.pt - delay) / 0.45)
            cr = pygame.Rect(x0 + n * (cw + 26), st.y + 40 + int((1 - k) * 60), cw, 260)
            if k <= 0:
                continue
            fill = C.OXBLOOD if kind == "boss" else C.LACQUER
            D.panel(surf, cr, fill=fill, shadow=6)
            bob = math.sin(self.pt * 2 + n) * 4
            D.icon(surf, ic, (cr.centerx, cr.y + 74 + bob), 86, color=col)
            fonts.draw(surf, t("blind." + kind), (cr.centerx, cr.y + 132), 24, C.CREAM, "ui", "midtop")
            fonts.draw(surf, t("blind.target"), (cr.centerx, cr.y + 166), 18, C.SMOKE, "ui", "midtop")
            D.tile(surf, pygame.Rect(cr.x + 26, cr.y + 188, cw - 52, 50), f"{KC.target_for(1, kind):,}", "chips")
            D.sticker(surf, pygame.Rect(cr.right - 62, cr.y - 14, 70, 32), fill=C.BRASS, angle=8,
                      text=f"${KC.BLIND_REWARD[kind]}", size=22, color=C.INK, kind="title", shadow=3)
        # the ante ladder
        ly = st.bottom - 130
        fonts.draw(surf, "ANTE", (st.x + 40, ly - 6), 20, C.SMOKE, "title", "bottomleft")
        cur = int(self.pt / 0.9) % 8
        step = (st.w - 80) // 8
        for a in range(8):
            r = pygame.Rect(st.x + 40 + a * step, ly, step - 10, 54)
            done = a < cur
            face = C.MINT if done else C.BRASS if a == cur else C.PLUM
            D.keycap(surf, r, face, str(a + 1), C.INK if a <= cur else C.SMOKE, depth=7, size=24, kind="title",
                     press=0.6 if done else 0.0)
            if a == 7:
                D.icon(surf, "crown", (r.centerx, r.y - 18), 32)
        fonts.draw(surf, f"{KC.target_for(8, 'boss'):,}", (st.right - 44, st.bottom - 32), 20, C.SIGNAL, "title",
                   "bottomright")

    def _p_hand(self, surf, st):
        text = DEMO_TEXT.get(get_lang(), DEMO_TEXT["en"])
        loop = self.pt % 8.0
        n = min(len(text), int(loop / 0.085))
        box = pygame.Rect(st.x + 30, st.y + 34, st.w - 60, 120)
        D.panel(surf, box, fill=C.CREAM, shadow=5, radius=6)
        x = box.x + 20
        y = box.y + 26
        for i, ch in enumerate(text):
            col = C.mix(C.CREAM, C.SMOKE, 0.75)
            if i < n:
                col = C.SIGNAL if i == 9 and loop < 4.5 else C.shade(C.TEAL, 0.8)
            img = fonts.text(ch, 26, col, "mono")
            dy = -6 * max(0.0, 1 - (loop - i * 0.085) / 0.12) if i < n else 0
            if x + img.get_width() > box.right - 20:
                x = box.x + 20
                y += 36
            surf.blit(img, (x, y + dy))
            if i == n and (self.pt * 2.4) % 1 < 0.6:
                pygame.draw.rect(surf, C.TANGERINE, (x, y + 4, 3, 28))
            x += img.get_width()
        words = text.split()
        done_words = len(text[:n].split()) if n < len(text) else len(words)
        chips = done_words * 6
        wpm = 74
        mult = round(speed_mult(wpm), 1)
        acc = 0.96
        ty = box.bottom + 40
        tw = 150
        k = ease("out_back", (loop - 3.0) / 0.4)
        cx0 = st.x + 40
        D.tile(surf, pygame.Rect(cx0, ty, tw, 92), str(chips), "chips", t("play.chips"))
        fonts.draw(surf, "×", (cx0 + tw + 24, ty + 44), 44, C.CREAM, "title", "center")
        D.tile(surf, pygame.Rect(cx0 + tw + 48, ty, tw, 92), f"{mult:g}" if k > 0.01 else "1", "mult", t("play.mult"),
               scale=1 + 0.3 * max(0.0, 1 - abs(k - 1) * 3) if k > 0.01 else 1)
        fonts.draw(surf, "×", (cx0 + 2 * tw + 72, ty + 44), 44, C.CREAM, "title", "center")
        D.tile(surf, pygame.Rect(cx0 + 2 * tw + 96, ty, tw + 20, 92), f"{acc ** 2:.2f}", "plain", "acc²")
        total = int(chips * mult * acc ** 2)
        kk = ease("out_back", (loop - 4.0) / 0.5)
        if kk > 0.01:
            tr = pygame.Rect(0, 0, 360, 96)
            tr.midtop = (st.centerx, ty + 128 + int((1 - kk) * 30))
            D.tile(surf, tr, f"{int(total * max(0.0, min(1.0, (loop - 4.0) / 0.8))):,}", "money", t("play.total"))
        fonts.draw(surf, f"{wpm} {t('play.wpm')}  ·  {int(acc * 100)}% {t('play.acc')}", (box.right - 16, box.bottom - 10),
                   20, C.shade(C.PLUM, 1.2), "ui", "bottomright")
        fonts.draw(surf, tg("ht.formula"), (st.centerx, st.bottom - 22), 24, C.BRASS, "ui", "midbottom")

    def _p_hands(self, surf, st):
        y = st.y + 18
        rh = (st.h - 36 - 5 * 6) // 6
        for n, hid in enumerate(KC.HAND_ORDER):
            c, m, _dc, _dm = KC.HAND_TYPES[hid]
            k = ease("out_back", (self.pt - n * 0.07) / 0.35)
            row = pygame.Rect(st.x + 26 + int((1 - k) * 80), y + n * (rh + 6), st.w - 52, rh)
            hot = hid == KC.HAND_ORDER[int(self.pt / 1.2) % 6]
            D.panel(surf, row, fill=C.PLUM if hot else C.LACQUER, shadow=4)
            fonts.draw(surf, t("hand." + hid), (row.x + 20, row.y + 12), 28, C.BRASS if hot else C.CREAM, "ui")
            fonts.draw(surf, fonts.clip(t("handd." + hid, w=60), 20, row.w - 290, "ui"), (row.x + 20, row.y + 46), 20,
                       C.SMOKE, "ui")
            D.tile(surf, pygame.Rect(row.right - 236, row.y + 12, 104, rh - 24), str(c), "chips", size=26)
            fonts.draw(surf, "×", (row.right - 118, row.centery), 26, C.CREAM, "title", "center")
            D.tile(surf, pygame.Rect(row.right - 104, row.y + 12, 90, rh - 24), f"{m:g}", "mult", size=26)

    def _p_switches(self, surf, st):
        if self.kb is not None:
            p = self._kb_pos()
            img = pygame.Surface(self.kb.area.size, pygame.SRCALPHA)
            self.kb.draw(img)
            surf.blit(img, p.topleft)
        y = st.y + 288
        cw = (st.w - 70) // 2
        for n, sw in enumerate(KC.SWITCHES):
            col, row_ = n % 2, n // 2
            r = pygame.Rect(st.x + 26 + col * (cw + 18), y + row_ * 82, cw, 74)
            cap, leg = SWITCH_HEX[sw.id]
            D.keycap(surf, pygame.Rect(r.x, r.y + 6, 50, 54), _hex(cap), None, depth=8, shadow=3)
            fonts.draw(surf, t("sw." + sw.id), (r.x + 62, r.y + 4), 24, C.CREAM, "ui")
            for k, ln in enumerate(fonts.wrap(t("swd." + sw.id), 18, cw - 64)[:2]):
                fonts.draw(surf, ln, (r.x + 62, r.y + 30 + k * 19), 18, C.SMOKE, "ui")

    def _p_gadgets(self, surf, st):
        pid = PAGES[self.page]
        half = (len(KC.GADGETS) + 1) // 2
        chunk = KC.GADGETS[:half] if pid == "gadgets1" else KC.GADGETS[half:]
        cols, gap = 3, 16
        cw = (st.w - 40 - (cols - 1) * gap) // cols
        ch = (st.h - 40 - 2 * 14) // 3
        for n, g in enumerate(chunk):
            col, row = n % cols, n // cols
            base = pygame.Rect(st.x + 20 + col * (cw + gap), st.y + 22 + row * (ch + 14), cw, ch - 4)
            hover = base.collidepoint(self.mouse)
            k = ease("out_back", (self.pt - n * 0.05) / 0.4)
            sway = math.sin(self.pt * 1.6 + n * 1.3) * 3
            r = base.move(0, int(sway - (8 if hover else 0) + (1 - k) * 40))
            fr = D.keycap(surf, r, C.CREAM if not hover else C.BRASS, None, depth=9, shadow=6 if not hover else 9)
            D.icon(surf, g.id, (fr.x + 38, fr.y + 36), 54, angle=math.sin(self.pt * 2 + n) * 4)
            name = t("g." + g.id)
            nl = fonts.wrap(name, 22, fr.w - 86)[:3]
            for k2, ln in enumerate(nl):
                fonts.draw(surf, ln, (fr.x + 76, fr.y + 8 + k2 * 20), 22, C.INK, "ui")
            y0 = fr.y + max(68, 14 + 20 * len(nl))
            for k2, ln in enumerate(fonts.wrap(gadget_desc(g.id), 19, fr.w - 20)[:3]):
                fonts.draw(surf, ln, (fr.x + 10, y0 + k2 * 19), 19, C.shade(C.PLUM, 1.1), "ui")
            D.sticker(surf, pygame.Rect(r.right - 50, r.bottom - 30, 52, 28), fill=C.BRASS, angle=-8, text=f"${g.price}",
                      size=19, color=C.INK, kind="title", shadow=3)

    def _p_shop(self, surf, st):
        items = (("gadget", "coffee", t("g.coffee"), KC.GADGET_BY_ID["coffee"].price),
                 ("switch", "switch", t("sw.blue"), KC.SWITCH_BY_ID["blue"].price),
                 ("manual", "manual", t("shop.manual_name", hand=t("hand.streak")), KC.MANUAL_PRICE))
        for n, (cat, ic, name, price) in enumerate(items):
            r = pygame.Rect(st.x + 30 + n * 150, st.y + 34 + int(math.sin(self.pt * 1.5 + n) * 3), 136, 200)
            fr = D.keycap(surf, r, C.CREAM, None, depth=9, shadow=5)
            D.icon(surf, ic, (fr.centerx, fr.y + 50), 60, color=C.COBALT if cat == "switch" else None)
            fonts.draw(surf, t("shop.cat_" + cat), (fr.centerx, fr.y + 92), 16, C.SMOKE, "ui", "midtop")
            for k, ln in enumerate(fonts.wrap(name, 19, fr.w - 12)[:2]):
                fonts.draw(surf, ln, (fr.centerx, fr.y + 112 + k * 19), 19, C.INK, "ui", "midtop")
            D.tile(surf, pygame.Rect(fr.x + 22, fr.bottom - 44, fr.w - 44, 38), f"${price}", "money", size=20)
        # the cash-out receipt
        rc = pygame.Rect(st.right - 262, st.y + 26, 230, 300)
        D.panel(surf, rc, fill=C.CREAM, shadow=6, radius=4, ticket=True)
        fonts.draw(surf, t("cash.title"), (rc.centerx, rc.y + 16), 20, C.INK, "title", "midtop")
        lines = [(t("cash.blind"), 4), (t("cash.hands", n=2), 2), (t("cash.interest"), 3)]
        y = rc.y + 60
        shown = min(len(lines), int(self.pt / 0.6))
        for lab, v in lines[:shown]:
            fonts.draw(surf, fonts.clip(lab, 20, rc.w - 80, "ui"), (rc.x + 16, y), 20, C.INK, "ui")
            fonts.draw(surf, f"${v}", (rc.right - 16, y), 20, C.shade(C.BRASS, 0.7), "title", "topright")
            y += 32
        D.dashed_line(surf, C.SMOKE, (rc.x + 14, y + 4), (rc.right - 14, y + 4), 5, 4, 2)
        if shown == len(lines):
            fonts.draw(surf, t("cash.total"), (rc.x + 16, y + 16), 22, C.INK, "ui")
            fonts.draw(surf, f"${sum(v for _, v in lines)}", (rc.right - 16, y + 14), 26, C.shade(C.BRASS, 0.7),
                       "title", "topright")
        for k, ln in enumerate(fonts.wrap(tg("ht.interest"), 18, rc.w - 30)[:3]):
            fonts.draw(surf, ln, (rc.x + 16, rc.bottom - 74 + k * 19), 18, C.shade(C.PLUM, 1.2), "ui")
        # coins pile up on a felt
        felt = pygame.Rect(st.x + 30, st.y + 270, st.w - 330, st.h - 300)
        D.rrect(surf, C.shade(C.TEAL, 0.45), felt, 8)
        D.rrect(surf, C.INK, felt, 8, 2)
        coins = min(14, int(self.pt * 4))
        for i in range(coins):
            cx = felt.x + 50 + (i % 7) * 58
            cy = felt.bottom - 40 - (i // 7) * 16 - (i % 3) * 3
            pygame.draw.circle(surf, C.INK, (cx + 2, cy + 3), 21)
            pygame.draw.circle(surf, C.BRASS, (cx, cy), 20)
            pygame.draw.circle(surf, C.shade(C.BRASS, 0.7), (cx, cy), 14, 2)
            fonts.draw(surf, "$", (cx, cy), 20, C.shade(C.BRASS, 0.5), "title", "center")
        if self.pt % 3 < 0.02 and coins:
            self.fx.burst((felt.centerx, felt.y + 20), 6, "coin", speed=(80, 200), angle=(-140, -40))

    def _p_bosses(self, surf, st):
        other = "en" if get_lang() != "en" else "es"
        cols, rows = 3, 5
        cw = (st.w - 40 - (cols - 1) * 12) // cols
        rh = (st.h - 40 - (rows - 1) * 10) // rows
        lit = int(self.pt / 0.7) % len(KC.BOSSES)
        for n, b in enumerate(KC.BOSSES):
            c, r_ = n % cols, n // cols
            r = pygame.Rect(st.x + 20 + c * (cw + 12), st.y + 20 + r_ * (rh + 10), cw, rh)
            hot = n == lit
            D.panel(surf, r, fill=C.OXBLOOD if hot else C.mix(C.OXBLOOD, C.INK, 0.45), shadow=4, radius=5)
            D.icon(surf, "boss", (r.x + 26, r.y + 26), 32, color=C.SIGNAL if hot else C.shade(C.SIGNAL, 0.6))
            fonts.draw(surf, fonts.clip(t("b." + b.id), 21, r.w - 56, "ui"), (r.x + 48, r.y + 12), 21,
                       C.BRASS if hot else C.CREAM, "ui")
            desc = t("bd." + b.id, lang=t("langname." + other), s=27)
            for k, ln in enumerate(fonts.wrap(desc, 16, r.w - 18)[:2]):
                fonts.draw(surf, ln, (r.x + 10, r.y + 44 + k * 16), 16, C.mix(C.SMOKE, C.CREAM, 0.3), "ui")

    def _p_controls(self, surf, st):
        if self.kb is None:
            return
        steps = (("Space", "␣ →"), ("Backspace", "⌫"), ("KeyW", "Ctrl+W"), ("Tab", "Tab"), ("Escape", "Esc"))
        cur = int(self.pt / 1.1) % len(steps)
        code, label = steps[cur]
        self.kb.set_targets([code] + (["ControlLeft"] if code == "KeyW" else []))
        p = self._kb_pos()
        img = pygame.Surface(self.kb.area.size, pygame.SRCALPHA)
        self.kb.draw(img)
        surf.blit(img, p.topleft)
        kr = self.kb.key_rect(code)
        if kr is not None:
            kr = kr.move(p.topleft)
            k = ease("out_back", (self.pt % 1.1) / 0.3)
            tag = pygame.Rect(0, 0, max(110, fonts.measure(label, 28, "title")[0] + 40), 54)
            tag.midbottom = (kr.centerx, kr.y - 30 + int((1 - k) * 20))
            tag.clamp_ip(st.inflate(-20, -20))
            pygame.draw.line(surf, C.BRASS, (tag.centerx, tag.bottom), kr.midtop, 3)
            D.sticker(surf, tag, fill=C.BRASS, angle=-4, text=label, size=28, color=C.INK, kind="title", shadow=4)
        fonts.draw(surf, t("play.hint_ready", n=3), (st.centerx, st.y + 40), 22, C.SMOKE, "ui", "midtop")

    def _p_school(self, surf, st):
        # a lesson ticket with stars
        tk = pygame.Rect(st.x + 34, st.y + 30, 330, 150)
        D.panel(surf, tk, fill=C.CREAM, shadow=6, radius=5, ticket=True)
        D.icon(surf, "learn", (tk.x + 46, tk.y + 50), 56)
        fonts.draw(surf, t("home.next", n=1).upper(), (tk.x + 88, tk.y + 24), 20, C.INK, "title")
        stars = min(3, int(self.pt / 0.6) % 5)
        for i in range(3):
            D.icon(surf, "star", (tk.x + 108 + i * 52, tk.y + 98), 44, color=C.BRASS if i < stars else C.SMOKE)
        tile = pygame.Rect(tk.right + 30, tk.y + 20, 300, 110)
        D.tile(surf, tile, f"{48 + int(self.pt * 3) % 40}", "good", t("play.wpm"))
        if self.kb is not None:
            p = self._kb_pos()
            self.kb.set_targets([code_for("f", self.layout), code_for("j", self.layout)])
            img = pygame.Surface(self.kb.area.size, pygame.SRCALPHA)
            self.kb.draw(img)
            surf.blit(img, p.topleft)


def open_howto(app) -> None:
    app.goto(HowToScene(app), "keys")


DEBUG_SCENES = {"howto": lambda app: HowToScene(app)}
DEBUG_SCENES.update({f"howto_{n + 1}": (lambda app, n=n: HowToScene(app, n)) for n in range(len(PAGES))})
