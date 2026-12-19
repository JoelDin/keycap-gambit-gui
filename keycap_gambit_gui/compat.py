"""Small portability shims (no third-party imports here)."""

from __future__ import annotations

import sys
import types


def ensure_curses() -> None:
    """Install a stand-in ``curses`` module when the real one can't be imported.

    ``keycap_gambit.ui`` (imported by ``kbdesign``) reads curses constants at import time.
    On Windows without ``windows-curses`` that import would fail, so we register a module whose
    attributes are all ``0`` / no-op callables. The desktop edition never draws with curses.
    """
    if "curses" in sys.modules:
        return
    try:
        import curses  # noqa: F401
        return
    except ImportError:
        pass

    class _Error(Exception):
        pass

    stub = types.ModuleType("curses")
    stub.error = _Error

    def _getattr(name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        if name.isupper() or name.startswith(("A_", "COLOR_", "KEY_", "ACS_")):
            return 0

        def _noop(*_a, **_k):
            return 0
        return _noop

    stub.__getattr__ = _getattr          # PEP 562: module-level __getattr__
    sys.modules["curses"] = stub
