"""Motion: springs, tweens, easings. Nothing in this game moves linearly.

Typical use::

    self.lift = Spring(0.0, stiffness=380, damping=22)
    self.lift.target = 1.0 if hovered else 0.0      # every frame or on change
    self.lift.update(dt)
    y = base_y - 8 * self.lift.value

    self.pop = Spring(1.0); self.pop.kick(0.35)       # a number pops (1.35 -> 1)
    tw = Tween(0, 1, 0.4, ease="out_back"); tw.update(dt); tw.value

All objects are plain Python and cheap; update them from ``Scene.update(dt)``.
"""

from __future__ import annotations

import math

# ----------------------------------------------------------------- easings


def linear(t: float) -> float:
    return t


def in_quad(t: float) -> float:
    return t * t


def out_quad(t: float) -> float:
    return 1 - (1 - t) * (1 - t)


def in_out_quad(t: float) -> float:
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2


def in_cubic(t: float) -> float:
    return t * t * t


def out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def in_out_cubic(t: float) -> float:
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def out_quint(t: float) -> float:
    return 1 - (1 - t) ** 5


def in_back(t: float) -> float:
    c = 1.70158
    return (c + 1) * t * t * t - c * t * t


def out_back(t: float) -> float:
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def out_elastic(t: float) -> float:
    if t <= 0 or t >= 1:
        return max(0.0, min(1.0, t))
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi / 3)) + 1


def out_bounce(t: float) -> float:
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


EASINGS = {
    "linear": linear, "in_quad": in_quad, "out_quad": out_quad, "in_out_quad": in_out_quad,
    "in_cubic": in_cubic, "out_cubic": out_cubic, "in_out_cubic": in_out_cubic, "out_quint": out_quint,
    "in_back": in_back, "out_back": out_back, "out_elastic": out_elastic, "out_bounce": out_bounce,
}


def ease(name: str, t: float) -> float:
    """Apply easing ``name`` to ``t`` clamped to 0..1."""
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return EASINGS.get(name, linear)(t)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def approach(cur: float, target: float, rate: float, dt: float) -> float:
    """Frame-rate independent exponential smoothing (``rate`` ~ 1/seconds)."""
    return target + (cur - target) * math.exp(-rate * dt)


def wobble(t: float, seed: float = 0.0, speed: float = 1.0) -> float:
    """Smooth pseudo-random value in -1..1 (sum of sines): idle sway, hand-held jitter."""
    x = t * speed + seed * 12.9898
    return (math.sin(x * 1.31) * 0.5 + math.sin(x * 2.17 + 1.7) * 0.3 + math.sin(x * 3.73 + 4.1) * 0.2)


# ----------------------------------------------------------------- spring
class Spring:
    """Damped spring towards ``target``. ``value`` is what you draw with.

    stiffness ~ how fast (150 lazy .. 600 snappy), damping ~ how much it wobbles
    (10 bouncy .. 30 none). ``kick(v)`` adds an instant offset that springs back.
    """

    __slots__ = ("value", "target", "velocity", "stiffness", "damping")

    def __init__(self, value: float = 0.0, stiffness: float = 320.0, damping: float = 20.0,
                 target: float | None = None):
        self.value = float(value)
        self.target = float(value if target is None else target)
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def update(self, dt: float) -> float:
        # semi-implicit Euler in small steps: stable for big dt
        steps = max(1, int(dt / 0.008) + 1)
        h = dt / steps
        for _ in range(steps):
            a = (self.target - self.value) * self.stiffness - self.velocity * self.damping
            self.velocity += a * h
            self.value += self.velocity * h
        return self.value

    def kick(self, amount: float) -> None:
        """Offset the value now (e.g. 0.35 on a scale spring resting at 1 = a pop)."""
        self.value += amount

    def push(self, velocity: float) -> None:
        self.velocity += velocity

    def snap(self, value: float | None = None) -> None:
        if value is not None:
            self.target = float(value)
        self.value = self.target
        self.velocity = 0.0

    @property
    def settled(self) -> bool:
        return abs(self.value - self.target) < 1e-3 and abs(self.velocity) < 1e-2


class Spring2:
    """Two springs for a position."""

    __slots__ = ("x", "y")

    def __init__(self, x: float = 0.0, y: float = 0.0, stiffness: float = 320.0, damping: float = 20.0):
        self.x = Spring(x, stiffness, damping)
        self.y = Spring(y, stiffness, damping)

    def set_target(self, x: float, y: float) -> None:
        self.x.target, self.y.target = x, y

    def update(self, dt: float) -> tuple:
        return self.x.update(dt), self.y.update(dt)

    @property
    def value(self) -> tuple:
        return self.x.value, self.y.value


# ----------------------------------------------------------------- tween
class Tween:
    """``a`` to ``b`` over ``dur`` seconds with an easing; optional ``delay``."""

    __slots__ = ("a", "b", "dur", "ease", "t", "delay")

    def __init__(self, a: float, b: float, dur: float, ease: str = "out_cubic", delay: float = 0.0):
        self.a, self.b, self.dur, self.ease, self.delay = a, b, max(1e-6, dur), ease, delay
        self.t = 0.0

    def update(self, dt: float) -> float:
        if self.delay > 0:
            self.delay -= dt
            if self.delay < 0:
                self.t += -self.delay
                self.delay = 0.0
        else:
            self.t += dt
        return self.value

    @property
    def progress(self) -> float:
        return clamp(self.t / self.dur)

    @property
    def value(self) -> float:
        return self.a + (self.b - self.a) * ease(self.ease, self.progress)

    @property
    def done(self) -> bool:
        return self.delay <= 0 and self.t >= self.dur

    def restart(self, a: float | None = None, b: float | None = None) -> None:
        if a is not None:
            self.a = a
        if b is not None:
            self.b = b
        self.t = 0.0


class Timer:
    """Counts down; ``ready`` once ``period`` has passed (``every`` for repeating ticks)."""

    __slots__ = ("period", "left")

    def __init__(self, period: float):
        self.period = period
        self.left = period

    def every(self, dt: float) -> int:
        """How many periods elapsed this frame (0, 1, ...)."""
        self.left -= dt
        n = 0
        while self.left <= 0:
            self.left += self.period
            n += 1
        return n
