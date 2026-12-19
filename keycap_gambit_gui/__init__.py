"""Keycap Gambit, desktop edition: the typing roguelike with a window, shaders and keycaps.

Importing this package makes sure the game logic package (``keycap_gambit``) can be imported
even where the ``curses`` module is missing (some Windows installs): the logic modules only use
curses for their terminal drawing helpers, which the desktop edition never calls.
"""

from . import compat as _compat

_compat.ensure_curses()

__version__ = "0.1.0"
