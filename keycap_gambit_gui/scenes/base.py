"""Scene base classes (the contract of DESIGN.md §5).

    class MyScene(Scene):
        palette = "school"          # background inks, a name from config.SCENE_PALETTES
        music = "menu"              # synth track; None keeps the current one; "" fades it out
        key_sounds = True           # real switch sounds on key-down while this is on top

        def on_text(self, ch): ...                  # typed character (TEXTINPUT: accents, ñ, IME)
        def on_key(self, key, mods): ...            # "ESC" "ENTER" "BACKSPACE" "TAB" "BTAB" "UP" "DOWN"
                                                    # "LEFT" "RIGHT" "PGUP" "PGDN" "HOME" "END" "DELETE"
                                                    # "CTRL_W" "CTRL_<LETTER>" "F1".."F12"; mods.ctrl/.shift/.alt
        def on_key_event(self, kind, code): ...     # physical key "down"/"up", code like "KeyA", "Space"
        def on_mouse(self, kind, pos, button): ...  # "move" | "down" | "up" | "wheel" (button = wheel dy)
        def on_focus(self, focused): ...            # window focus lost/regained (pause timed play here)
        def update(self, dt): ...
        def draw(self, surf): ...                   # 1280x720 transparent canvas

``self.app`` is the App, ``self.age`` the seconds since the scene became active.
Run scenes may define ``save_point()``: the App calls it when the window closes mid-run.
"""

from __future__ import annotations

import pygame

from .. import config as C
from ..ui import draw as D


class Scene:
    palette: str | None = "menu"
    music: str | None = "menu"
    music_scale: float = 1.0
    key_sounds: bool = False
    is_overlay = False
    covered = False      # True while an overlay is open on top of this scene/overlay (set by the App)

    def __init__(self, app):
        self.app = app
        self.age = 0.0

    # lifecycle ------------------------------------------------------
    def enter(self) -> None:
        """Became active (after the transition swapped it in, or pushed)."""

    def leave(self) -> None:
        """Was replaced or popped."""

    def resumed(self) -> None:
        """Became the top again after the overlay above it was popped."""

    # input ----------------------------------------------------------
    def on_text(self, ch: str) -> None:
        pass

    def on_key(self, key: str, mods) -> None:
        pass

    def on_key_event(self, kind: str, code: str) -> None:
        pass

    def on_mouse(self, kind: str, pos: tuple, button: int) -> None:
        pass

    def on_focus(self, focused: bool) -> None:
        """The window lost (False) or regained (True) focus, or was minimized. Held keys were
        already released (``on_key_event("up", ...)``). Timed scenes should pause here."""

    # frame ----------------------------------------------------------
    def update(self, dt: float) -> None:
        pass

    def draw(self, surf: pygame.Surface) -> None:
        pass


class Overlay(Scene):
    """A scene pushed on top of another (pause, options...). Keeps the palette and music.

    While another overlay is open on top, ``self.covered`` is True: skip drawing your panel and
    hint row then (the App still calls ``draw``; ``resumed()`` is called when it uncovers)."""

    palette = None
    music = None
    is_overlay = True
    dim = 165            # alpha of the ink veil over the scene below

    def draw_backdrop(self, surf: pygame.Surface, alpha: int | None = None) -> None:
        """Darken what is below (call first in ``draw``). Fades in with ``age``.

        Stacked over another overlay (e.g. Keyboard opened from Pause) the veil is at least 85 %
        ink, so the panel below never bleeds through."""
        a = self.dim if alpha is None else alpha
        ovs = getattr(self.app, "overlays", [])
        if self in ovs and ovs.index(self) > 0:
            a = max(a, 217)
        a = int(a * min(1.0, self.age / 0.15))
        direct = getattr(self.app, "draws_direct", False)
        if direct and self.backdrop_fresh():
            surf.blit(self._bd[0], (0, 0))             # web: the veiled frame below, cached
            if self._bd[1] != a:                       # veil changed (a sub-panel): redo it next frame
                self._bd = None
            return
        if a > 0:
            D.veil(surf, C.INK, a)
        if direct and self.age >= 0.15:
            # In a web page a full-screen veil costs ~12 ms: keep the veiled result and reuse it
            # for half a second (what is below is paused and mostly hidden anyway).
            self._bd = (surf.copy(), a, self.app.time)

    def backdrop_fresh(self) -> bool:
        """Web only: a cached veiled backdrop is usable (the App then skips drawing what is below)."""
        bd = getattr(self, "_bd", None)
        return bd is not None and not self.covered and self.app.time - bd[2] < 0.5
