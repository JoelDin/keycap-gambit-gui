"""The shop (the terminal's ShopScreen): gadgets, switches and manuals as keycap-cards; buy, sell,
reroll; switches get installed on a key by typing its letter or clicking it on the keyboard."""

from __future__ import annotations

import math

import pygame

from keycap_gambit import content as KC
from keycap_gambit import words as W
from keycap_gambit.engine import Shop

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import code_for, layout_of
from ..ui.particles import Particles
from ..ui.tween import Spring
from ..ui.widgets import Tooltip
from . import run_common as R
from .base import Scene

MAIN_X = R.SIDEBAR.right + 20
MAIN_W = C.W - MAIN_X - 14
ITEM_Y = 196
OWN_Y = 512
BOARD_SMALL = pygame.Rect(MAIN_X + 600, 430, MAIN_W - 600, 230)
BOARD_BIG = pygame.Rect(MAIN_X, 330, MAIN_W, 330)


class ItemCard(R.GadgetCard):
    """A switch or a manual as a keycap-card (gadgets use GadgetCard as they are)."""

    def __init__(self, item, center, w, h, seed):
        self.item = item
        face = C.CREAM
        if item["kind"] == "switch":
            face = C.mix(R.switch_rgb(item["id"]), C.CREAM, 0.15)
        elif item["kind"] == "manual":
            face = C.mix(C.TEAL, C.CREAM, 0.2)
        super().__init__(item["id"], center, w, h, seed=seed, face=face, price=item["price"])

    def _build(self):
        if self.item["kind"] == "gadget":
            return super()._build()
        w, h = self.w, self.h
        s = pygame.Surface((w + 10, h + 10), pygame.SRCALPHA)
        fr = D.keycap(s, pygame.Rect(2, 2, w, h), self.face, None, depth=9, shadow=5, radius=8)
        ink = C.INK if C.luma(self.face) > 0.5 else C.CREAM
        isz = int(min(fr.w, fr.h) * 0.5)
        icon = "switch" if self.item["kind"] == "switch" else "manual"
        D.icon(s, icon, (fr.centerx, fr.y + 12 + isz // 2 + 4), isz,
               color=R.switch_rgb(self.item["id"]) if icon == "switch" else None)
        name = R.item_name(self.item)
        if self.item["kind"] == "manual":
            name = t("hand." + self.item["id"])
        lines = fonts.wrap(name, 18, fr.w - 10)[:2]
        lh = fonts.line_height(18)
        y = fr.bottom - 6 - lh * len(lines)
        for ln in lines:
            fonts.draw(s, fonts.clip(ln, 18, fr.w - 8), (fr.centerx, y), 18, ink, "ui", "midtop")
            y += lh - 2
        return s


class ShopScene(Scene):
    palette = "shop"
    music = "shop"

    def __init__(self, app, shop: Shop | None = None):
        super().__init__(app)
        self.shop = shop or Shop(app.run)
        app.checkpoint("shop", self.shop)
        self.row, self.col = 0, 0
        self.installing: int | None = None
        self.layout = layout_of(app.save)
        self.ledger = R.Ledger(app)
        self.fx = Particles(400)
        self.tip = Tooltip(320, 22)
        self.board = R.make_board(app, BOARD_SMALL)
        self.board_big = False
        self.items: list = []
        self.owned: list = []
        self._items_key = None
        self._owned_key = None
        self.btns = {"reroll": pygame.Rect(MAIN_X + MAIN_W - 470, 22, 220, 64),
                     "next": pygame.Rect(MAIN_X + MAIN_W - 236, 22, 236, 64),
                     "sell": pygame.Rect(0, 0, 150, 46)}
        self.press = {k: Spring(0.0, 700, 26) for k in self.btns}
        self._down = None
        self.mouse = (0, 0)
        self.hover_code = None
        self._sync()

    def save_point(self):
        self.app.checkpoint("shop", self.shop)

    # ------------------------------------------------------------ cards
    def _sync(self):
        run = self.app.run
        key = tuple((it["kind"], it["id"], it["sold"]) for it in self.shop.items)
        if key != self._items_key:
            self._items_key = key
            n = len(self.shop.items)
            gap = 22
            w = 140
            x0 = MAIN_X + (MAIN_W - (n * w + (n - 1) * gap)) // 2 + w // 2
            self.items = [ItemCard(it, (x0 + i * (w + gap), ITEM_Y), w, 164, seed=i * 1.3)
                          for i, it in enumerate(self.shop.items)]
            for c, it in zip(self.items, self.shop.items):
                c.faded = it["sold"]
        okey = tuple((g["id"], g.get("n", 0)) for g in run.gadgets)
        if okey != self._owned_key:
            self._owned_key = okey
            self.owned = []
            for i, g in enumerate(run.gadgets):
                counter = g.get("n") if g["id"] in ("plant", "energy") else None
                self.owned.append(R.GadgetCard(g["id"], (MAIN_X + 60 + i * 114, OWN_Y + 2), 96, 112, seed=i * 2.1,
                                               counter=counter))
        self.board.set_colors(R.board_colors(self.app, run.switches))

    def n_cols(self):
        return len(self.shop.items) + 2 if self.row == 0 else max(1, len(self.app.run.gadgets))

    # ------------------------------------------------------------ actions
    def buy(self, i):
        app, run, audio, shop = self.app, self.app.run, self.app.audio, self.shop
        status = shop.buy(i)
        item = shop.items[i]
        card = self.items[i]
        if status == "ok":
            audio.play("buy")
            if item["kind"] == "manual":
                app.toast(t("shop.leveled", hand=t("hand." + item["id"]), n=run.hand_levels[item["id"]]), "good")
            else:
                app.toast(t("shop.bought", name=R.item_name(item)), "money")
            card.trigger(1.3)
            self.fx.burst(card.pos, 18, "coin", speed=(140, 380), size=(14, 20))
            self.fx.burst(card.pos, 10, "cap", letters="$", colors=[C.BRASS, C.CREAM], speed=(120, 300))
        elif status == "install":
            audio.play("confirm")
            self.installing = i
            card.trigger(0.6)
        elif status == "money":
            audio.play("error")
            card.wig.push(-200)
            app.toast(t("shop.cant_afford"), "error")
        elif status == "full":
            audio.play("error")
            app.toast(t("shop.full"), "error")
        else:
            audio.play("error")
        self.after_action()

    def sell(self, gi):
        run, shop = self.app.run, self.shop
        if not (0 <= gi < len(run.gadgets)):
            return
        name = t("g." + run.gadgets[gi]["id"])
        pos = self.owned[gi].pos if gi < len(self.owned) else (C.W // 2, OWN_Y)
        price = shop.sell(gi)
        self.app.audio.play("coin")
        self.app.toast(t("shop.sold", name=name, n=price), "money")
        self.fx.burst(pos, 12, "coin", speed=(140, 360), size=(14, 20))
        self.fx.burst(pos, 10, "scrap", colors=[C.CREAM, C.SMOKE], speed=(140, 360))
        if not run.gadgets:
            self.row, self.col = 0, 0
        else:
            self.col = min(self.col, len(run.gadgets) - 1)
        self.after_action()

    def reroll(self):
        if self.shop.reroll():
            self.app.audio.play("discard")
            self.fx.burst((MAIN_X + MAIN_W // 2, ITEM_Y), 24, "cap", letters="?$", speed=(200, 500))
            self.app.fx.shake(4, 0.2)
        else:
            self.app.audio.play("error")
            self.app.toast(t("shop.cant_afford"), "error")
        self.after_action()

    def install(self, key):
        audio = self.app.audio
        key = W.strip_accents(key)
        if key not in KC.ALL_KEYS:
            audio.play("error")
            self.app.toast(tg("run.not_letter"), "error", 1.4)
            return
        item = self.shop.items[self.installing]
        if self.shop.buy(self.installing, key=key) == "ok":
            audio.play("install")
            audio.play_switch(KC.SWITCH_BY_ID[item["id"]].sound)
            code = code_for(key, self.layout)
            self.board.set_colors(R.board_colors(self.app, self.app.run.switches))
            self.board.tap(code)
            self.board.flash(code, (255, 255, 255), 0.6)
            kr = self.board.key_rect(code)
            if kr:
                self.fx.burst(kr.center, 18, "chip", colors=[R.switch_rgb(item["id"]), C.CREAM], speed=(120, 340))
            self.app.toast(t("shop.installed", name=t("sw." + item["id"]), k=key.upper()), "money")
        self.installing = None
        self.after_action()

    def after_action(self):
        self._sync()
        if self.app.scene is self and self.app.run:
            self.app.checkpoint("shop", self.shop)

    def leave_shop(self):
        from .run_blind import BlindSelectScene
        app = self.app
        run = app.run
        app.audio.play("confirm")
        if run.blind_idx == 0:
            app.goto(R.RunLoading(app, f"ANTE {run.ante}", lambda: app.goto(BlindSelectScene(app)), duration=2.0))
        else:
            app.goto(BlindSelectScene(app), "keys")

    def activate(self):
        if self.row == 1:
            if self.app.run.gadgets:
                self.sell(self.col)
            return
        n = len(self.shop.items)
        if self.col == n:
            self.press["reroll"].value = 1.0
            self.reroll()
        elif self.col == n + 1:
            self.press["next"].value = 1.0
            self.leave_shop()
        else:
            self.buy(self.col)

    # ------------------------------------------------------------ input
    def on_key(self, key, mods):
        audio = self.app.audio
        if self.installing is not None:
            if key == "ESC":
                audio.play("back")
                self.installing = None
            return
        if key == "ESC":
            from .run_pause import PauseOverlay
            self.app.push(PauseOverlay(self.app))
        elif key in ("LEFT", "RIGHT"):
            self.col = (self.col + (1 if key == "RIGHT" else -1)) % self.n_cols()
            audio.play("select")
        elif key in ("UP", "DOWN"):
            self.row = 1 - self.row if self.app.run.gadgets else 0
            self.col = min(self.col, self.n_cols() - 1)
            audio.play("select")
        elif key == "ENTER":
            self.activate()

    def on_text(self, ch):
        if self.installing is not None:
            if ch != " ":
                self.install(ch)
            return
        if ch == " ":
            self.activate()

    def on_key_event(self, kind, code):
        if kind == "down":
            self.board.press(code)
        else:
            self.board.release(code)

    def on_mouse(self, kind, pos, button):
        self.mouse = pos
        if self.installing is not None:
            if kind == "move":
                self.hover_code = self.board.code_at(pos)
            elif kind == "up" and button == 1:
                code = self.board.code_at(pos)
                ch = next((c for c in KC.ALL_KEYS if code_for(c, self.layout) == code), None) if code else None
                if ch:
                    self.install(ch)
            elif kind == "up" and button == 3:
                self.app.audio.play("back")
                self.installing = None
            return
        if kind == "move":
            for i, c in enumerate(self.items):
                if c.hit(pos) and (self.row, self.col) != (0, i):
                    self.row, self.col = 0, i
                    self.app.audio.play("select", 0.5)
            for i, c in enumerate(self.owned):
                if c.hit(pos) and (self.row, self.col) != (1, i):
                    self.row, self.col = 1, i
                    self.app.audio.play("select", 0.5)
            n = len(self.shop.items)
            for k, col in (("reroll", n), ("next", n + 1)):
                if self.btns[k].collidepoint(pos):
                    self.row, self.col = 0, col
        elif kind == "down" and button == 1:
            for k, r in self.btns.items():
                if r.collidepoint(pos) and (k != "sell" or self.row == 1):
                    self._down = k
                    self.press[k].target = 1.0
                    return
            for i, c in enumerate(self.items):
                if c.hit(pos):
                    self._down = ("item", i)
        elif kind == "up" and button == 1:
            was, self._down = self._down, None
            for s in self.press.values():
                s.target = 0.0
            if was in ("reroll", "next") and self.btns[was].collidepoint(pos):
                self.reroll() if was == "reroll" else self.leave_shop()
            elif was == "sell" and self.btns["sell"].collidepoint(pos) and self.row == 1:
                self.sell(self.col)
            elif isinstance(was, tuple) and self.items[was[1]].hit(pos):
                self.buy(was[1])
        elif kind == "up" and button == 3:
            from .run_pause import PauseOverlay
            self.app.push(PauseOverlay(self.app))

    # ------------------------------------------------------------ frame
    def update(self, dt):
        if self.app.run is None:
            return
        self._sync()
        want_big = self.installing is not None
        if want_big != self.board_big:
            self.board_big = want_big
            self.board.set_rect(BOARD_BIG if want_big else BOARD_SMALL)
        for i, c in enumerate(self.items):
            c.selected = self.row == 0 and self.col == i and self.installing is None
            c.update(dt, self.mouse if self.installing is None else None)
        for i, c in enumerate(self.owned):
            c.selected = self.row == 1 and self.col == i
            c.update(dt, self.mouse)
        if self.installing is not None and self.hover_code:
            self.board.set_targets([self.hover_code])
        else:
            self.board.set_targets(())
        self.board.update(dt)
        for s in self.press.values():
            s.update(dt)
        self.ledger.update(dt)
        self.fx.update(dt)
        self.tip.hide()
        self.tip.update(dt)

    def draw(self, surf):
        if self.app.run is None:
            return
        run = self.app.run
        shop = self.shop
        self.ledger.draw(surf)
        # the sign
        sign = pygame.Rect(MAIN_X + 6, 18, 270, 70)
        D.sticker(surf, sign, fill=C.BRASS, angle=-3 + math.sin(self.age * 1.2) * 0.6, text=None, shadow=5)
        R.title(surf, t("shop.title"), (sign.centerx, sign.centery - 2), 40, C.INK, "center")
        n = len(shop.items)
        for k, col, face in (("reroll", n, C.TEAL), ("next", n + 1, C.SIGNAL)):
            r = self.btns[k]
            sel = self.row == 0 and self.col == col and self.installing is None
            label = t("shop.reroll", n=shop.reroll_cost) if k == "reroll" else t("shop.next")
            rr = r.move(0, -4 if sel else 0)
            D.keycap(surf, rr, C.BRASS if sel else face, label, C.INK, depth=8, press=self.press[k].value,
                     shadow=5, size=24)
        if self.installing is not None:
            self._draw_install(surf)
        else:
            self._draw_items(surf)
            self._draw_desc(surf)
            self._draw_owned(surf)
            self.board.draw(surf)
        if run.blind_idx == 2 and self.installing is None:
            spec = run.boss_for(run.ante)
            msg = t("shop.next_boss", name=run.boss_name(spec), desc=" / ".join(run.boss_desc_lines(spec)))
            D.icon(surf, "skull", (MAIN_X + 14, C.H - 52), 24)
            fonts.draw(surf, fonts.clip(msg, 22, MAIN_W - 40), (MAIN_X + 32, C.H - 52), 22, C.SIGNAL, "ui", "midleft")
        self.fx.draw(surf)
        R.hint(surf, t("shop.hint"), (MAIN_X + MAIN_W // 2, C.H - 6))

    def _draw_items(self, surf):
        run = self.app.run
        for c, it in zip(self.items, self.shop.items):
            c.draw(surf, self.age)
            if it["sold"]:
                R.stamp(surf, t("shop.sold_out"), c.pos, 20, C.SMOKE, angle=-14)
                continue
            tag = pygame.Rect(0, 0, 64, 34)
            tag.midtop = (int(c.pos[0]), int(c.pos[1] + c.h // 2 + 8 - 10 * c.lift.value))
            afford = run.money >= it["price"]
            D.panel(surf, tag, fill=C.BRASS if afford else C.SIGNAL, shadow=3, radius=4, ticket=True,
                    highlight=False)
            fonts.draw(surf, f"${it['price']}", tag.center, 24, C.INK if afford else C.CREAM, "title", "center")

    def _draw_desc(self, surf):
        run, shop = self.app.run, self.shop
        r = pygame.Rect(MAIN_X, 322, MAIN_W, 92)
        D.panel(surf, r, fill=C.CREAM, shadow=6, radius=5)
        name = desc = status = ""
        scol = C.shade(C.BRASS, 0.6)
        if self.row == 0 and self.col < len(shop.items):
            it = shop.items[self.col]
            if not it["sold"]:
                name, desc = f"{t('shop.cat_' + it['kind'])} · {R.item_name(it)}", R.item_desc(run, it)
                st = shop.can_buy(self.col)
                if st == "ok":
                    status = t("shop.buy", n=it["price"])
                elif st == "money":
                    status, scol = t("shop.cant_afford"), C.SIGNAL
                elif st == "full":
                    status, scol = t("shop.full"), C.SIGNAL
            else:
                name = t("shop.sold_out")
        elif self.row == 1 and run.gadgets:
            g = run.gadgets[min(self.col, len(run.gadgets) - 1)]
            name, desc = t("g." + g["id"]), run.gadget_desc(g)
            status = t("shop.sell", n=shop.sell_price(min(self.col, len(run.gadgets) - 1)))
        else:
            n = len(shop.items)
            name = t("shop.reroll", n=shop.reroll_cost) if self.col == n else t("shop.next")
        fonts.draw(surf, name, (r.x + 20, r.y + 12), 26, C.INK, "title")
        for j, ln in enumerate(fonts.wrap(desc, 24, r.w - 330)[:2]):
            fonts.draw(surf, ln, (r.x + 20, r.y + 44 + j * 22), 24, C.shade(C.PLUM, 1.2), "ui")
        if status:
            fonts.draw(surf, status, (r.right - 20, r.centery), 26, scol, "ui", "midright")

    def _draw_owned(self, surf):
        run = self.app.run
        fonts.draw(surf, t("shop.owned", n=len(run.gadgets), m=KC.MAX_GADGETS), (MAIN_X + 6, OWN_Y - 84), 24,
                   C.BRASS, "ui")
        for i in range(KC.MAX_GADGETS):
            if i >= len(run.gadgets):
                rr = pygame.Rect(0, 0, 96, 112)
                rr.center = (MAIN_X + 60 + i * 114, OWN_Y + 2)
                R.empty_slot(surf, rr.inflate(-6, -6))
        for c in self.owned:
            c.home[1] = OWN_Y + 2
            c.draw(surf, self.age)
        if self.row == 1 and self.owned:
            c = self.owned[min(self.col, len(self.owned) - 1)]
            b = self.btns["sell"]
            b.midtop = (int(c.home[0]), int(c.home[1] + c.h // 2 + 10))
            D.keycap(surf, b, C.BRASS, tg("run.sell", n=self.shop.sell_price(min(self.col, len(run.gadgets) - 1))),
                     C.INK, depth=7, press=self.press["sell"].value, shadow=4, size=22)
        if not run.gadgets:
            fonts.draw(surf, t("shop.none"), (MAIN_X + 300, OWN_Y + 2), 24, C.SMOKE, "ui", "center")
        # legend of installed switches, just above the small keyboard
        if self.installing is None:
            used = sorted(set(run.switches.values()))
            top = getattr(self.board, "rect", BOARD_SMALL)
            x, y = top.x + 6, max(420, top.y - 28)
            for n, sid in enumerate(used):
                name = t("sw." + sid).replace("Switch ", "")
                w = 22 + fonts.measure(name, 20, "ui")[0]
                if x + w > top.right - 60:   # leave the corner to the deck mascot
                    fonts.draw(surf, f"+{len(used) - n}", (x, y), 20, C.SMOKE, "ui")
                    break
                D.rrect(surf, R.switch_rgb(sid), (x, y + 4, 14, 14), 3)
                pygame.draw.rect(surf, C.INK, (x, y + 4, 14, 14), 1, 3)
                fonts.draw(surf, name, (x + 22, y), 20, C.CREAM, "ui", shadow=C.INK, shadow_offset=(0, 2))
                x += w + 26

    def _draw_install(self, surf):
        it = self.shop.items[self.installing]
        r = pygame.Rect(MAIN_X, 116, MAIN_W, 196)
        D.panel(surf, r, fill=C.CREAM, shadow=6, radius=6)
        D.icon(surf, "switch", (r.x + 64, r.centery), 90, color=R.switch_rgb(it["id"]),
               angle=math.sin(self.age * 3) * 6)
        fonts.draw(surf, t("shop.install", name=t("sw." + it["id"])), (r.x + 130, r.y + 24), 28, C.INK, "ui")
        fonts.draw(surf, tg("run.click_key"), (r.x + 130, r.y + 60), 24, C.shade(C.PLUM, 1.3), "ui")
        fonts.draw(surf, t("swd." + it["id"]), (r.x + 130, r.y + 100), 24, C.shade(C.PLUM, 1.1), "ui")
        if self.hover_code:
            ch = next((c for c in KC.ALL_KEYS if code_for(c, self.layout) == self.hover_code), None)
            if ch:
                msg = tg("run.install_on", k=ch.upper())
                old = self.app.run.switches.get(ch)
                if old:
                    msg += "  " + t("shop.replaces", name=t("sw." + old))
                fonts.draw(surf, msg, (r.x + 130, r.y + 146), 26, C.OXBLOOD, "title")
        self.board.draw(surf)


def _debug(app, install=False):
    from .run_select import _debug_run
    _debug_run(app, gadgets=("coffee", "plant", "energy"), money=14, switches={"s": "blue"})
    sc = ShopScene(app)
    if install:
        i = next(k for k, it in enumerate(sc.shop.items) if it["kind"] == "switch")
        sc.installing = i
        sc.hover_code = code_for("e", sc.layout)
    return sc


DEBUG_SCENES = {"run_shop": _debug, "run_shop_install": lambda app: _debug(app, True)}

__all__ = ["ShopScene", "DEBUG_SCENES"]
