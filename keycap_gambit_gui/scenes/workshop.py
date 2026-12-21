"""My keyboard: the workbench where you design your keyboard and pick the switches you hear.

Same rows, tabs and save fields as the terminal ``WorkshopScreen`` (``save["practice"]``:
kb_model, kb_size, kb_theme, kb_art, layout, sound, sound_mode, sound_tone, sound_stereo,
kb_game, game_sound), so both editions show the same keyboard.

    Tab / Shift+Tab   section (Look · Sound · In a run)       mouse: click a tab
    ↑ ↓               row                                     mouse: hover
    ← →               change the value (with a springy dial)   mouse: click ◀ ▶ / the dial, wheel
    Enter             Switches: open the full list; toggles flip
    typing            plays your switch on the key and lights it on the preview
    Esc               back home ("My keyboard" selected)

The module also holds small helpers the other workshop screens share (prefs, sound selection,
key-hint rows, the value dial).
"""

from __future__ import annotations

import math
import random

import pygame

from keycap_gambit import kbdesign as KD
from keycap_gambit import keysound as KS
from keycap_gambit import trainer as TR

from .. import config as C
from ..i18n import t, tg
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, design_from_save, layout_of, switch_colors
from ..ui.particles import Particles
from ..ui.tween import Spring, Tween
from ..ui.widgets import Tabs
from .base import Scene

# ====================================================================== shared helpers
SIZE_NAMES = {"60": "60 %", "65": "65 %", "75": "75 %", "tkl": "TKL · 80 %", "100": "100 %"}
NAV_CODES = {"ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Tab", "Escape", "PageUp", "PageDown",
             "Home", "End"}
KEY_WORDS = {"Tab", "Enter", "Entrée", "Esc", "Échap", "Espacio", "Space", "Espaço", "Retroceso", "Backspace",
             "F11", "Ctrl+W"}
# the switches a run would show on your keys (like the terminal "How to play" board)
SAMPLE_SWITCHES = {"e": "red", "a": "blue", "o": "panda", "s": "glass", "n": "brown", "r": "silent"}


def prefs(app) -> dict:
    return app.save["practice"]


def cycle(options: list, value, d: int):
    i = options.index(value) if value in options else 0
    return options[(i + d) % len(options)]


def pack_label(i: KS.PackInfo | None) -> str:
    """'Cherry MX Brown · PBT' (+ the source when two packs share a name), like the terminal."""
    if i is None:
        return "—"
    label = i.name + (f" · {i.detail}" if i.detail else "")
    same = [o for o in KS.catalogue() if o.name == i.name and o.detail == i.detail]
    return label + (f" · {i.source}" if len(same) > 1 and i.source != "user" else "")


def model_name(mid: str) -> str:
    if mid == "custom" or mid not in KD.FAMOUS_BY_ID:
        return t("ws.custom")
    m = KD.FAMOUS_BY_ID[mid]
    return f"{m.name} ({m.year})" if m.year else m.name


def theme_name(theme: str) -> str:
    return t("wst." + theme).split(" (")[0]


def keyboard_summary(app) -> str:
    """'Sakura 65 % · Holy Panda': what the player's keyboard is, in a few words."""
    p = prefs(app)
    mid = p.get("kb_model") or "custom"
    if mid == "custom" or mid not in KD.FAMOUS_BY_ID:
        size = p.get("kb_size") if p.get("kb_size") in SIZE_NAMES else "75"
        look = f"{theme_name(p.get('kb_theme') or 'gambit')} {SIZE_NAMES[size]}"
    else:
        look = KD.FAMOUS_BY_ID[mid].name
    i = KS.info(p.get("sound"))
    return f"{look} · {pack_label(i)}" if i else look


def kind_name(i: KS.PackInfo | None) -> str:
    if i is None:
        return ""
    return t("sd.mine") if i.source == "user" else t("sdk." + (i.kind or "other"))


def apply_sound(app) -> None:
    """Point the switch player at the saved pack / mode / tone / stereo (loads in the background)."""
    app.audio.keys.select_prefs(prefs(app), layout_of(app.save))


class Demo:
    """Plays one keystroke of the chosen pack as soon as it has loaded (never blocks a frame)."""

    def __init__(self, app):
        self.app = app
        self.pending = 0.0

    def ask(self) -> None:
        self.pending = 1.6            # seconds we are willing to wait for the recording

    def update(self, dt: float) -> bool:
        if self.pending <= 0:
            return False
        keys = self.app.audio.keys
        self.pending -= dt
        if keys.ready:
            self.pending = 0.0
            keys.press("f")
            return True
        if keys.error:
            self.pending = 0.0
        return False


def hint_items(text: str) -> list:
    """'Tab sección · ↑↓ elegir · escribe para probar' -> [("Tab", "sección"), ("↑↓", "elegir"), ("", ...)]."""
    out = []
    for part in text.split(" · "):
        head, _, rest = part.partition(" ")
        if rest and (head in KEY_WORDS or (head and all(c in "↑↓←→" for c in head))):
            out.append((head, rest))
        else:
            out.append(("", part))
    return out


def draw_hints(surf, pos, text, size: int = 20, anchor: str = "midbottom", color=C.SMOKE,
               gap: int = 22) -> pygame.Rect:
    """A row of key hints from a terminal hint line (keys become little keycaps)."""
    items = hint_items(text) if isinstance(text, str) else list(text)
    widths = []
    for key, label in items:
        lw = fonts.measure(label, size, "ui")[0]
        if key:
            kw = max(size + 6, fonts.measure(key, size - 4, "ui")[0] + 14)
            widths.append(kw + 8 + lw)
        else:
            widths.append(lw)
    total = pygame.Rect(0, 0, sum(widths) + gap * max(0, len(items) - 1), size + 6)
    setattr(total, anchor, pos)
    x = total.x
    for (key, label), w in zip(items, widths):
        if key:
            D.key_hint(surf, (x, total.y), key, label, size, color)
        else:
            fonts.draw(surf, label, (x, total.centery), size, color, "ui", "midleft")
        x += w + gap
    return total


