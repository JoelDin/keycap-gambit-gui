"""Debug gallery: KeyboardView with every model, size and theme (harness: ``--scene kbdemo``).

Keys: LEFT/RIGHT change the board, UP/DOWN the theme (custom boards), TAB the size, typing lights
keys, F2 toggles a fake run's switch colours, F3 dims.
"""

from __future__ import annotations

import pygame

from keycap_gambit import kbdesign as KD

from .. import config as C
from ..ui import draw as D
from ..ui import fonts
from ..ui.keyboard import KeyboardView, code_for, layout_of, switch_colors
from .base import Scene


class KeyboardDemo(Scene):
    palette = "workshop"
    music = "menu"
    key_sounds = True

    def __init__(self, app):
        super().__init__(app)
        self.models = KD.MODEL_IDS
        self.mi = 0
        self.theme_i = 0
        self.size_i = KD.SIZES.index("75")
        self.layout = layout_of(app.save)
        self.kb = KeyboardView(None, pygame.Rect(60, 150, 1160, 470))
        self.switches = False
        self._rebuild()

    def _prefs(self) -> dict:
        return {"kb_model": self.models[self.mi], "kb_theme": KD.THEME_IDS[self.theme_i],
                "kb_size": KD.SIZES[self.size_i]}

    def _rebuild(self) -> None:
        self.kb.set_design(KD.design_for(self._prefs(), self.layout))
        self.kb.set_colors(switch_colors({"e": "red", "a": "blue", "o": "panda", "s": "glass"}, self.layout)
                           if self.switches else {})

    def on_key(self, key, mods):
        if key in ("LEFT", "RIGHT"):
            self.mi = (self.mi + (1 if key == "RIGHT" else -1)) % len(self.models)
        elif key in ("UP", "DOWN"):
            self.theme_i = (self.theme_i + (1 if key == "DOWN" else -1)) % len(KD.THEME_IDS)
        elif key == "TAB":
            self.size_i = (self.size_i + 1) % len(KD.SIZES)
        elif key == "F2":
            self.switches = not self.switches
        elif key == "F3":
            self.kb.dim = 0.0 if self.kb.dim else 0.6
            return
        elif key == "ESC":
            from . import go_menu
            go_menu(self.app)
            return
        else:
            return
        self._rebuild()

    def on_text(self, ch):
        self.kb.set_targets([code_for(ch, self.layout)])

    def on_key_event(self, kind, code):
        (self.kb.press if kind == "down" else self.kb.release)(code)

    def update(self, dt):
        self.kb.update(dt)

    def draw(self, surf):
        d = self.kb.design
        sz = KD.SIZES[self.size_i]
        name = d.name or f"{KD.THEME_IDS[self.theme_i]} · {sz.upper() if not sz.isdigit() else sz + ' %'}"
        fonts.draw(surf, name.upper(), (60, 40), 40, C.BRASS, "title", shadow=C.INK)
        fonts.draw(surf, f"{self.mi + 1}/{len(self.models)} · u = {self.kb.unit:.1f}px · {self.layout.name}",
                   (62, 96), 24, C.SMOKE, "ui")
        self.kb.draw(surf)
        D.hint_row(surf, (C.W // 2, C.H - 20), [("←→", "model"), ("↑↓", "theme"), ("Tab", "size"),
                                                  ("F2", "switches"), ("F3", "dim")], size=20)
