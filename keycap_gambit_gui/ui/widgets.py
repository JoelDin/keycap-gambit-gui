"""Keycap-style widgets. Each one draws itself and turns input into actions.

Forward events from your scene and read what comes back::

    self.menu = Menu([("play", "Jugar"), ("quit", "Salir")], (80, 200), width=360, audio=app.audio)

    def on_key(self, key, mods):
        act = self.menu.handle_key(key)          # "UP"/"DOWN" move, "ENTER" -> item id
        if act: self.open(act)
    def on_text(self, ch):
        act = self.menu.handle_text(ch)          # " " activates
    def on_mouse(self, kind, pos, button):
        act = self.menu.handle_mouse(kind, pos, button)   # hover selects, click activates
    def update(self, dt): self.menu.update(dt)
    def draw(self, surf): self.menu.draw(surf)

Widgets: Button, Menu (vertical), Row (horizontal), Slider, Toggle, Tabs, ScrollList, Tooltip.
Pass ``audio=app.audio`` to get the select / confirm clicks for free.
"""

from __future__ import annotations

import pygame

from .. import config as C
from . import draw as D
from . import fonts
from .tween import Spring, clamp


def _r(rect):
    return rect if isinstance(rect, pygame.Rect) else pygame.Rect(rect)


class _Sounds:
    def __init__(self, audio):
        self.audio = audio

    def sound(self, name: str, gain: float = 1.0) -> None:
        if self.audio is not None:
            self.audio.play(name, gain)


# ===================================================================== Button
class Button(_Sounds):
    """One keycap button. ``selected`` = keyboard focus, ``hovered`` = mouse over it.

    Selected/hovered caps lift a little and turn ``hot_face`` (brass); clicking pushes them down.
    ``handle_mouse`` returns ``action`` (or the label) on release over the button.
    """

    def __init__(self, rect, label: str = "", action=None, *, icon: str | None = None, face=C.CREAM,
                 hot_face=C.BRASS, legend_color=None, sub: str | None = None, size: int | None = None,
                 kind: str = "ui", align: str = "center", shadow: int = 5, depth: int = 7,
                 enabled: bool = True, audio=None, radius: int = 6):
        super().__init__(audio)
        self.rect = _r(rect)
        self.label, self.action, self.icon, self.sub = label, action if action is not None else label, icon, sub
        self.face, self.hot_face, self.legend_color = face, hot_face, legend_color
        self.size, self.kind, self.align, self.shadow, self.depth, self.radius = size, kind, align, shadow, depth, radius
        self.enabled = enabled
        self.selected = False
        self.hovered = False
        self._down = False
        self.press = Spring(0.0, 700, 26)
        self.lift = Spring(0.0, 420, 20)

    def hit(self, pos) -> bool:
        return self.rect.collidepoint(pos)

    def click(self) -> object:
        """Animate a press (keyboard activation) and return the action."""
        self.press.value = 1.0
        self.press.velocity = 0.0
        return self.action

    def handle_mouse(self, kind, pos, button=1):
        if not self.enabled:
            return None
        inside = self.hit(pos)
        if kind == "move":
            self.hovered = inside
        elif kind == "down" and inside and button == 1:
            self._down = True
            self.press.target = 1.0
        elif kind == "up" and button == 1:
            was = self._down
            self._down = False
            self.press.target = 0.0
            if was and inside:
                self.sound("confirm")
                return self.action
        return None

    def update(self, dt: float) -> None:
        hot = (self.selected or self.hovered) and self.enabled
        self.lift.target = 1.0 if hot else 0.0
        if not self._down:
            self.press.target = 0.0
        self.lift.update(dt)
        self.press.update(dt)

    def draw(self, surf, offset=(0, 0)) -> pygame.Rect:
        hot = (self.selected or self.hovered) and self.enabled
        face = self.hot_face if hot else self.face
        if not self.enabled:
            face = C.mix(self.face, C.SMOKE, 0.55)
        r = self.rect.move(offset[0], offset[1] - int(round(3 * self.lift.value)))
        return D.keycap(surf, r, face, self.label, self.legend_color, depth=self.depth, press=self.press.value,
                        shadow=self.shadow + int(round(2 * self.lift.value)), size=self.size, kind=self.kind,
                        icon_name=self.icon, align=self.align, sub=self.sub, radius=self.radius)


