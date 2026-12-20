"""Entry point: ``python -m keycap_gambit_gui`` or the ``keycap-gambit-gui`` command."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__


def parse_args(argv=None) -> argparse.Namespace:
    from .i18n import UI_LANGS
    p = argparse.ArgumentParser(prog="keycap-gambit-gui",
                                description="Keycap Gambit with a window: a typing roguelike with shaders, "
                                            "a typing school and a keyboard workshop.")
    p.add_argument("--lang", choices=UI_LANGS, help="interface language")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--fullscreen", dest="fullscreen", action="store_const", const=True, default=None,
                   help="start in fullscreen")
    g.add_argument("--windowed", dest="fullscreen", action="store_const", const=False, help="start in a window")
    p.add_argument("--soft", action="store_true", help="software renderer (no OpenGL shaders)")
    p.add_argument("--mute", action="store_true", help="start without sound")
    p.add_argument("--unlock-all", action="store_true", help="unlock every keyboard")
    p.add_argument("--seed", type=int, help="fixed random seed for the run")
    p.add_argument("--version", action="version", version=f"keycap-gambit-gui {__version__}")
    p.add_argument("--debug-scene", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def _platform_setup() -> None:
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    if sys.platform == "win32":
        try:                                   # crisp (not bitmap-stretched) window on HiDPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--render-music-cache"]:       # packaged build: the music renderer child process
        from keycap_gambit import synth
        synth.render_all(argv[1] if len(argv) > 1 else synth.cache_dir())
        return 0
    if argv[:1] == ["--shots"]:                    # packaged build self-test: the headless screenshot harness
        from . import shots
        return shots.main(argv[1:])
    for name in ("stdout", "stderr"):             # a windowed build (no console) has no streams at all
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))
    _platform_setup()
    args = parse_args(argv)
    from .app import App
    app = App(args)
    return app.main_loop()


if __name__ == "__main__":
    sys.exit(main())