def arrow(surf, center, size: int, direction: int, color=C.INK) -> None:
    """A solid printed triangle (◀ = -1, ▶ = 1)."""
    cx, cy = center
    h = size * 0.5
    w = size * 0.42
    if direction < 0:
        pts = [(cx - w * 0.6, cy), (cx + w * 0.5, cy - h), (cx + w * 0.5, cy + h)]
    else:
        pts = [(cx + w * 0.6, cy), (cx - w * 0.5, cy - h), (cx - w * 0.5, cy + h)]
    pygame.draw.polygon(surf, color, pts)


class Dial:
    """The animation state of one value dial: the value slides in, the arrow cap you hit sinks."""

    __slots__ = ("slide", "left", "right", "pop")

    def __init__(self):
        self.slide = Spring(0.0, 520, 23)
        self.left = Spring(0.0, 900, 30)
        self.right = Spring(0.0, 900, 30)
        self.pop = Spring(1.0, 600, 18)

    def hit(self, d: int) -> None:
        self.slide.value = 34.0 * (1 if d > 0 else -1)
        self.slide.velocity = 0.0
        (self.right if d > 0 else self.left).value = 1.0
        self.pop.kick(0.10)

    def update(self, dt: float) -> None:
        self.slide.update(dt)
        self.left.update(dt)
        self.right.update(dt)
        self.pop.update(dt)


def dial_rects(rect) -> tuple:
    r = pygame.Rect(rect)
    aw = r.h
    left = pygame.Rect(r.x, r.y, aw, r.h)
    right = pygame.Rect(r.right - aw, r.y, aw, r.h)
    well = pygame.Rect(left.right + 6, r.y + 2, r.w - 2 * aw - 12, r.h - 4)
    return left, well, right


def draw_dial(surf, rect, text: str, selected: bool, dial: Dial | None = None, *, size: int = 24,
              arrows: bool = True, color=None) -> None:
    """◀ [ value ] ▶ : an ink well with the value between two little keycap arrows."""
    left, well, right = dial_rects(rect)
    D.rrect(surf, C.INK, well, 6)
    pygame.draw.line(surf, C.shade(C.LACQUER, 1.25), (well.x + 6, well.bottom - 2), (well.right - 7, well.bottom - 2), 1)
    col = color or (C.BRASS if selected else C.CREAM)
    slide = dial.slide.value if dial else 0.0
    inner = well.inflate(-12, 0)
    fs = fonts.fit_size(text, size, inner.w, "ui", 16)
    shown = fonts.clip(text, fs, inner.w, "ui")
    old = surf.get_clip()
    surf.set_clip(inner.clip(old) if old else inner)
    k = 1.0 - min(1.0, abs(slide) / 40.0)
    fonts.draw_cap(surf, shown, inner.centerx + slide, inner.centery, fs, C.mix(C.LACQUER, col, 0.35 + 0.65 * k),
                   "ui", "center")
    surf.set_clip(old)
    if arrows:
        for r, d, sp in ((left, -1, dial.left if dial else None), (right, 1, dial.right if dial else None)):
            face = C.BRASS if selected else C.shade(C.CREAM, 0.86)
            fr = D.keycap(surf, r, face, None, depth=6, press=sp.value if sp else 0.0, radius=5)
            arrow(surf, fr.center, max(8, fr.h - 12), d, C.INK)


def draw_tape(surf, rect, typed: str, placeholder: str, age: float) -> None:
    """A label-maker tape: what you type comes out embossed (white on black plastic)."""
    r = pygame.Rect(rect)
    D.hard_shadow(surf, r, 4, 3)
    pygame.draw.rect(surf, (30, 26, 38), r, 0, 3)
    # the ridged edges of embossing tape
    for x in range(r.x + 4, r.right - 4, 6):
        pygame.draw.line(surf, (48, 42, 58), (x, r.y + 2), (x + 2, r.y + 2), 1)
        pygame.draw.line(surf, (48, 42, 58), (x, r.bottom - 3), (x + 2, r.bottom - 3), 1)
    pygame.draw.rect(surf, C.INK, r, 2, 3)
    size = 22
    if typed:
        avail = r.w - 40
        shown = typed
        while shown and fonts.measure(shown, size, "mono")[0] > avail:
            shown = shown[1:]
        img = fonts.text_shadow("› " + shown, size, (236, 232, 240), (12, 10, 16), (1, 1), "mono")
        surf.blit(img, img.get_rect(midleft=(r.x + 12, r.centery)))
        if (age * 2.4) % 1 < 0.6:
            x = r.x + 12 + img.get_width() + 2
            pygame.draw.rect(surf, C.TANGERINE, (x, r.centery - 9, 3, 18))
    else:
        fonts.draw(surf, "› " + placeholder, (r.x + 12, r.centery), 20, (120, 112, 136), "ui", "midleft")