# ===================================================================== Menu
class Menu(_Sounds):
    """A vertical list of keycap buttons with keyboard and mouse.

    ``items``: list of ``(id, label)`` or ``(id, label, dict(icon=..., sub=..., face=...))``.
    ``handle_key`` -> id on ENTER; ``handle_text(" ")`` -> id; ``handle_mouse`` -> id on click.
    ``index`` is the selection; ``changed`` is True on the frame it moved.
    """

    axis = "y"

    def __init__(self, items, pos, width: int = 320, item_h: int = 56, gap: int = 14, *, audio=None,
                 size: int | None = None, kind: str = "ui", align: str = "left", face=C.CREAM, hot_face=C.BRASS,
                 index: int = 0, nudge: int = 10, wrap: bool = True):
        super().__init__(audio)
        self.pos = pos
        self.width, self.item_h, self.gap = width, item_h, gap
        self.size, self.kind, self.align, self.face, self.hot_face = size, kind, align, face, hot_face
        self.nudge = nudge
        self.wrap = wrap
        self.focused = True
        self.changed = False
        self.buttons: list = []
        self.ids: list = []
        self.set_items(items)
        self.index = max(0, min(index, len(self.ids) - 1))
        self._nudges = [Spring(0.0, 380, 22) for _ in self.ids]

    def set_items(self, items) -> None:
        self.buttons, self.ids = [], []
        x, y = self.pos
        cx = x
        for n, it in enumerate(items):
            iid, label = it[0], it[1]
            opts = it[2] if len(it) > 2 else {}
            if self.axis == "y":
                rect = pygame.Rect(x, y + n * (self.item_h + self.gap), self.width, self.item_h)
            else:                                    # opts["w"]: this item's own width
                w = int(opts.get("w", self.width))
                rect = pygame.Rect(cx, y, w, self.item_h)
                cx += w + self.gap
            b = Button(rect, label, iid, icon=opts.get("icon"), sub=opts.get("sub"), face=opts.get("face", self.face),
                       hot_face=opts.get("hot_face", self.hot_face), size=opts.get("size", self.size),
                       kind=self.kind, align=opts.get("align", self.align), enabled=opts.get("enabled", True),
                       legend_color=opts.get("legend_color"))
            self.buttons.append(b)
            self.ids.append(iid)
        self._nudges = [Spring(0.0, 380, 22) for _ in self.ids]
        self.index = min(getattr(self, "index", 0), max(0, len(self.ids) - 1))

    @property
    def selected(self):
        return self.ids[self.index] if self.ids else None

    def select(self, item_id) -> None:
        if item_id in self.ids:
            self.index = self.ids.index(item_id)

    def move(self, d: int) -> None:
        if not self.ids:
            return
        n = len(self.ids)
        i = self.index
        for _ in range(n):
            i = (i + d) % n if self.wrap else max(0, min(n - 1, i + d))
            if self.buttons[i].enabled:
                break
        if i != self.index:
            self.index = i
            self.changed = True
            self.sound("select")

    def activate(self):
        if not self.ids or not self.buttons[self.index].enabled:
            self.sound("error")
            return None
        self.sound("confirm")
        return self.buttons[self.index].click()

    def handle_key(self, key: str):
        prev, nxt = ("UP", "DOWN") if self.axis == "y" else ("LEFT", "RIGHT")
        if key == prev:
            self.move(-1)
        elif key == nxt:
            self.move(1)
        elif key == "ENTER":
            return self.activate()
        return None

    def handle_text(self, ch: str):
        if ch == " ":
            return self.activate()
        return None

    def handle_mouse(self, kind, pos, button=1):
        for n, b in enumerate(self.buttons):
            if kind == "move" and b.hit(pos) and b.enabled and n != self.index:
                self.index = n
                self.changed = True
                self.sound("select", 0.6)
            act = b.handle_mouse(kind, pos, button)
            if act is not None:
                self.index = n
                self.sound("confirm")
                return act
        return None

    def update(self, dt: float) -> None:
        for n, b in enumerate(self.buttons):
            b.selected = self.focused and n == self.index
            b.hovered = False          # in a menu the selection is the only highlight
            self._nudges[n].target = self.nudge if (self.focused and n == self.index) else 0.0
            self._nudges[n].update(dt)
            b.update(dt)
        self.changed = False

    def draw(self, surf) -> None:
        for n, b in enumerate(self.buttons):
            off = (self._nudges[n].value, 0) if self.axis == "y" else (0, 0)
            b.draw(surf, off)

    def rect_of(self, item_id) -> pygame.Rect | None:
        if item_id in self.ids:
            return self.buttons[self.ids.index(item_id)].rect
        return None


