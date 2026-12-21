"""The portable Windows copy: Python's own signed ``python.exe`` + the game, in a folder (or a USB stick).

The zip (``KeycapGambit-windows-portable.zip``, made by ``packaging/portable_windows.py``) holds::

    KeycapGambit/
        Jugar - Play.bat              play from where it is (a USB stick), nothing installed
        Instalar - Install.bat        install for this user: runs ``--install-portable``
        python/                       the official embeddable Python + the game in python/lib

``--install-portable`` copies the folder to ``%LOCALAPPDATA%\\Programs\\KeycapGambit``, adds the desktop and
Start-menu shortcuts (they open ``pythonw.exe``: Python's signed launcher, no console, nothing for an
antivirus to guess about) and registers the game in Settings > Apps, whose Uninstall button runs
``--uninstall-portable``. No administrator rights needed; the save is never touched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

from . import __version__

NAME = "Keycap Gambit"
FOLDER = "KeycapGambit"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\KeycapGambit"
PUBLISHER = "JoelDin"
URL = "https://github.com/JoelDin/keycap-gambit-gui"


def portable_root() -> str | None:
    """The portable folder this copy runs from (the one holding python/), or None if this is not one."""
    py = os.path.dirname(os.path.abspath(sys.executable))
    root = os.path.dirname(py)
    if os.path.basename(py).lower() == "python" and os.path.isfile(os.path.join(py, "pythonw.exe")) \
            and any(f.endswith("._pth") for f in os.listdir(py)):
        return root
    return None


def install_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "Programs", FOLDER)


def _size_kb(folder: str) -> int:
    total = 0
    for dirpath, _dirs, files in os.walk(folder):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total // 1024


def _register(dest: str) -> None:
    import winreg
    pyw = os.path.join(dest, "python", "pythonw.exe")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
        for name, value in (
            ("DisplayName", NAME), ("DisplayVersion", __version__), ("Publisher", PUBLISHER),
            ("URLInfoAbout", URL), ("InstallLocation", dest),
            ("DisplayIcon", os.path.join(dest, "python", "lib", "keycap_gambit_gui", "assets", "icon", "icon.ico")),
            ("UninstallString", f'"{pyw}" -m keycap_gambit_gui --uninstall-portable'),
            ("QuietUninstallString", f'"{pyw}" -m keycap_gambit_gui --uninstall-portable'),
        ):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        for name, value in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", _size_kb(dest))):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)


def _unregister() -> None:
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KEY)
    except OSError:
        pass


def _copy(src: str, dest: str) -> None:
    """Replace ``dest`` with ``src``; a copy that is open (the game running) stops it with a clear message."""
    if os.path.isdir(dest):
        old = dest + ".old"
        shutil.rmtree(old, ignore_errors=True)
        try:
            os.rename(dest, old)                   # fails at once if a file inside is in use
        except OSError as e:
            raise RuntimeError("close Keycap Gambit first (it is running from the installed copy) / "
                               "cierra Keycap Gambit primero") from e
        shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__"))


def install() -> int:
    if sys.platform != "win32":
        print("The portable installer is for Windows.", file=sys.stderr)
        return 1
    src = portable_root()
    if src is None:
        print("Run this from the portable folder (Instalar - Install.bat).", file=sys.stderr)
        return 1
    dest = install_dir()
    same = os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dest))
    print(f"{NAME} {__version__}")
    if not same:
        print(f"  copying to / copiando a: {dest}")
        _copy(src, dest)
    # the shortcuts are made by the installed copy, so they point at its pythonw.exe
    r = subprocess.run([os.path.join(dest, "python", "python.exe"), "-m", "keycap_gambit_gui", "--install-shortcut"],
                       capture_output=True, text=True)
    print(r.stdout.rstrip())
    if r.returncode != 0:
        print(r.stderr.rstrip(), file=sys.stderr)
        return r.returncode
    _register(dest)
    print("  + Settings > Apps / Configuración > Aplicaciones")
    print()
    print("Done! Open it from the desktop or the Start menu. / ¡Listo! Ábrelo desde el escritorio o el menú Inicio.")
    print("Your progress is kept when you install a newer version over it. / Tu progreso se conserva al actualizar.")
    return 0


def uninstall() -> int:
    if sys.platform != "win32":
        return 1
    from . import shortcut
    dest = install_dir()
    gone = shortcut.uninstall()
    _unregister()
    here = os.path.normcase(os.path.abspath(portable_root() or ""))
    if here == os.path.normcase(os.path.abspath(dest)):
        # this very Python runs from the folder: a detached cmd deletes it once we have exited
        flags = 0x00000008 | 0x00000200 | 0x08000000      # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
        subprocess.Popen(f'cmd /c ping -n 4 127.0.0.1 >nul & rmdir /s /q "{dest}"',
                         creationflags=flags, close_fds=True, cwd=os.path.dirname(dest))
    else:
        shutil.rmtree(dest, ignore_errors=True)
    for p in gone:
        print("  -", p)
    print(f"{NAME} uninstalled (your progress is kept). / {NAME} desinstalado (tu progreso se conserva).")
    time.sleep(0.2)
    return 0
