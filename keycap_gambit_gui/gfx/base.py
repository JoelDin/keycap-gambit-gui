"""What both renderers share: the per-frame state they receive and canvas placement."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pygame

from .. import config as C


@dataclass
class Frame:
    """Everything the renderer needs besides the UI canvas (built by the App every frame)."""
    time: float = 0.0
    phase: float = 0.0                 # marbling phase (accumulated by the App: never jumps)
    palette: list = field(default_factory=lambda: [tuple(v / 255 for v in c) for c in C.SCENE_PALETTES["menu"]])
    energy: float = 0.0
    shake: tuple = (0.0, 0.0)          # logical px
    flash: float = 0.0
    flash_color: tuple = (1.0, 1.0, 1.0)
    aberr: float = 0.0                 # px
    aberr_dir: tuple = (1.0, 0.3)
    crt: bool = False
    quality: str = "high"              # "high" | "low"
    grain: float = 1.0
    vignette: float = 0.55


def canvas_rect(win_w: int, win_h: int) -> pygame.Rect:
    """Where the 1280x720 canvas lands in a window (scaled to fit, centred)."""
    s = min(win_w / C.W, win_h / C.H)
    w, h = max(1, int(round(C.W * s))), max(1, int(round(C.H * s)))
    return pygame.Rect((win_w - w) // 2, (win_h - h) // 2, w, h)


def make_paper(size: int = 256, seed: int = 11) -> np.ndarray:
    """Tiling paper texture, RGBA uint8: R tooth (soft blotches), G fibres, B film noise."""
    rng = np.random.default_rng(seed)

    def blur(a, k, axis=None):
        out = a.copy()
        axes = (0, 1) if axis is None else (axis,)
        for ax in axes:
            acc = np.zeros_like(out)
            for d in range(-k, k + 1):
                acc += np.roll(out, d, axis=ax)
            out = acc / (2 * k + 1)
        return out

    def norm(a):
        a = a - a.min()
        return a / max(1e-6, a.max())

    tooth = norm(blur(rng.random((size, size)), 3) + 0.5 * blur(rng.random((size, size)), 1))
    fib = rng.random((size, size))
    fib = norm(blur(blur(fib, 3, axis=1), 2, axis=0))
    fib = np.clip((fib - 0.5) * 2.2 + 0.5, 0, 1)
    film = rng.random((size, size))
    rgba = np.stack([tooth, fib, film, np.ones_like(film)], axis=-1)
    return (rgba * 255).astype(np.uint8)


def surface_is_bgra(surf: pygame.Surface) -> bool:
    return surf.get_masks()[0] == 0x00FF0000