class Row(Menu):
    """A horizontal Menu (LEFT / RIGHT). ``width`` is each item's width (or per item: ``{"w": px}``)."""

    axis = "x"

    def __init__(self, items, pos, width: int = 160, item_h: int = 46, gap: int = 12, **kw):
        kw.setdefault("align", "center")
        kw.setdefault("nudge", 0)
        super().__init__(items, pos, width, item_h, gap, **kw)


# ===================================================================== Slider
class Slider(_Sounds):
    """A fader: label on the left, a groove with a keycap knob. ``value`` in 0..1, ``steps`` notches."""

    def __init__(self, rect, label: str, value: float = 0.5, steps: int = 10, *, audio=None,
                 fmt=lambda v: f"{int(round(v * 100))}%"):
        super().__init__(audio)
        self.rect = _r(rect)
        self.label, self.steps, self.fmt = label, steps, fmt
        self.value = clamp(value)
        self.selected = False
        self._drag = False
        self.knob = Spring(self.value, 500, 28)

    @property
    def groove(self) -> pygame.Rect:
        r = self.rect
        return pygame.Rect(r.x + int(r.w * 0.45), r.centery - 5, int(r.w * 0.42), 10)

    def set(self, v: float) -> bool:
        v = clamp(round(v * self.steps) / self.steps)
        if abs(v - self.value) > 1e-6:
            self.value = v
            self.sound("select")
            return True
        return False

    def handle_key(self, key: str):
        if key in ("LEFT", "RIGHT"):
            if self.set(self.value + (1 if key == "RIGHT" else -1) / self.steps):
                return self.value
        return None

    def handle_mouse(self, kind, pos, button=1):
        g = self.groove.inflate(24, 30)
        if kind == "down" and button == 1 and g.collidepoint(pos):
            self._drag = True
        if kind == "up":
            self._drag = False
        if self._drag and kind in ("down", "move"):
            gr = self.groove
            if self.set((pos[0] - gr.x) / max(1, gr.w)):
                return self.value
        return None

    def update(self, dt):
        self.knob.target = self.value
        self.knob.update(dt)

    def draw(self, surf) -> None:
        r = self.rect
        col = C.BRASS if self.selected else C.CREAM
        fonts.draw(surf, self.label, (r.x + 14, r.centery), 28, col, "ui", "midleft")
        g = self.groove
        D.rrect(surf, C.INK, g.inflate(6, 6), 6)
        fill = pygame.Rect(g.x, g.y, int(g.w * self.knob.value), g.h)
        if fill.w > 0:
            D.rrect(surf, C.BRASS if self.selected else C.SMOKE, fill, 4)
        for i in range(self.steps + 1):
            x = g.x + g.w * i // self.steps
            pygame.draw.line(surf, C.shade(C.SMOKE, 0.7), (x, g.bottom + 7), (x, g.bottom + 10), 2)
        kx = g.x + int(g.w * self.knob.value)
        D.keycap(surf, pygame.Rect(kx - 13, g.centery - 17, 26, 32), C.BRASS if self.selected else C.CREAM,
                 depth=6, shadow=3, radius=5)
        fonts.draw(surf, self.fmt(self.value), (g.right + 22, r.centery), 24, col, "ui", "midleft")


