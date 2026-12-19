"""Screen-wide juice: shake, flash, riso misregistration, background energy, hit-stop.

Scenes use ``app.fx``::

    app.fx.shake(10)               # px on the logical canvas, decays in ~0.35 s
    app.fx.flash(0.5)              # white flash (0..1), or flash(0.4, C.SIGNAL)
    app.fx.aberration(6)           # RGB split in px, decays fast
    app.fx.pulse(0.6)              # the background ink speeds up / warps for a moment
    app.fx.impact(0.7)             # all of the above, scaled (0..1): a hand total landing
    app.fx.hitstop(0.06)           # freeze updates for a few frames (big hits)

Everything decays by itself. Effects respect the player's settings (shake off, low quality).
"""

from __future__ import annotations

import math
import random

from .. import config as C


class FX:
    def __init__(self):
        self.shake_amp = 0.0
        self.shake_time = 0.0
        self.shake_dur = 0.35
        self.flash_amt = 0.0
        self.flash_color = (1.0, 0.98, 0.92)
        self.flash_decay = 4.0
        self.aberr = 0.0
        self.aberr_dir = (1.0, 0.35)
        self.energy = 0.0         # transient background energy (decays)
        self.base_energy = 0.0    # a scene can set a steady level (e.g. boss = 0.4)
        self.stop = 0.0
        self.shake_scale = 1.0    # player setting: 0 disables shake
        self.enabled = True
        self._t = 0.0
        self._seed = random.random() * 100

    # ------------------------------------------------------------ impulses
    def shake(self, amount: float = 8.0, dur: float = 0.35) -> None:
        if amount * self.shake_scale > self.shake_amp:
            self.shake_amp = amount * self.shake_scale
            self.shake_dur = max(0.05, dur)
            self.shake_time = 0.0

    def flash(self, amount: float = 0.5, color: tuple = (255, 250, 235), decay: float = 4.0) -> None:
        if not self.enabled:
            amount *= 0.5
        if amount >= self.flash_amt:
            self.flash_amt = min(1.0, amount)
            self.flash_color = tuple(c / 255.0 for c in color[:3])
            self.flash_decay = decay

    def aberration(self, amount: float = 5.0) -> None:
        if amount > self.aberr:
            self.aberr = amount
            a = random.uniform(-0.6, 0.6)
            self.aberr_dir = (math.cos(a), math.sin(a) * 0.6)

    def pulse(self, amount: float = 0.5) -> None:
        self.energy = min(2.0, self.energy + amount)

    def impact(self, strength: float = 0.5) -> None:
        s = max(0.0, min(1.5, strength))
        self.shake(4 + 16 * s, 0.25 + 0.25 * s)
        self.aberration(2 + 7 * s)
        self.pulse(0.3 + 0.9 * s)
        if s > 0.8:
            self.flash(0.25 * s)

    def hitstop(self, seconds: float = 0.05) -> None:
        self.stop = max(self.stop, min(0.2, seconds))

    # ------------------------------------------------------------ per frame
    def update(self, dt: float) -> None:
        self._t += dt
        if self.shake_amp > 0:
            self.shake_time += dt
            if self.shake_time >= self.shake_dur:
                self.shake_amp = 0.0
        self.flash_amt = max(0.0, self.flash_amt - dt * self.flash_decay * max(0.25, self.flash_amt))
        self.aberr *= math.exp(-dt * 7.0)
        if self.aberr < 0.05:
            self.aberr = 0.0
        self.energy *= math.exp(-dt * 1.6)
        if self.stop > 0:
            self.stop = max(0.0, self.stop - dt)

    def consume_hitstop(self, dt: float) -> float:
        """The dt scenes should see (0 while a hit-stop lasts)."""
        return 0.0 if self.stop > 0 else dt

    @property
    def offset(self) -> tuple:
        """Current shake offset in logical px (smooth noise, decaying)."""
        if self.shake_amp <= 0:
            return (0.0, 0.0)
        k = 1.0 - self.shake_time / self.shake_dur
        a = self.shake_amp * k * k
        t = self._t * 38.0 + self._seed
        return (a * (math.sin(t * 1.13) * 0.6 + math.sin(t * 2.71 + 1.3) * 0.4),
                a * (math.sin(t * 1.37 + 2.1) * 0.6 + math.sin(t * 2.39 + 0.4) * 0.4))

    @property
    def intensity(self) -> float:
        return min(2.0, self.base_energy + self.energy)


class PaletteBlend:
    """The background's three inks, easing towards the current scene's palette."""

    def __init__(self, name: str = "menu", rate: float = 2.2):
        cols = C.SCENE_PALETTES.get(name, C.SCENE_PALETTES["menu"])
        self.cur = [list(c) for c in cols]
        self.target = [list(c) for c in cols]
        self.name = name
        self.rate = rate

    def set(self, name_or_colors, instant: bool = False) -> None:
        """A palette name from ``config.SCENE_PALETTES`` or three (r, g, b) colours."""
        if isinstance(name_or_colors, str):
            self.name = name_or_colors
            cols = C.SCENE_PALETTES.get(name_or_colors)
            if cols is None:
                return
        else:
            cols = name_or_colors
        self.target = [list(c) for c in cols]
        if instant:
            self.cur = [list(c) for c in cols]

    def update(self, dt: float) -> None:
        k = 1.0 - math.exp(-self.rate * dt)
        for a, b in zip(self.cur, self.target):
            for i in range(3):
                a[i] += (b[i] - a[i]) * k

    def floats(self) -> list:
        return [tuple(v / 255.0 for v in c) for c in self.cur]

    def ints(self) -> list:
        return [tuple(int(round(v)) for v in c) for c in self.cur]
