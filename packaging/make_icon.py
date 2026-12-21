"""Draw the app icon (the window icon's brass keycap with a knight).

    python packaging/make_icon.py              # packaging/build/icon.png (512 px, for PyInstaller)
    python packaging/make_icon.py --assets     # keycap_gambit_gui/assets/icon/: icon.png, icon.ico, icon.icns

The assets ship inside the Python package so ``keycap-gambit-gui --install-shortcut`` can give a pip/pipx
install a real app icon on every system (no Pillow needed: ICO and ICNS both just wrap PNG images).
"""

import io
import os
import struct
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402


def draw(px: int = 512) -> pygame.Surface:
    from keycap_gambit_gui import config as C
    from keycap_gambit_gui.ui import draw as D
    s = pygame.Surface((512, 512), pygame.SRCALPHA)
    D.keycap(s, pygame.Rect(24, 24, 464, 464), C.BRASS, "♞", C.INK, depth=72, size=300, radius=72, border=18)
    return s if px == 512 else pygame.transform.smoothscale(s, (px, px))


def png(surf: pygame.Surface) -> bytes:
    buf = io.BytesIO()
    pygame.image.save(surf, buf, "icon.png")
    return buf.getvalue()


def ico(big: pygame.Surface) -> bytes:
    """Windows .ico holding PNG images (fine since Windows Vista)."""
    sizes = (16, 24, 32, 48, 64, 128, 256)
    blobs = [png(pygame.transform.smoothscale(big, (n, n))) for n in sizes]
    out = struct.pack("<HHH", 0, 1, len(sizes))
    off = 6 + 16 * len(sizes)
    for n, b in zip(sizes, blobs):
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(b), off)
        off += len(b)
    return out + b"".join(blobs)


def icns(big: pygame.Surface) -> bytes:
    """macOS .icns holding PNG images (fine since OS X 10.7)."""
    kinds = ((b"icp4", 16), (b"icp5", 32), (b"icp6", 64), (b"ic07", 128), (b"ic08", 256), (b"ic09", 512))
    body = b""
    for kind, n in kinds:
        b = png(big if n == 512 else pygame.transform.smoothscale(big, (n, n)))
        body += kind + struct.pack(">I", len(b) + 8) + b
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def main(argv) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    big = draw()
    if argv[:1] == ["--assets"]:
        d = os.path.join(ROOT, "keycap_gambit_gui", "assets", "icon")
        os.makedirs(d, exist_ok=True)
        for name, data in (("icon.png", png(pygame.transform.smoothscale(big, (256, 256)))),
                           ("icon.ico", ico(big)), ("icon.icns", icns(big))):
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
            print("icon:", os.path.join(d, name), len(data), "bytes")
        return
    out = argv[0] if argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "icon.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pygame.image.save(big, out)
    print("icon:", out)


if __name__ == "__main__":
    main(sys.argv[1:])