# ===================================================================== Toggle
class Toggle(_Sounds):
    """On/off as a little switch: a keycap that stays pushed in with a mint LED when on."""

    def __init__(self, rect, label: str, value: bool = False, *, audio=None, on_text: str = "", off_text: str = ""):
        super().__init__(audio)
        self.rect = _r(rect)
        self.label, self.value = label, bool(value)
        self.on_text, self.off_text = on_text, off_text
        self.selected = False
        self.press = Spring(1.0 if value else 0.0, 600, 24)

    def flip(self) -> bool:
        self.value = not self.value
        self.sound("install" if self.value else "back", 0.8)
        return self.value

    def handle_key(self, key: str):
        if key in ("ENTER", "LEFT", "RIGHT"):
            return ("toggle", self.flip())
        return None

    def handle_text(self, ch: str):
        if ch == " ":
            return ("toggle", self.flip())
        return None

    def handle_mouse(self, kind, pos, button=1):
        if kind == "up" and button == 1 and self.rect.collidepoint(pos):
            return ("toggle", self.flip())
        return None

    def update(self, dt):
        self.press.target = 0.85 if self.value else 0.0
        self.press.update(dt)

    def draw(self, surf) -> None:
        r = self.rect
        col = C.BRASS if self.selected else C.CREAM
        fonts.draw(surf, self.label, (r.x + 14, r.centery), 28, col, "ui", "midleft")
        cap = pygame.Rect(r.right - 120, r.centery - 20, 56, 40)
        D.keycap(surf, cap, C.BRASS if self.selected else C.CREAM, depth=8, press=self.press.value, shadow=3)
        led = (cap.right + 18, cap.centery)
        pygame.draw.circle(surf, C.INK, led, 9)
        pygame.draw.circle(surf, C.MINT if self.value else C.shade(C.SMOKE, 0.45), led, 6)
        if self.value:
            pygame.draw.circle(surf, C.shade(C.MINT, 1.3), (led[0] - 2, led[1] - 2), 2)
        txt = self.on_text if self.value else self.off_text
        if txt:
            fonts.draw(surf, txt, (cap.x - 14, r.centery), 22, C.SMOKE, "ui", "midright")


# ===================================================================== Tabs
class Tabs(_Sounds):
    """Keycap tabs sitting on top of a panel. LEFT/RIGHT (or TAB) switch; returns the new index."""

    def __init__(self, labels, pos, width: int = 180, height: int = 46, gap: int = 8, *, audio=None,
                 index: int = 0, keys=("LEFT", "RIGHT")):
        super().__init__(audio)
        self.labels = list(labels)
        self.pos, self.width, self.height, self.gap = pos, width, height, gap
        self.index = index
        self.keys = keys
        self.lifts = [Spring(1.0 if i == index else 0.0, 420, 22) for i in range(len(self.labels))]

    def rect(self, i: int) -> pygame.Rect:
        return pygame.Rect(self.pos[0] + i * (self.width + self.gap), self.pos[1], self.width, self.height)

    def go(self, i: int):
        i %= len(self.labels)
        if i != self.index:
            self.index = i
            self.sound("select")
            return i
        return None

    def handle_key(self, key: str):
        if key == self.keys[0] or key == "BTAB":
            return self.go(self.index - 1)
        if key == self.keys[1] or key == "TAB":
            return self.go(self.index + 1)
        return None

    def handle_mouse(self, kind, pos, button=1):
        if kind == "down" and button == 1:
            for i in range(len(self.labels)):
                if self.rect(i).collidepoint(pos):
                    return self.go(i)
        return None

    def update(self, dt):
        for i, s in enumerate(self.lifts):
            s.target = 1.0 if i == self.index else 0.0
            s.update(dt)

    def draw(self, surf) -> None:
        for i, label in enumerate(self.labels):
            r = self.rect(i)
            k = self.lifts[i].value
            rr = r.move(0, int(8 * (1 - k)))
            face = C.mix(C.PLUM, C.BRASS, k)
            lc = C.INK if k > 0.5 else C.CREAM
            D.keycap(surf, rr, face, label, lc, depth=7, shadow=4, size=26)


