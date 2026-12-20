"""Renderers. Both expose the same API:

    r.present(ui_surface, frame)   # compose background + 1280x720 canvas + post, then flip
    r.resize(w, h); r.set_quality("high" | "low"); r.canvas -> Rect of the canvas in the window
    r.snapshot() -> Surface        # headless: the last frame; windows: set r.capture_next first
    r.kind -> "gl" | "soft"; r.headless; r.description; r.close()

``create(...)`` picks OpenGL when it works and silently falls back to software otherwise.
"""

from __future__ import annotations

import os
import sys

import pygame

from .base import Frame, canvas_rect  # noqa: F401
from .fx import FX, PaletteBlend  # noqa: F401

LAST_ERROR: list = []


def _log(msg: str) -> None:
    LAST_ERROR.append(msg)
    if os.environ.get("KG_GUI_DEBUG"):
        print("[gfx]", msg, file=sys.stderr)


def create(size: tuple, *, headless: bool = False, prefer: str = "auto", title: str = "Keycap Gambit", icon=None):
    """Open a renderer. ``prefer``: "auto" (GL, else soft), "gl" (same) or "soft"."""
    from . import soft
    if prefer != "soft":
        try:
            from . import gl
            if headless:
                return gl.open_headless(size)
            return gl.open_window(size, title)
        except Exception as e:  # any GL trouble: old GPU, VM, missing driver, shader compiler
            _log(f"OpenGL unavailable, using software: {type(e).__name__}: {e}")
            if not headless:
                try:
                    pygame.display.quit()
                    pygame.display.init()
                    if icon is not None:
                        pygame.display.set_icon(icon)
                except pygame.error:
                    pass
    if headless:
        if pygame.display.get_surface() is None:
            try:
                pygame.display.set_mode((1, 1))     # convert_alpha() needs a display mode
            except pygame.error:
                pass
        return soft.open_headless(size)
    r = soft.open_window(size, title)
    if icon is not None:
        try:
            pygame.display.set_icon(icon)
        except pygame.error:
            pass
    return r
