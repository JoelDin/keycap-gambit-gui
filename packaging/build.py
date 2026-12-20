"""Build the downloadable game for this OS with PyInstaller and pack it for a GitHub release.

    python packaging/build.py            ->  packaging/dist/KeycapGambit-<os>-<arch>.<ext>

Windows: one KeycapGambit.exe. macOS: KeycapGambit.app in a zip. Linux: one KeycapGambit binary in a
.tar.gz (keeps the executable bit). Needs: pip install . pyinstaller pillow
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(HERE, "build")
DIST = os.path.join(HERE, "dist")
NAME = "KeycapGambit"


def version() -> str:
    sys.path.insert(0, ROOT)
    from keycap_gambit_gui import __version__
    return __version__


def target() -> tuple:
    osname = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    arch = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(arch, arch)
    return osname, arch


def pyinstaller(osname: str) -> str:
    icon = os.path.join(BUILD, "icon.png")
    subprocess.run([sys.executable, os.path.join(HERE, "make_icon.py"), icon], check=True)
    args = [
        sys.executable, "-m", "PyInstaller", os.path.join(HERE, "launch.py"),
        "--name", NAME, "--noconfirm", "--clean", "--windowed",
        "--distpath", os.path.join(BUILD, "out"), "--workpath", os.path.join(BUILD, "work"),
        "--specpath", BUILD, "--icon", icon, "--paths", ROOT,
        # the games' own files: recordings, word lists, fonts, and every scene module
        "--collect-data", "keycap_gambit", "--collect-data", "keycap_gambit_gui",
        "--collect-submodules", "keycap_gambit", "--collect-submodules", "keycap_gambit_gui",
        # moderngl picks its OpenGL context backend at runtime
        "--collect-submodules", "glcontext", "--hidden-import", "moderngl",
        "--exclude-module", "tkinter", "--exclude-module", "unittest", "--exclude-module", "pydoc",
    ]
    if osname == "macos":
        args += ["--osx-bundle-identifier", "io.github.joeldin.keycapgambit"]
    else:
        args += ["--onefile"]
    subprocess.run(args, check=True, cwd=ROOT)
    out = os.path.join(BUILD, "out")
    if osname == "macos":
        return os.path.join(out, NAME + ".app")
    return os.path.join(out, NAME + (".exe" if osname == "windows" else ""))


def pack(built: str, osname: str, arch: str, ver: str) -> str:
    os.makedirs(DIST, exist_ok=True)
    stem = f"{NAME}-{osname}-{arch}"           # no version: README links to releases/latest/download/<file>
    if osname == "windows":
        dest = os.path.join(DIST, stem + ".zip")
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(built, NAME + ".exe")
    elif osname == "macos":
        dest = os.path.join(DIST, stem + ".zip")
        if os.path.exists(dest):
            os.remove(dest)
        # ditto keeps the bundle's symlinks and signature intact (zipfile would break them)
        subprocess.run(["ditto", "-c", "-k", "--keepParent", built, dest], check=True)
    else:
        dest = os.path.join(DIST, stem + ".tar.gz")
        with tarfile.open(dest, "w:gz") as tar:
            info = tar.gettarinfo(built, arcname=f"{stem}/{NAME}")
            info.mode = 0o755
            with open(built, "rb") as f:
                tar.addfile(info, f)
    return dest


def main() -> int:
    osname, arch = target()
    ver = version()
    shutil.rmtree(os.path.join(BUILD, "out"), ignore_errors=True)
    built = pyinstaller(osname)
    dest = pack(built, osname, arch, ver)
    print(f"built {dest} ({os.path.getsize(dest) / 1e6:.1f} MB)")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"asset={dest}\nbinary={built}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
