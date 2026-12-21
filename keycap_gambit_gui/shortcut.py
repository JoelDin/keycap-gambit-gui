"""Make a pip / pipx install look like a normal app: an icon in the app menu (and on the desktop).

    keycap-gambit-gui --install-shortcut      # add them
    keycap-gambit-gui --uninstall-shortcut    # take them away

- Linux: ``~/.local/share/applications/keycap-gambit.desktop`` (GNOME, KDE, rofi, wofi, fuzzel…) and,
  on desktops that show icons there, a copy on the desktop.
- Windows: shortcuts on the desktop and in the Start menu, opening the game without a console window.
- macOS: ``~/Applications/Keycap Gambit.app`` (Launchpad, Spotlight, the Dock) and an alias on the desktop.

What was made is written down (``shortcuts.json`` next to the save). Each time the game starts it compares
that with what is installed now: after ``pipx upgrade keycap-gambit-gui`` a new icon, name or launcher is
put in place by itself. Nothing happens for players who never asked for shortcuts.
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import sysconfig
import time

from . import __version__

NAME = "Keycap Gambit"
APP_ID = "keycap-gambit"            # .desktop file name and the window's class / Wayland app id
FORMAT = 1                          # bump when the shortcuts themselves change shape
ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon")
COMMENT = "A typing roguelike with real mechanical keyboard sounds, and a typing school"
KEYWORDS = "typing;keyboard;roguelike;mechanical;mecanografía;teclado;digitação;dactylographie;"


# ------------------------------------------------------------------ helpers
def _state_path() -> str:
    from keycap_gambit.save import app_dir
    return os.path.join(app_dir(), "shortcuts.json")


def _read_state() -> dict | None:
    try:
        with open(_state_path(), encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) else None
    except (OSError, ValueError):
        return None


def _write_state(st: dict) -> None:
    p = _state_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=2)


def _icon_file(ext: str) -> str:
    return os.path.join(ICON_DIR, "icon." + ext)


def _icon_hash() -> str:
    h = hashlib.sha256()
    for ext in ("png", "ico", "icns"):
        try:
            with open(_icon_file(ext), "rb") as f:
                h.update(f.read())
        except OSError:
            pass
    return h.hexdigest()[:10]


def launcher() -> tuple:
    """(program, [args]) that starts the game in a window, with no console on Windows."""
    scripts = sysconfig.get_path("scripts")
    if sys.platform == "win32":
        exe = os.path.join(scripts, "keycap-gambit-window.exe")
        if os.path.isfile(exe):
            return exe, []
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        return (pyw if os.path.isfile(pyw) else sys.executable), ["-m", "keycap_gambit_gui"]
    exe = os.path.join(scripts, "keycap-gambit-window")
    if os.path.isfile(exe) and os.access(exe, os.X_OK):
        return exe, []
    return sys.executable, ["-m", "keycap_gambit_gui"]


def fingerprint() -> str:
    """Everything a shortcut depends on: when it changes, the shortcuts are made again."""
    prog, args = launcher()
    return f"{FORMAT}|{__version__}|{_icon_hash()}|{prog}|{' '.join(args)}"


def _quiet_run(cmd: list, **kw) -> subprocess.CompletedProcess | None:
    try:
        if sys.platform == "win32":
            kw.setdefault("creationflags", 0x08000000)          # CREATE_NO_WINDOW: no console flash
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60, **kw)
    except (OSError, subprocess.SubprocessError):
        return None


def _remove(path: str) -> None:
    # Windows may hold an icon open for a moment (Explorer reading it): try again for a few seconds
    for attempt in range(20):
        try:
            if os.path.islink(path) or os.path.isfile(path):
                os.remove(path)
            elif os.path.isdir(path):
                shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            if sys.platform != "win32" or attempt == 19:
                return
            time.sleep(0.25)


def _copy_icon(folder: str, ext: str) -> str:
    """Copy the icon under a name that changes with it, so no icon cache keeps showing an old one."""
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, f"{APP_ID}-{_icon_hash()}.{ext}")
    for old in glob.glob(os.path.join(folder, f"{APP_ID}-*.{ext}")):
        if os.path.normcase(old) != os.path.normcase(dst):
            _remove(old)
    with open(_icon_file(ext), "rb") as f:
        data = f.read()
    try:
        with open(dst, "rb") as f:
            same = f.read() == data
    except OSError:
        same = False
    if not same:                                  # the same icon is already there: leave it alone
        with open(dst, "wb") as f:
            f.write(data)
    return dst


# ------------------------------------------------------------------ Linux
def _xdg_data() -> str:
    return os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")


def _exec_quote(arg: str) -> str:
    """Quote one argument for a .desktop Exec line (freedesktop Desktop Entry spec)."""
    if arg and not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    return '"' + "".join("\\" + c if c in '"`$\\' else c for c in arg) + '"'


def _linux_desktop_dir() -> str | None:
    """The desktop folder, only on desktops that draw icons there (not tiling WMs like Hyprland)."""
    de = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    if not any(n in de for n in ("GNOME", "KDE", "XFCE", "CINNAMON", "MATE", "LXQT", "LXDE", "BUDGIE", "UNITY")):
        return None
    r = _quiet_run(["xdg-user-dir", "DESKTOP"]) if shutil.which("xdg-user-dir") else None
    d = r.stdout.strip() if r is not None and r.returncode == 0 else os.path.join(os.path.expanduser("~"), "Desktop")
    return d if d and os.path.isdir(d) and os.path.realpath(d) != os.path.realpath(os.path.expanduser("~")) else None


def _install_linux() -> list:
    data = _xdg_data()
    icon = _copy_icon(os.path.join(data, "icons"), "png")
    prog, args = launcher()
    entry = "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={NAME}",
        "GenericName=Typing game",
        f"Comment={COMMENT}",
        "Comment[es]=Un roguelike de mecanografía con sonidos reales de teclados mecánicos y una escuela",
        f"Exec={' '.join(_exec_quote(a) for a in [prog, *args])}",
        f"Icon={icon}",
        "Terminal=false",
        "Categories=Game;",
        f"Keywords={KEYWORDS}",
        f"StartupWMClass={APP_ID}",
        "StartupNotify=true",
        "",
    ])
    apps = os.path.join(data, "applications")
    os.makedirs(apps, exist_ok=True)
    made = [icon]
    path = os.path.join(apps, f"{APP_ID}.desktop")
    with open(path, "w", encoding="utf-8") as f:
        f.write(entry)
    os.chmod(path, 0o755)
    made.append(path)
    if shutil.which("update-desktop-database"):
        _quiet_run(["update-desktop-database", apps])
    desk = _linux_desktop_dir()
    if desk:
        dp = os.path.join(desk, f"{APP_ID}.desktop")
        shutil.copyfile(path, dp)
        os.chmod(dp, 0o755)
        if shutil.which("gio"):                       # GNOME: allow launching it without asking
            _quiet_run(["gio", "set", dp, "metadata::trusted", "true"])
        made.append(dp)
    return made


# ------------------------------------------------------------------ Windows
_PS = r"""
$ErrorActionPreference = 'Stop'
$sh = New-Object -ComObject WScript.Shell
foreach ($folder in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    if (-not $folder) { continue }
    $path = Join-Path $folder ($env:KG_NAME + '.lnk')
    $l = $sh.CreateShortcut($path)
    $l.TargetPath = $env:KG_TARGET
    $l.Arguments = $env:KG_ARGS
    $l.IconLocation = $env:KG_ICON + ',0'
    $l.WorkingDirectory = $env:USERPROFILE
    $l.Description = $env:KG_DESC
    $l.Save()
    Write-Output $path
}
"""


def _install_windows() -> list:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    icon = _copy_icon(os.path.join(base, APP_ID), "ico")
    prog, args = launcher()
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}   # see portable_windows.py
    env.update(KG_NAME=NAME, KG_TARGET=prog, KG_ARGS=subprocess.list2cmdline(args), KG_ICON=icon, KG_DESC=COMMENT)
    r = _quiet_run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-Command", _PS], env=env)
    if r is None or r.returncode != 0:
        raise RuntimeError("could not create the shortcuts: " + ((r.stderr or r.stdout).strip() if r else "no PowerShell"))
    links = [ln.strip() for ln in r.stdout.splitlines() if ln.strip().lower().endswith(".lnk")]
    return [icon, *links]


# ------------------------------------------------------------------ macOS
def _install_mac() -> list:
    home = os.path.expanduser("~")
    app = os.path.join(home, "Applications", NAME + ".app")
    _remove(app)
    macos = os.path.join(app, "Contents", "MacOS")
    res = os.path.join(app, "Contents", "Resources")
    os.makedirs(macos)
    os.makedirs(res)
    shutil.copyfile(_icon_file("icns"), os.path.join(res, "icon.icns"))
    prog, args = launcher()
    q = lambda a: "'" + a.replace("'", "'\\''") + "'"   # noqa: E731
    run = os.path.join(macos, APP_ID)
    with open(run, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\nexec " + " ".join(q(a) for a in [prog, *args]) + ' "$@"\n')
    os.chmod(run, 0o755)
    with open(os.path.join(app, "Contents", "Info.plist"), "wb") as f:
        plistlib.dump({
            "CFBundleName": NAME, "CFBundleDisplayName": NAME,
            "CFBundleIdentifier": "io.github.joeldin.keycapgambit.pipx",
            "CFBundleExecutable": APP_ID, "CFBundleIconFile": "icon",
            "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0",
            "CFBundleShortVersionString": __version__, "CFBundleVersion": __version__,
            "LSMinimumSystemVersion": "10.13", "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.games",
        }, f)
    os.utime(app)                                     # Finder / Launchpad pick up the new icon
    lsreg = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
             "/Support/lsregister")
    if os.path.exists(lsreg):
        _quiet_run([lsreg, "-f", app])
    made = [app]
    desk = os.path.join(home, "Desktop")
    if os.path.isdir(desk):
        alias = os.path.join(desk, NAME)
        _remove(alias)
        try:
            os.symlink(app, alias)
            made.append(alias)
        except OSError:
            pass
    return made


# ------------------------------------------------------------------ public
def supported() -> bool:
    """Not for the packaged apps (they are already apps) nor the web page."""
    return not getattr(sys, "frozen", False) and sys.platform != "emscripten"


def install() -> list:
    if not supported():
        raise RuntimeError("this copy is already an app: shortcuts are only for pip / pipx installs")
    old = _read_state()
    if sys.platform == "win32":
        made = _install_windows()
    elif sys.platform == "darwin":
        made = _install_mac()
    else:
        made = _install_linux()
    for p in (old or {}).get("paths", []):           # anything from before that is no longer made
        if p not in made:
            _remove(p)
    _write_state({"fingerprint": fingerprint(), "launcher": launcher()[0], "paths": made})
    return made


def uninstall() -> list:
    st = _read_state() or {}
    gone = []
    for p in st.get("paths", []):
        if os.path.lexists(p):
            _remove(p)
            gone.append(p)
    _remove(_state_path())
    return gone


def refresh_if_stale() -> bool:
    """At start-up: remake the shortcuts if the player has them and something changed (an upgrade)."""
    if not supported():
        return False
    st = _read_state()
    if not st or st.get("fingerprint") == fingerprint():
        return False
    if st.get("launcher") and os.path.normcase(st["launcher"]) != os.path.normcase(launcher()[0]):
        return False      # made by another copy of the game (pipx vs the portable one): not ours to change
    try:
        install()
        return True
    except Exception:
        return False


def main(action: str) -> int:
    """The --install-shortcut / --uninstall-shortcut commands."""
    try:
        if action == "install":
            for p in install():
                print("  +", p)
            print(f"{NAME}: shortcuts ready. Search for \"{NAME}\" in your apps. "
                  "They update themselves after `pipx upgrade keycap-gambit-gui`.")
        else:
            gone = uninstall()
            for p in gone:
                print("  -", p)
            print(f"{NAME}: shortcuts removed." if gone else f"{NAME}: there were no shortcuts to remove.")
        return 0
    except Exception as e:
        print(f"{NAME}: {e}", file=sys.stderr)
        return 1
