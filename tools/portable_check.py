"""Check the portable Windows folder like a player would use it (CI runs it on a real Windows).

    python tools/portable_check.py packaging/build/portable/KeycapGambit

1. From a "USB stick" (a copy somewhere else): the game starts and draws every kind of scene.
2. "Instalar - Install.bat": copied to %LOCALAPPDATA%\\Programs, shortcuts on the desktop and in the
   Start menu that start the installed copy, an entry in Settings > Apps.
3. Installing again over it (an update) works and keeps the save.
4. The Settings > Apps uninstall command removes everything but the save.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import winreg

KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\KeycapGambit"


def sh(cmd, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, **kw)
    print("+", cmd if isinstance(cmd, str) else " ".join(cmd), "->", r.returncode)
    if r.stdout.strip():
        print("   ", r.stdout.strip().replace("\n", "\n    "))
    if r.returncode != 0 and r.stderr.strip():
        print("    stderr:", r.stderr.strip()[-3000:])
    return r


def lnk(path: str) -> tuple:
    ps = ("$l = (New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); "
          "Write-Output $l.TargetPath; Write-Output $l.Arguments; Write-Output $l.IconLocation")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=dict(os.environ, LNK=path),
                         capture_output=True, text=True, check=True).stdout.splitlines()
    return out[0], out[1], out[2].rsplit(",", 1)[0]


def folders() -> list:
    ps = "[Environment]::GetFolderPath('Desktop'); [Environment]::GetFolderPath('Programs')"
    return [ln.strip() for ln in subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                                                text=True, check=True).stdout.splitlines() if ln.strip()]


def reg() -> dict | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            out, i = {}, 0
            while True:
                try:
                    n, v, _t = winreg.EnumValue(k, i)
                except OSError:
                    return out
                out[n] = v
                i += 1
    except OSError:
        return None


def main(folder: str) -> int:
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", KG_GUI_STRICT="1")
    # a save from before: nothing may touch it
    appdata = os.path.join(os.environ["APPDATA"], "keycap-gambit")
    os.makedirs(appdata, exist_ok=True)
    save = os.path.join(appdata, "save.json")
    if not os.path.exists(save):
        with open(save, "w", encoding="utf-8") as f:
            f.write('{"ui_lang": "es"}')
    # 1. from a "USB stick"
    usb = os.path.join(os.environ.get("RUNNER_TEMP", os.environ["TEMP"]), "usb", "KeycapGambit")
    shutil.rmtree(os.path.dirname(usb), ignore_errors=True)
    shutil.copytree(folder, usb)
    py, pyw = os.path.join(usb, "python", "python.exe"), os.path.join(usb, "python", "pythonw.exe")
    assert sh([py, "-m", "keycap_gambit_gui", "--version"]).returncode == 0
    assert sh([pyw, "-m", "keycap_gambit_gui", "--version"]).returncode == 0
    shot = os.path.join(os.path.dirname(usb), "shot.png")
    for scene in ("menu", "run_scoring", "run_shop", "learn", "free", "workshop"):
        if os.path.exists(shot):
            os.remove(shot)
        r = sh([py, "-m", "keycap_gambit_gui", "--shots", "--scene", scene, "--soft", "--frames", "90",
                "--out", shot], env=env)
        assert r.returncode == 0 and os.path.getsize(shot) > 0, scene
    music = os.path.join(os.path.dirname(usb), "music")
    assert sh([pyw, "-m", "keycap_gambit.synth", music]).returncode == 0      # how the game renders it
    assert os.path.getsize(os.path.join(music, "menu.raw")) > 0
    # 2. install, 3. install again over it (an update)
    for attempt in (1, 2):
        r = sh(f'cmd /c ""{os.path.join(usb, "Instalar - Install.bat")}" < nul"')
        assert r.returncode == 0 and "Done" in r.stdout, attempt
        dest = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KeycapGambit")
        ipyw = os.path.join(dest, "python", "pythonw.exe")
        assert os.path.isfile(ipyw)
        links = [os.path.join(d, "Keycap Gambit.lnk") for d in folders()]
        for p in links:
            target, args, icon = lnk(p)
            print("    shortcut", p, "->", target, args, icon)
            assert os.path.normcase(target) == os.path.normcase(ipyw), target
            assert args == "-m keycap_gambit_gui", args
            assert os.path.isfile(icon), icon
        assert sh([target, *args.split(), "--version"]).returncode == 0    # what the shortcut starts
        info = reg()
        print("    Settings > Apps:", info)
        assert info and info["DisplayName"] == "Keycap Gambit" and os.path.isfile(info["DisplayIcon"])
    with open(save, encoding="utf-8") as f:
        assert '"ui_lang"' in f.read()
    # 4. uninstall the way Settings > Apps does
    r = subprocess.run(info["UninstallString"], timeout=120)
    print("+ uninstall ->", r.returncode)
    for _ in range(60):
        if not os.path.exists(dest):
            break
        time.sleep(0.5)
    assert not os.path.exists(dest), "install folder still there"
    for p in links:
        assert not os.path.exists(p), p
    assert reg() is None, "still in Settings > Apps"
    assert os.path.exists(save), "the save was removed"
    print("PORTABLE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