def art_surface(art, ps: int) -> pygame.Surface | None:
    """A kbdesign pixel drawing, ``ps`` px per pixel, with an ink outline (cached)."""
    if art is None:
        return None
    key = (id(art), ps)
    s = _ART_CACHE.get(key)
    if s is not None:
        return s
    aw = max(len(r) for r in art.pixels)
    ah = len(art.pixels)
    img = pygame.Surface((aw * ps, ah * ps), pygame.SRCALPHA)
    for ry, row in enumerate(art.pixels):
        for rx, ch in enumerate(row):
            if ch != ".":
                col = art.palette.get(ch)
                if col:
                    img.fill(C.hex_rgb(col), (rx * ps, ry * ps, ps, ps))
    o = max(2, ps // 2)
    out = pygame.Surface((aw * ps + 2 * o + 4, ah * ps + 2 * o + 4), pygame.SRCALPHA)
    sil = pygame.mask.from_surface(img).to_surface(setcolor=C.INK + (255,), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (o + 2, o + 2)):
        out.blit(sil, (o + dx, o + dy))
    out.blit(img, (o, o))
    _ART_CACHE[key] = out
    return out


_ART_CACHE: dict = {}


def _hexrgb(c) -> tuple:
    return C.hex_rgb(c) if isinstance(c, str) else tuple(c[:3])


# ====================================================================== the scene
ROW_H, ROW_GAP = 44, 6
ROWS_RECT = pygame.Rect(40, 130, 636, 262)
CARD_RECT = pygame.Rect(704, 78, 536, 314)
MAT_RECT = pygame.Rect(22, 404, 1236, 290)
KB_AREA = pygame.Rect(44, 424, 1192, 262)
TAPE_RECT = pygame.Rect(CARD_RECT.x + 22, CARD_RECT.bottom - 56, CARD_RECT.w - 44, 36)


class WorkshopScene(Scene):
    """'My keyboard': the one place for how your keyboard looks and sounds, in three tabs."""

    palette = "workshop"
    music = "menu"
    key_sounds = False          # we play the switch ourselves (not on the arrow keys we navigate with)
    TABS = ("look", "sound", "run")

    def __init__(self, app, tab: str = "look", focus: int = 0):
        super().__init__(app)
        p = prefs(app)
        p.setdefault("kb_model", "custom")
        self.tab = self.TABS.index(tab) if tab in self.TABS else 0
        self.card_tab = self.tab
        self.focus = focus
        self.tabs = Tabs([t("ws.tab." + x) for x in self.TABS], (ROWS_RECT.x + 6, 80), width=196, height=44,
                         gap=10, audio=app.audio, index=self.tab, keys=("BTAB", "TAB"))
        self.layout = layout_of(app.save)
        self.kb = KeyboardView(design_from_save(app.save, self.layout), pygame.Rect(0, 0, KB_AREA.w, KB_AREA.h))
        self.kb_surf = pygame.Surface(KB_AREA.size, pygame.SRCALPHA)
        self.sx = Spring(1.0, 260, 13)
        self.sy = Spring(1.0, 260, 13)
        self.morph = None            # ("fade" | "wipe", old image, Tween)
        self.dials: dict = {}
        self.nudge: dict = {}
        self.row_in = [Spring(0.0, 340, 24) for _ in range(8)]
        self.flip = None             # Tween while the info card turns over
        self.fx = Particles(240)
        self.demo = Demo(app)
        self.typed = ""
        self.typed_age = 0.0
        self.stem = Spring(0.0, 900, 26)
        self.held_stem = 0
        self._mouse_key = None
        self._mouse_dial = None
        self.rng = random.Random(3)
        self._pool = None
        self._apply_preview()

    # ------------------------------------------------------------------ model
    @property
    def tab_id(self) -> str:
        return self.TABS[self.tab]

    def rows(self, tab: str | None = None) -> list:
        p = prefs(self.app)
        tab = tab or self.tab_id
        if tab == "look":
            out = ["kb_model"]
            if (p.get("kb_model") or "custom") == "custom":
                out += ["kb_size", "kb_theme", "kb_art"]
            return out + ["layout", "kb_blank"]
        if tab == "sound":
            return ["sound", "sound_mode", "sound_tone", "sound_stereo"]
        return ["kb_game", "game_sound"]

    def label(self, row: str) -> str:
        if row == "sound_mode":
            return t("ws.sound_mode")
        if row.startswith("sound_"):
            return t("sd." + row[6:]).split(" (")[0]
        return t("ws." + row)

    def _art(self) -> str:
        p = prefs(self.app)
        theme = p.get("kb_theme") or "gambit"
        art = p.get("kb_art", KD.THEME_ART.get(theme, "none"))
        return art if art in KD.ARTS else "none"

    def value(self, row: str) -> str:
        p = prefs(self.app)
        if row == "kb_model":
            return model_name(p.get("kb_model") or "custom")
        if row == "kb_size":
            return SIZE_NAMES.get(p.get("kb_size") or "75", "75 %")
        if row == "kb_theme":
            return t("wst." + (p.get("kb_theme") or "gambit"))
        if row == "kb_art":
            return t("wsa." + self._art())
        if row == "layout":
            return layout_of(self.app.save).name
        if row == "sound":
            i = KS.info(p.get("sound"))
            return f"{pack_label(i)} · {t('sdk.' + (i.kind or 'other'))}" if i else "—"
        if row == "sound_mode":
            return t("sd.mode." + (p.get("sound_mode") or "full"))
        if row == "sound_tone":
            return t("sd.tone." + (p.get("sound_tone") or "normal"))
        if row == "sound_stereo":
            return t("sd.on") if p.get("sound_stereo", True) else t("sd.off")
        if row == "kb_blank":
            return t("ws.blank_on") if p.get("kb_blank") else t("ws.blank_off")
        if row == "kb_game":
            return t("ws.yes_design") if p.get("kb_game", True) else t("ws.no_design")
        if row == "game_sound":
            if p.get("game_sound") == "keyboard":
                info = KS.info(p.get("sound"))
                return t("ws.snd_keyboard", name=info.name if info else "—")
            return t("ws.snd_game")
        return ""

    def _art_was_default(self, theme: str) -> bool:
        p = prefs(self.app)
        return "kb_art" not in p or p.get("kb_art") == KD.THEME_ART.get(theme)

    def change(self, row: str, d: int) -> None:
        """The same changes as the terminal workshop, then the matching animation."""
        app = self.app
        p = prefs(app)
        look = False
        if row == "kb_model":
            p[row] = cycle(KD.MODEL_IDS, p.get(row) or "custom", d)
            look = True
        elif row == "kb_size":
            p[row] = cycle(list(KD.SIZES), p.get(row) or "75", d)
            look = True
        elif row == "kb_theme":
            old = p.get(row) or "gambit"
            new = cycle(KD.THEME_IDS, old, d)
            if self._art_was_default(old):        # the drawing follows the colours until you pick one
                p["kb_art"] = KD.THEME_ART.get(new, "none")
            p[row] = new
            look = True
        elif row == "kb_art":
            p[row] = cycle(KD.ART_IDS, self._art(), d)
            look = True
        elif row == "kb_blank":
            p[row] = not p.get(row, False)
            look = True
        elif row == "layout":
            p["layout"] = cycle(TR.LAYOUT_IDS, layout_of(app.save).id, d)
            self.layout = layout_of(app.save)
            apply_sound(app)
            look = True
        elif row == "sound":
            ids = [i.id for i in KS.catalogue()]
            cur = KS.info(p.get("sound"))
            if ids:
                p["sound"] = cycle(ids, cur.id if cur else ids[0], d)
                apply_sound(app)
                self.demo.ask()
        elif row in ("sound_mode", "sound_tone"):
            opts = list(KS.MODES if row == "sound_mode" else KS.TONES)
            p[row] = cycle(opts, p.get(row) or opts[0], d)
            apply_sound(app)
            self.demo.ask()
        elif row == "sound_stereo":
            p[row] = not p.get(row, True)
            apply_sound(app)
            self.demo.ask()
        elif row == "kb_game":
            p[row] = not p.get(row, True)
            self._apply_preview()
            self.kb_bump(0.97)
        elif row == "game_sound":
            p[row] = "game" if p.get(row) == "keyboard" else "keyboard"
            if p[row] == "keyboard":
                self.demo.ask()
            else:
                app.audio.play_switch("blue", gain=0.9)
        self.dial(row).hit(d)
        app.audio.play("select")
        if look:
            self._redesign()
        rows = self.rows()
        self.focus = min(self.focus, len(rows) - 1)
        if row in rows:
            self.focus = rows.index(row)

    # ------------------------------------------------------------------ preview keyboard
    def _apply_preview(self) -> None:
        p = prefs(self.app)
        on_run_tab = self.tab_id == "run"
        if on_run_tab and p.get("kb_game", True):
            self.kb.set_colors(switch_colors(SAMPLE_SWITCHES, self.layout))
        else:
            self.kb.set_colors({})
        self.kb.dim = 0.62 if on_run_tab and not p.get("kb_game", True) else 0.0

    def _board_image(self) -> pygame.Surface:
        self.kb_surf.fill((0, 0, 0, 0))
        self.kb.draw(self.kb_surf)
        br = self.kb.rect.clip(self.kb_surf.get_rect())
        return self.kb_surf.subsurface(br).copy()

    def _redesign(self) -> None:
        old_img = self._board_image()
        old = self.kb.rect.copy()
        self.layout = layout_of(self.app.save)
        self.kb.set_design(design_from_save(self.app.save, self.layout))
        self._apply_preview()
        new = self.kb.rect
        self._pool = None
        if old.size != new.size:
            self.sx.value = old.w / max(1, new.w)
            self.sy.value = old.h / max(1, new.h)
            self.sx.velocity = self.sy.velocity = 0.0
            self.morph = ("fade", old_img, Tween(0, 1, 0.28, "out_quad"))
        else:
            self.morph = ("wipe", old_img, Tween(0, 1, 0.42, "in_out_cubic"))
            self.kb_bump(0.965)
        th = self.kb.design.theme
        cols = [_hexrgb(th.alpha[0]), _hexrgb(th.mod[0]), _hexrgb(th.accent[0])]
        br = new.move(KB_AREA.topleft)
        for _ in range(3):
            x = self.rng.uniform(br.x + 30, br.right - 30)
            self.fx.burst((x, br.y + 8), 3, "cap", colors=cols, speed=(160, 380), angle=(-120, -60),
                          size=(12, 18), life=(0.5, 0.9), gravity=1300)
        self.app.fx.pulse(0.25)

    def kb_bump(self, amount: float) -> None:
        self.sy.value = amount
        self.sx.value = 2.0 - amount
        self.sx.velocity = self.sy.velocity = 0.0

    def _draw_pool(self, surf, br: pygame.Rect) -> None:
        """The warm light of the bench lamp on the mat: three posterized bands (riso, no blur)."""
        key = br.size
        if self._pool is None or self._pool[0] != key:
            w, h = br.w + 260, br.h + 120
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            for k, a in ((1.0, 15), (0.82, 15), (0.64, 17)):
                rr = pygame.Rect(0, 0, int(w * k), int(h * k))
                rr.center = (w // 2, h // 2)
                pygame.draw.ellipse(s, C.TANGERINE + (0,), rr)
                tmp = pygame.Surface(rr.size, pygame.SRCALPHA)
                pygame.draw.ellipse(tmp, C.TANGERINE + (a,), tmp.get_rect())
                s.blit(tmp, rr)
            self._pool = (key, s)
        img = self._pool[1]
        surf.blit(img, img.get_rect(center=(br.centerx, br.centery + 6)))

    # ------------------------------------------------------------------ helpers
    def dial(self, row: str) -> Dial:
        d = self.dials.get(row)
        if d is None:
            d = self.dials[row] = Dial()
        return d

    def row_rect(self, i: int) -> pygame.Rect:
        # five rows at full height; with six (the custom look tab) they tighten to still fit
        h, gap = (ROW_H, ROW_GAP) if len(self.rows()) <= 5 else (37, 4)
        return pygame.Rect(ROWS_RECT.x + 10, ROWS_RECT.y + 9 + i * (h + gap), ROWS_RECT.w - 20, h)

    def dial_rect(self, i: int) -> pygame.Rect:
        r = self.row_rect(i)
        return pygame.Rect(r.right - 326, r.y + 5, 318, r.h - 10)

    def set_tab(self, i: int) -> None:
        old = self.tab
        i %= len(self.TABS)
        if i == old:
            return
        self.tab = i
        self.tabs.index = i
        self.focus = 0
        d = 1 if (i - old) % len(self.TABS) == 1 else -1
        for n, sp in enumerate(self.row_in):
            sp.value = d * (70 + 34 * n)
            sp.velocity = 0.0
        self.flip = Tween(0, 1, 0.34, "in_out_quad")
        self._apply_preview()
        if self.TABS[i] == "run" or self.TABS[old] == "run":
            self.kb_bump(0.975)

    def open_list(self) -> None:
        from . import switches
        app = self.app
        app.save.write()
        app.audio.play("confirm")
        app.goto(switches.SwitchListScene(app, back=lambda a: WorkshopScene(a, "sound", 0)), "keys",
                 origin=self.dial_rect(0).center)

    def back(self) -> None:
        from . import go_menu
        app = self.app
        app.save.write()
        app.audio.play("back")
        go_menu(app, "kb", "ink")

    def activate(self, row: str) -> None:
        """Enter on a row: the switch list, or flip a yes/no."""
        if row == "sound":
            self.open_list()
        elif row in ("kb_game", "game_sound", "sound_stereo"):
            self.change(row, 1)

    def press_char(self, ch: str) -> None:
        """A typed character: tape + a stamped letter rising off its key."""
        self.typed = (self.typed + ch)[-80:]
        self.typed_age = 0.0
        code = code_for(ch, self.layout) if ch.strip() else "Space"
        r = self.kb.key_rect(code)
        if r is not None and ch.strip():
            c = r.move(KB_AREA.topleft).midtop
            self.fx.burst(c, 1, "letter", letters=ch.upper(), colors=[C.CREAM], speed=(30, 60), angle=(-100, -80),
                          gravity=-260, life=(0.45, 0.6), size=(20, 24), spin=(-60, 60), drag=2.0)

    # ------------------------------------------------------------------ lifecycle
    def enter(self) -> None:
        apply_sound(self.app)

    def leave(self) -> None:
        self.kb.release_all()

    # ------------------------------------------------------------------ input
    def on_key(self, key, mods):
        rows = self.rows()
        self.focus = min(self.focus, len(rows) - 1)
        if key == "ESC":
            self.back()
            return
        if key in ("TAB", "BTAB"):
            i = self.tabs.handle_key(key)
            if i is not None:
                self.tabs.index = self.tab
                self.set_tab(i)
            return
        if key in ("UP", "DOWN"):
            self.focus = (self.focus + (-1 if key == "UP" else 1)) % len(rows)
            self.app.audio.play("select")
            return
        if key in ("LEFT", "RIGHT"):
            self.change(rows[self.focus], -1 if key == "LEFT" else 1)
            return
        if key == "ENTER":
            row = rows[self.focus]
            if row in ("sound", "kb_game", "game_sound", "sound_stereo"):
                self.activate(row)
                return
            self.press_char("⏎")
        elif key == "BACKSPACE":
            self.typed = self.typed[:-1]
            self.typed_age = 0.0
        elif key == "CTRL_W":
            self.typed = self.typed.rstrip().rpartition(" ")[0] + (" " if " " in self.typed.strip() else "")
            self.typed_age = 0.0

    def on_text(self, ch):
        self.press_char(ch)

    def on_key_event(self, kind, code):
        if kind == "down":
            self.kb.press(code)
            if code not in NAV_CODES:
                self.app.audio.keys.down(code)
                self.stem.value = max(self.stem.value, 0.7)
                self.stem.target = 1.0
                self.held_stem += 1
        else:
            self.kb.release(code)
            if code not in NAV_CODES:
                self.held_stem = max(0, self.held_stem - 1)
                if not self.held_stem:
                    self.stem.target = 0.0

    def on_mouse(self, kind, pos, button):
        i = self.tabs.handle_mouse(kind, pos, button)
        if i is not None:
            self.tabs.index = self.tab
            self.set_tab(i)
            return
        rows = self.rows()
        hit = None
        for n in range(len(rows)):
            if self.row_rect(n).collidepoint(pos):
                hit = n
                break
        if kind == "move":
            if hit is not None and hit != self.focus:
                self.focus = hit
                self.app.audio.play("select", 0.5)
            return
        if kind == "wheel":
            if hit is not None:
                self.focus = hit
                self.change(rows[hit], -1 if button > 0 else 1)
            return
        if kind == "down" and button == 1:
            if hit is not None:
                self.focus = hit
                left, well, right = dial_rects(self.dial_rect(hit))
                row = rows[hit]
                if left.collidepoint(pos):
                    self.change(row, -1)
                elif right.collidepoint(pos):
                    self.change(row, 1)
                elif well.collidepoint(pos):
                    if row == "sound":
                        self.open_list()
                    else:
                        self.change(row, 1)
                return
            if self.tab_id == "sound" and self._list_button().collidepoint(pos):
                self.open_list()
                return
            local = (pos[0] - KB_AREA.x, pos[1] - KB_AREA.y)
            code = self.kb.code_at(local)
            if code:
                self.kb.press(code)
                self.app.audio.keys.down(code)
                self.stem.value, self.stem.target = 0.8, 1.0
                self._mouse_key = code
        elif kind == "down" and button == 3:
            self.back()
        elif kind == "up" and self._mouse_key:
            self.kb.release(self._mouse_key)
            self.app.audio.keys.up(self._mouse_key)
            self.stem.target = 0.0
            self._mouse_key = None

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        self.tabs.update(dt)
        self.kb.update(dt)
        self.sx.update(dt)
        self.sy.update(dt)
        self.fx.update(dt)
        self.stem.update(dt)
        self.typed_age += dt
        if self.demo.update(dt):
            self.stem.value, self.stem.target = 1.0, 0.0
            self.kb.tap("KeyF")
        for d in self.dials.values():
            d.update(dt)
        rows = self.rows()
        for n, row in enumerate(rows):
            sp = self.nudge.get(row)
            if sp is None:
                sp = self.nudge[row] = Spring(0.0, 420, 22)
            sp.target = 10.0 if n == self.focus else 0.0
            sp.update(dt)
        for sp in self.row_in:
            sp.update(dt)
        if self.morph is not None:
            self.morph[2].update(dt)
            if self.morph[2].done:
                self.morph = None
        if self.flip is not None:
            self.flip.update(dt)
            if self.flip.progress >= 0.5:
                self.card_tab = self.tab
            if self.flip.done:
                self.flip = None

    def draw(self, surf):
        self._draw_header(surf)
        self._draw_mat(surf)
        self._draw_preview(surf)
        self.tabs.draw(surf)
        self._draw_rows(surf)
        self._draw_card(surf)
        self.fx.draw(surf)
        draw_hints(surf, (C.W // 2, C.H - 5), t("ws.hint"), size=19)

    # -------------------------------------------------------------- pieces
    def _draw_header(self, surf):
        r = fonts.draw(surf, t("ws.title"), (44, 16), 42, C.BRASS, "title", shadow=C.INK, shadow_offset=(0, 4))
        D.scribble_underline(surf, r.x + 2, r.right - 4, r.bottom + 2, C.TANGERINE, seed=5)
        summary = keyboard_summary(self.app)
        fs = fonts.fit_size(summary, 24, CARD_RECT.x - r.right - 50, "ui", 16)
        fonts.draw(surf, fonts.clip(summary, fs, CARD_RECT.x - r.right - 40, "ui"), (r.right + 22, r.centery + 6),
                   fs, C.SMOKE, "ui", "midleft")

    def _draw_mat(self, surf):
        m = MAT_RECT
        D.panel(surf, m, fill=C.mix(C.INK, C.LACQUER, 0.55), shadow=6, radius=12, highlight=False)
        inner = m.inflate(-16, -16)
        D.rrect(surf, C.shade(C.TANGERINE, 0.42), inner, 9, 1)
        # stitching
        for (a, b) in ((inner.topleft, inner.topright), (inner.bottomleft, inner.bottomright)):
            D.dashed_line(surf, C.shade(C.TANGERINE, 0.62), (a[0] + 12, a[1] + 5), (b[0] - 12, b[1] + 5)
                          if a[1] == inner.y else (b[0] - 12, b[1] - 6), 6, 5, 1)
        # a printed ruler along the top edge
        x0, y0 = inner.x + 24, inner.y + 10
        for n in range(0, (inner.w - 48) // 12 + 1):
            x = x0 + n * 12
            h = 9 if n % 10 == 0 else 5 if n % 5 == 0 else 3
            pygame.draw.line(surf, C.shade(C.SMOKE, 0.62), (x, y0), (x, y0 + h), 1)
            if n % 10 == 0 and n:
                fonts.draw(surf, str(n // 10), (x + 3, y0 + 2), 14, C.shade(C.SMOKE, 0.62), "ui")
        fonts.draw(surf, tg("ws.mat"), (inner.right - 14, inner.bottom - 6), 16, C.shade(C.TANGERINE, 0.62), "ui",
                   "bottomright")

    def _draw_preview(self, surf):
        kb = self.kb
        self.kb_surf.fill((0, 0, 0, 0))
        kb.draw(self.kb_surf)
        br = kb.rect.clip(self.kb_surf.get_rect())
        self._draw_pool(surf, br.move(KB_AREA.topleft))
        sx, sy = self.sx.value, self.sy.value
        anchor = (KB_AREA.x + br.centerx, KB_AREA.y + br.bottom)
        morph = self.morph
        if morph is not None and morph[0] == "wipe":
            k = morph[2].value
            old = morph[1]
            cut = int(br.w * k)
            if cut < old.get_width():
                self.kb_surf.blit(old, (br.x + cut, br.y), pygame.Rect(cut, 0, old.get_width() - cut, old.get_height()))
                x = br.x + cut
                pygame.draw.line(self.kb_surf, C.TANGERINE, (x, br.y - 4), (x, br.bottom + 2), 4)
                pygame.draw.line(self.kb_surf, C.CREAM, (x + 3, br.y - 4), (x + 3, br.bottom + 2), 1)
        scaled = abs(sx - 1) > 0.003 or abs(sy - 1) > 0.003
        if scaled:
            size = (max(1, int(br.w * sx)), max(1, int(br.h * sy)))
            img = pygame.transform.smoothscale(self.kb_surf.subsurface(br), size)
            rect = img.get_rect(midbottom=anchor)
            surf.blit(img, rect)
        else:
            rect = br.move(KB_AREA.topleft)
            surf.blit(self.kb_surf, rect, br)
        if morph is not None and morph[0] == "fade":
            a = int(255 * (1 - morph[2].value))
            if a > 4:
                old = pygame.transform.smoothscale(morph[1], rect.size) if rect.size != morph[1].get_size() \
                    else morph[1].copy()
                old.set_alpha(a)
                surf.blit(old, rect)
        if self.tab_id == "run" and not prefs(self.app).get("kb_game", True):
            st = pygame.Rect(0, 0, 230, 58)
            st.center = (rect.centerx, rect.centery)
            D.sticker(surf, st, fill=C.CREAM, angle=-6, text=t("ws.no_design").upper(), size=28, color=C.OXBLOOD,
                      kind="title", shadow=5)

    def _draw_rows(self, surf):
        D.panel(surf, ROWS_RECT, fill=C.LACQUER, shadow=6)
        rows = self.rows()
        old = surf.get_clip()
        surf.set_clip(ROWS_RECT.inflate(-4, -4))
        for n, row in enumerate(rows):
            r = self.row_rect(n).move(int(self.row_in[n].value), 0)
            sel = n == self.focus
            nud = self.nudge.get(row)
            nx = int(nud.value) if nud else 0
            if sel:
                stripe = r.inflate(0, 2)
                D.rrect(surf, C.PLUM, stripe, 6)
                pygame.draw.rect(surf, C.BRASS, (stripe.x, stripe.y + 6, 5, stripe.h - 12), 0, 2)
            label = self.label(row)
            maxw = self.dial_rect(n).x - r.x - 40
            fs = fonts.fit_size(label, 27, maxw, "ui", 18)
            fonts.draw_cap(surf, fonts.clip(label, fs, maxw, "ui"), r.x + 18 + nx, r.centery, fs,
                           C.BRASS if sel else C.CREAM, "ui")
            dr = self.dial_rect(n).move(int(self.row_in[n].value), 0)
            draw_dial(surf, dr, self.value(row), sel, self.dial(row), size=23)
        surf.set_clip(old)

    # -------------------------------------------------------------- the info card
    def _card_content(self, s: pygame.Surface, tab: str) -> None:
        r = s.get_rect().inflate(-10, -10)
        r.topleft = (0, 0)
        D.panel(s, r, fill=C.CREAM, shadow=6, radius=6, ticket=True)
        if tab == "look":
            self._card_look(s, r)
        elif tab == "sound":
            self._card_sound(s, r)
        else:
            self._card_run(s, r)

    def _card_look(self, s, r):
        p = prefs(self.app)
        mid = p.get("kb_model") or "custom"
        famous = KD.FAMOUS_BY_ID.get(mid)
        d = self.kb.design
        if famous:
            title, sub = famous.name, (famous.year or "")
        else:
            title = theme_name(p.get("kb_theme") or "gambit")
            sub = f"{t('ws.custom')} · {SIZE_NAMES.get(p.get('kb_size') or '75', '')}"
        art = art_surface(d.art, 8)
        text_w = r.w - 48 - (art.get_width() + 20 if art else 0)
        fs = fonts.fit_size(title.upper(), 34, text_w, "title", 18)
        fonts.draw(s, title.upper(), (r.x + 24, r.y + 20), fs, C.INK, "title")
        D.scribble_underline(s, r.x + 24, r.x + 24 + min(text_w, fonts.measure(title.upper(), fs, "title")[0]),
                             r.y + 26 + fs, C.TANGERINE, seed=len(title))
        if sub:
            fonts.draw(s, sub, (r.x + 25, r.y + 36 + fs), 24, C.shade(C.PLUM, 1.25), "ui")
        if art:
            ang = math.sin(self.age * 1.3) * 2.0
            img = pygame.transform.rotozoom(art, ang, 1.0)
            s.blit(img, img.get_rect(topright=(r.right - 22, r.y + 16)))
        # the keycap sampler: a little plate with this board's caps
        th = d.theme
        blank = bool(prefs(self.app).get("kb_blank"))
        caps = [(th.alpha, "" if blank else "A"), (th.mod, "" if blank else "⇧"),
                (th.accent, "" if blank else "⏎"), (th.space or th.mod, "␣")]
        if th.esc:
            caps.insert(0, (th.mod, th.esc))
        plate = pygame.Rect(r.x + 22, r.y + 106, 70 * len(caps) + 22, 84)
        case = _hexrgb(th.case)
        D.rrect(s, C.INK, plate.move(4, 4), 8)
        D.rrect(s, case, plate, 8)
        D.rrect(s, C.INK, plate, 8, 2)
        for n, (cl, leg) in enumerate(caps):
            cr = pygame.Rect(plate.x + 12 + n * 70, plate.y + 10, 60, 64)
            D.keycap(s, cr, _hexrgb(cl[0]), "" if leg == "␣" else leg, _hexrgb(cl[1]), depth=9,
                     size=26, kind="title" if leg.isalpha() else "ui")
        # spec lines
        y = plate.bottom + 10
        if famous:
            specs = [(t("ws.layout"), self.layout.name)]
        else:
            specs = [(t("ws.kb_art"), t("wsa." + self._art())), (t("ws.layout"), self.layout.name)]
        for lab, val in specs:
            lw = fonts.draw(s, lab + ":", (r.x + 24, y), 22, C.shade(C.PLUM, 1.3), "ui").w
            fonts.draw(s, fonts.clip(val, 22, r.w - lw - 60, "ui"), (r.x + 32 + lw, y), 22, C.INK, "ui")
            y += 23

    def _list_button(self) -> pygame.Rect:
        return pygame.Rect(CARD_RECT.x + 226, CARD_RECT.y + 196, CARD_RECT.w - 262, 50)

    def _card_sound(self, s, r):
        from .switches import KIND_COLORS, draw_switch
        p = prefs(self.app)
        info = KS.info(p.get("sound"))
        kind = (info.kind if info else "") or ""
        stage = pygame.Rect(r.x + 18, r.y + 18, 190, 226)
        D.rrect(s, C.shade(C.CREAM, 0.9), stage, 6)
        D.hatch(s, stage.inflate(-8, -8), C.shade(C.CREAM, 0.84), 7, 1)
        D.rrect(s, C.shade(C.CREAM, 0.7), stage, 6, 2)
        draw_switch(s, (stage.centerx, stage.centery + 16), 116, kind, self.stem.value, self.age,
                    user=bool(info and info.source == "user"))
        x = stage.right + 18
        w = r.right - x - 18
        name = pack_label(info)
        fs = fonts.fit_size(name.upper(), 26, w, "title", 15)
        fonts.draw(s, fonts.clip(name.upper(), fs, w, "title"), (x, r.y + 20), fs, C.INK, "title")
        tag = kind_name(info)
        tr = pygame.Rect(x, r.y + 30 + fs, fonts.measure(tag, 20, "ui")[0] + 22, 28)
        D.rrect(s, KIND_COLORS.get(kind, C.SMOKE), tr, 4)
        D.rrect(s, C.INK, tr, 4, 2)
        kc = KIND_COLORS.get(kind, C.SMOKE)
        fonts.draw_cap(s, tag, tr.centerx, tr.centery, 20, C.INK if C.luma(kc) > 0.55 else C.CREAM, "ui", "center")
        if info is not None:
            if info.source == "user":
                line = t("sd.mine")
            else:
                lic = KS.SOURCES.get(info.source, ("", ""))[0]
                by = t("sd.by", who=info.author) if info.author and info.author != info.source else ""
                line = t("sd.pack_d", source=info.source, license=lic) + by
            y = tr.bottom + 10
            for ln in fonts.wrap(line, 20, w)[:2]:
                fonts.draw(s, ln, (x, y), 20, C.shade(C.PLUM, 1.25), "ui")
                y += 21
        keys = self.app.audio.keys
        if keys.error:
            st = t("sd.error", err=t("sd.ffmpeg") if keys.error == "ffmpeg" else keys.error)
        elif not keys.ready and self.app.audio.active:
            st = t("sd.loading")
        else:
            st = ""
        if st:
            fonts.draw(s, fonts.clip(st, 18, w, "ui"), (x, r.y + 178), 18, C.OXBLOOD, "ui", "bottomleft")
        b = self._list_button().move(-CARD_RECT.x, -CARD_RECT.y)
        hot = self.rows()[min(self.focus, 3)] == "sound"
        fr = D.keycap(s, b, C.BRASS if hot else C.shade(C.CREAM, 0.9), None, depth=7, shadow=4)
        label = t("ws.open_list", n=len(KS.catalogue()))
        if ":" in label:
            key, _, rest = label.partition(":")
            kr = pygame.Rect(fr.x + 10, fr.centery - 13, fonts.measure(key, 18, "ui")[0] + 16, 26)
            D.keycap(s, kr, C.CREAM, key, C.INK, depth=4, size=18, radius=4)
            avail = fr.right - kr.right - 18
            lines = fonts.wrap(rest.strip(), 21, avail)[:2]
            for k, ln in enumerate(lines):
                cy = fr.centery + (k - (len(lines) - 1) / 2) * 19
                fonts.draw_cap(s, fonts.clip(ln, 21, avail, "ui"), kr.right + 10, cy, 21, C.INK, "ui")
        else:
            fonts.draw_cap(s, label, fr.centerx, fr.centery, 22, C.INK, "ui", "center")

    def _card_run(self, s, r):
        p = prefs(self.app)
        y = r.y + 22
        for ln in fonts.wrap(t("ws.run_d"), 26, r.w - 48)[:3]:
            fonts.draw(s, ln, (r.x + 24, y), 26, C.INK, "ui")
            y += 27
        yours = p.get("kb_game", True)
        rec = p.get("game_sound") == "keyboard"
        slots = ((t("ws.kb_game"), "kb", self.value("kb_game"), yours),
                 (t("ws.game_sound"), "speaker", t("ws.snd_keyboard_s") if rec else t("ws.snd_game"), rec))
        sw = (r.w - 48 - 16) // 2
        for n, (lab, ic, val, on) in enumerate(slots):
            cr = pygame.Rect(r.x + 24 + n * (sw + 16), y + 10, sw, 116)
            D.panel(s, cr, fill=C.BRASS if on else C.shade(C.CREAM, 0.88), shadow=4, radius=6)
            D.icon(s, ic, (cr.x + 40, cr.y + 42), 50, angle=-5 + n * 9)
            for k, ln in enumerate(fonts.wrap(lab, 19, cr.w - 96)[:2]):
                fonts.draw(s, ln, (cr.x + 76, cr.y + 16 + k * 19), 19, C.shade(C.PLUM, 1.1), "ui")
            for k, ln in enumerate(fonts.wrap(val, 24, cr.w - 24)[:2]):
                fonts.draw(s, ln, (cr.x + 14, cr.y + 72 + k * 22), 24, C.INK, "ui")
            if on:
                D.icon(s, "check", (cr.right - 20, cr.bottom - 20), 28, color=C.MINT, angle=8)
        if p.get("kb_game", True):
            fonts.draw(s, fonts.clip(tg("ws.run_switches"), 19, r.w - 48, "ui"), (r.x + 24, y + 134), 19,
                       C.shade(C.PLUM, 1.3), "ui")

    def _draw_card(self, surf):
        k = 1.0
        if self.flip is not None:
            k = abs(math.cos(math.pi * self.flip.progress))
        s = pygame.Surface((CARD_RECT.w + 10, CARD_RECT.h + 10), pygame.SRCALPHA)
        self._card_content(s, self.TABS[self.card_tab])
        draw_tape(s, TAPE_RECT.move(-CARD_RECT.x, -CARD_RECT.y), self.typed,
                  t("sd.try"), self.typed_age)
        if k < 0.999:
            w = max(1, int(s.get_width() * k))
            img = pygame.transform.smoothscale(s, (w, s.get_height()))
            surf.blit(img, (CARD_RECT.x + (s.get_width() - w) // 2, CARD_RECT.y))
        else:
            surf.blit(s, CARD_RECT.topleft)


# ====================================================================== entry points
def open_workshop(app) -> None:
    app.goto(WorkshopScene(app), "keys")


DEBUG_SCENES = {
    "workshop": lambda app: WorkshopScene(app),
    "workshop_sound": lambda app: WorkshopScene(app, "sound"),
    "workshop_run": lambda app: WorkshopScene(app, "run"),
}