# ===================================================================== ScrollList
class ScrollList(_Sounds):
    """A scrolling list of rows drawn by you: ``draw_row(surf, rect, index, selected)``.

    Keys: UP/DOWN/PGUP/PGDN/HOME/END move; ENTER returns ("activate", index). Wheel scrolls,
    hover selects, click activates. ``index`` is the selected row.
    """

    def __init__(self, rect, count: int, row_h: int, draw_row, *, audio=None, index: int = 0, gap: int = 6):
        super().__init__(audio)
        self.rect = _r(rect)
        self.count, self.row_h, self.gap = count, row_h, gap
        self.draw_row = draw_row
        self.index = max(0, min(index, count - 1)) if count else 0
        self.scroll = Spring(0.0, 300, 26)
        self.scroll.snap(self._target_scroll())
        self._wheel = None

    @property
    def visible(self) -> int:
        return max(1, (self.rect.h + self.gap) // (self.row_h + self.gap))

    def _max_scroll(self) -> float:
        total = self.count * (self.row_h + self.gap) - self.gap
        return max(0.0, total - self.rect.h)

    def _target_scroll(self) -> float:
        step = self.row_h + self.gap
        top = self.scroll.target if hasattr(self, "scroll") else 0.0
        y = self.index * step
        if y < top:
            top = y
        elif y + self.row_h > top + self.rect.h:
            top = y + self.row_h - self.rect.h
        return max(0.0, min(self._max_scroll(), top))

    def set_count(self, count: int) -> None:
        self.count = count
        self.index = max(0, min(self.index, count - 1)) if count else 0

    def go(self, i: int) -> None:
        if not self.count:
            return
        i = max(0, min(self.count - 1, i))
        if i != self.index:
            self.index = i
            self.sound("select")
        self._wheel = None
        self.scroll.target = self._target_scroll()

    def handle_key(self, key: str):
        if key == "UP":
            self.go(self.index - 1)
        elif key == "DOWN":
            self.go(self.index + 1)
        elif key == "PGUP":
            self.go(self.index - self.visible)
        elif key == "PGDN":
            self.go(self.index + self.visible)
        elif key == "HOME":
            self.go(0)
        elif key == "END":
            self.go(self.count - 1)
        elif key == "ENTER" and self.count:
            self.sound("confirm")
            return ("activate", self.index)
        return None

    def row_at(self, pos) -> int | None:
        if not self.rect.collidepoint(pos):
            return None
        step = self.row_h + self.gap
        i = int((pos[1] - self.rect.y + self.scroll.value) // step)
        return i if 0 <= i < self.count else None

    def handle_mouse(self, kind, pos, button=1):
        if kind == "wheel" and self.rect.collidepoint(pos):
            self.scroll.target = max(0.0, min(self._max_scroll(), self.scroll.target - button * (self.row_h + self.gap)))
            return None
        i = self.row_at(pos)
        if i is None:
            return None
        if kind == "move" and i != self.index:
            self.index = i
        elif kind == "up" and button == 1:
            self.index = i
            self.sound("confirm")
            return ("activate", i)
        return None

    def update(self, dt):
        self.scroll.update(dt)

    def draw(self, surf) -> None:
        old = surf.get_clip()
        surf.set_clip(self.rect.inflate(16, 12))
        step = self.row_h + self.gap
        s = self.scroll.value
        first = max(0, int(s // step))
        for i in range(first, min(self.count, first + self.visible + 2)):
            y = self.rect.y + i * step - int(s)
            self.draw_row(surf, pygame.Rect(self.rect.x, y, self.rect.w - 14, self.row_h), i, i == self.index)
        surf.set_clip(old)
        ms = self._max_scroll()
        if ms > 0:
            bar = pygame.Rect(self.rect.right - 6, self.rect.y, 6, self.rect.h)
            D.rrect(surf, C.INK, bar, 3)
            h = max(24, int(bar.h * self.rect.h / (self.rect.h + ms)))
            y = bar.y + int((bar.h - h) * (s / ms))
            D.rrect(surf, C.BRASS, (bar.x, y, bar.w, h), 3)


# ===================================================================== Tooltip
class Tooltip:
    """A small card note that springs in next to ``anchor``. Call ``show(text, anchor)`` each frame
    it should be visible (or ``hide()``), then ``update``/``draw``."""

    def __init__(self, width: int = 300, size: int = 22):
        self.width, self.size = width, size
        self.text = ""
        self.anchor = (0, 0)
        self.k = Spring(0.0, 500, 26)

    def show(self, text: str, anchor) -> None:
        self.text, self.anchor = text, anchor
        self.k.target = 1.0

    def hide(self) -> None:
        self.k.target = 0.0

    def update(self, dt):
        self.k.update(dt)

    def draw(self, surf) -> None:
        if self.k.value < 0.02 or not self.text:
            return
        lines = fonts.wrap(self.text, self.size, self.width - 24)
        lh = fonts.line_height(self.size)
        h = lh * len(lines) + 18
        x, y = self.anchor
        x = max(8, min(C.W - self.width - 8, x + 16))
        y = max(8, min(C.H - h - 8, y + 12))
        y += int((1 - self.k.value) * 10)
        r = pygame.Rect(int(x), int(y), self.width, h)
        D.panel(surf, r, fill=C.CREAM, shadow=4, radius=4, highlight=False)
        for n, ln in enumerate(lines):
            fonts.draw(surf, ln, (r.x + 12, r.y + 9 + n * lh), self.size, C.INK, "ui")
