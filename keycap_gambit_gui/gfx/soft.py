"""Software renderer: no GPU needed. Same API as ``GLRenderer``.

The marbling is a cheap sine domain warp computed with numpy on a small grid, posterised into
the three inks with veins, refreshed at ~20 fps and smooth-scaled to the window. On top: the
canvas, a vignette, shake and flash (no misregistration, grain or CRT: those need shaders).
"""

from __future__ import annotations

import sys

import numpy as np
import pygame

from .. import config as C
from .base import Frame, canvas_rect


class SoftRenderer:
    kind = "soft"

    def __init__(self, size: tuple, headless: bool = False, target: pygame.Surface | None = None):
        self.headless = headless
        self.size = (max(1, int(size[0])), max(1, int(size[1])))
        self.quality = "low"
        self.target = target
        self.capture_next = False
        self.last_capture: pygame.Surface | None = None
        self._bg: pygame.Surface | None = None
        self._bg_age = 99.0
        self._vig: pygame.Surface | None = None
        self._flash = None
        self._grid = None
        self._scaled_key = None
        self._scaled = None
        self._cover_scaled = None
        self._half = None
        self.last_ms = 0.0
        # In a web page (WebAssembly, no SIMD) every full-screen alpha blend costs ~8 ms. There the
        # game draws straight onto the screen over the background (vignette baked into it): see begin().
        self.direct = sys.platform == "emscripten" and not headless
        self._alloc()

    # ------------------------------------------------------------ resources
    def _alloc(self) -> None:
        w, h = self.size
        gw = 200
        gh = max(16, int(round(gw * h / max(1, w))))
        xs = np.linspace(-1.0, 1.0, gw, dtype=np.float32) * (w / max(1, h)) * 1.6
        ys = np.linspace(-1.0, 1.0, gh, dtype=np.float32) * 1.6
        self._grid = np.meshgrid(xs, ys, indexing="ij")         # (gw, gh) like surfarray
        self._bayer = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
                                dtype=np.float32) / 16.0 - 0.47)
        self._bayer = np.tile(self._bayer, (gw // 4 + 1, gh // 4 + 1))[:gw, :gh]
        self._vig = self._make_vignette(w, h)
        self._flash = pygame.Surface((w, h))
        self._bg = None
        self._bg_age = 99.0
        if self.headless and (self.target is None or self.target.get_size() != (w, h)):
            self.target = pygame.Surface((w, h))

    @staticmethod
    def _make_vignette(w: int, h: int) -> pygame.Surface:
        sw, sh = 160, max(9, int(160 * h / max(1, w)))
        x = np.linspace(-1, 1, sw)[:, None]
        y = np.linspace(-1, 1, sh)[None, :] * 0.85
        d = np.sqrt(x * x * 0.25 + y * y * 0.25) * 1.18
        a = np.clip((d - 0.32) / (0.86 - 0.32), 0, 1)
        a = a * a * (3 - 2 * a) * 0.85 * 255
        small = pygame.Surface((sw, sh), pygame.SRCALPHA)
        small.fill(C.shade(C.INK, 0.6) + (255,))
        pygame.surfarray.pixels_alpha(small)[:] = a.astype(np.uint8)
        return pygame.transform.smoothscale(small, (w, h))

    def resize(self, w: int, h: int) -> None:
        size = (max(1, int(w)), max(1, int(h)))
        if size != self.size:
            self.size = size
            self._alloc()

    def set_quality(self, quality: str) -> None:
        self.quality = quality

    @property
    def canvas(self) -> pygame.Rect:
        return canvas_rect(*self.size)

    # ------------------------------------------------------------ background
    def _marble(self, frame: Frame) -> pygame.Surface:
        X, Y = self._grid
        t = frame.phase * 0.22
        wx = X + 0.55 * np.sin(1.7 * Y + t * 0.9) + 0.28 * np.sin(3.1 * X - t * 0.6)
        wy = Y + 0.55 * np.sin(1.3 * X - t * 0.7) + 0.28 * np.sin(2.7 * Y + t * 0.5)
        wx2 = wx + 0.35 * np.sin(2.3 * wy + t * 0.4)
        wy2 = wy + 0.35 * np.sin(2.1 * wx - t * 0.35)
        f = 0.5 + 0.27 * np.sin(1.9 * wx2 + 1.1 * wy2) + 0.23 * np.sin(1.4 * wy2 - 2.3 * wx2 + 1.7)
        v = np.clip((f - 0.18) / 0.64, 0, 1)
        c0, c1, c2 = (np.array(c, dtype=np.float32) * 255 for c in frame.palette)
        mid = c0 + (c1 - c0) * 0.72
        acc = mid + (c2 - mid) * 0.7
        d = self._bayer * 0.1
        vd = v + d
        band1 = vd > 0.46
        ribbon = np.abs(v - 0.8) < 0.035
        out = np.empty(v.shape + (3,), dtype=np.float32)
        out[:] = c0
        out[band1] = mid
        out[ribbon] = acc
        x = f * 11.0
        vein = np.abs((x - np.floor(x)) - 0.5) > 0.43
        vein &= ~ribbon
        vc_dark = c0
        vc_light = mid + (c2 - mid) * 0.3
        sel = vein & band1
        out[sel] = out[sel] * 0.55 + vc_dark * 0.45
        sel = vein & ~band1 & (v > 0.12)
        out[sel] = out[sel] * 0.62 + vc_light * 0.38
        small = pygame.surfarray.make_surface(np.clip(out, 0, 255).astype(np.uint8))
        # smooth at half size, then a cheap nearest 2x: avoids a full-window smoothscale spike
        w, h = self.size
        half = (max(1, w // 2), max(1, h // 2))
        if self._half is None or self._half.get_size() != half:
            self._half = pygame.Surface(half)
        pygame.transform.smoothscale(small, half, self._half)
        if self._bg is None or self._bg.get_size() != self.size:
            self._bg = pygame.Surface(self.size)
        pygame.transform.scale(self._half, self.size, self._bg)
        if self.direct:
            self._bg.blit(self._vig, (0, 0))       # once per background refresh, not every frame
        return self._bg

    # ------------------------------------------------------------ frame
    def _refresh_bg(self, frame: Frame, dt: float) -> None:
        self._bg_age += dt
        if self._bg is None or self._bg_age >= (0.05 if self.quality == "high" else 0.1):
            self._bg = self._marble(frame)
            self._bg_age = 0.0

    def begin(self, frame: Frame, dt: float = 1 / 60) -> pygame.Surface:
        """Direct mode only: the screen with the background already on it, to draw the frame into."""
        screen = pygame.display.get_surface()
        if screen.get_size() != self.size:
            self.resize(*screen.get_size())
        self._refresh_bg(frame, dt)
        screen.blit(self._bg, (0, 0))
        return screen

    def present(self, ui: pygame.Surface, frame: Frame, flip: bool = True, dt: float = 1 / 60,
                sync: bool = False, cover=None) -> None:
        """``cover``: optional (surface, bounds) drawn over everything, ``bounds`` being the
        surface's place in canvas coordinates (a transition reaching past the canvas)."""
        screen = self.target if self.headless else pygame.display.get_surface()
        if screen is None:
            return
        if self.direct and ui is screen:          # drawn in place by begin() + the scenes
            self._finish(screen, frame, flip)
            return
        if screen.get_size() != self.size:
            self.resize(*screen.get_size())
        self._refresh_bg(frame, dt)
        screen.blit(self._bg, (0, 0))
        cr = self.canvas
        scale = cr.width / C.W
        sx, sy = frame.shake
        pos = (int(cr.x + sx * scale), int(cr.y + sy * scale))
        if cr.size == C.SIZE:
            screen.blit(ui, pos)
        else:
            if self._scaled is None or self._scaled.get_size() != cr.size:
                self._scaled = pygame.Surface(cr.size, pygame.SRCALPHA)
            if scale >= 1.5 and abs(scale - round(scale)) < 0.02:
                pygame.transform.scale(ui, cr.size, self._scaled)
            else:
                pygame.transform.smoothscale(ui, cr.size, self._scaled)
            screen.blit(self._scaled, pos)
        if cover is not None:
            surf, b = cover
            size = (max(1, round(b.width * scale)), max(1, round(b.height * scale)))
            if size != surf.get_size():
                if self._cover_scaled is None or self._cover_scaled.get_size() != size:
                    self._cover_scaled = pygame.Surface(size, pygame.SRCALPHA)
                pygame.transform.smoothscale(surf, size, self._cover_scaled)
                surf = self._cover_scaled
            screen.blit(surf, (pos[0] + round(b.x * scale), pos[1] + round(b.y * scale)))
        if frame.vignette > 0:
            screen.blit(self._vig, (0, 0))
        if frame.flash > 0.01:
            self._flash.fill(tuple(int(c * 255) for c in frame.flash_color))
            self._flash.set_alpha(int(255 * min(1.0, frame.flash)))
            screen.blit(self._flash, (0, 0))
        if self.capture_next:
            self.capture_next = False
            self.last_capture = screen.copy()
        if flip and not self.headless:
            pygame.display.flip()

    def _finish(self, screen: pygame.Surface, frame: Frame, flip: bool) -> None:
        sx, sy = frame.shake
        if sx or sy:                               # screen shake: a cheap in-place shift of the frame
            screen.scroll(int(round(sx)), int(round(sy)))
        if frame.flash > 0.01:
            self._flash.fill(tuple(int(c * 255) for c in frame.flash_color))
            self._flash.set_alpha(int(255 * min(1.0, frame.flash)))
            screen.blit(self._flash, (0, 0))
        if self.capture_next:
            self.capture_next = False
            self.last_capture = screen.copy()
        if flip:
            pygame.display.flip()

    def snapshot(self) -> pygame.Surface:
        if self.headless and self.target is not None:
            return self.target.copy()
        return self.last_capture or pygame.Surface(self.size)

    def close(self) -> None:
        pass

    @property
    def description(self) -> str:
        return "software"


def open_window(size: tuple, title: str) -> SoftRenderer:
    # in a web page the canvas stays 1280x720 and the page scales it (RESIZABLE would follow the tab)
    pygame.display.set_mode(size, 0 if sys.platform == "emscripten" else pygame.RESIZABLE)
    pygame.display.set_caption(title)
    return SoftRenderer(pygame.display.get_surface().get_size(), headless=False)


def open_headless(size: tuple) -> SoftRenderer:
    return SoftRenderer(size, headless=True)
