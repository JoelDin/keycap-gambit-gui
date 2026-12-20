"""Draw the app icon (the window icon's brass keycap with a knight) at 512 px: packaging/build/icon.png."""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402


def main(out: str) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    from keycap_gambit_gui import config as C
    from keycap_gambit_gui.ui import draw as D
    s = pygame.Surface((512, 512), pygame.SRCALPHA)
    D.keycap(s, pygame.Rect(24, 24, 464, 464), C.BRASS, "♞", C.INK, depth=72, size=300, radius=72, border=18)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pygame.image.save(s, out)
    print("icon:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "build", "icon.png"))
