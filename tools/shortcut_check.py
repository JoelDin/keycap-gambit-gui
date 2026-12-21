"""Check the app shortcuts on this machine for real (CI runs it on Windows, macOS and Linux).

    python tools/shortcut_check.py

Installs them, checks every file, starts the game through the shortcut (``--version``), fakes an
upgrade (the next start must remake them) and removes them again.
"""

from __future__ import annotations

import json
import os
import plistlib
import shlex
import subprocess
import sys

from keycap_gambit_gui import shortcut


def target_of(made: list) -> list:
    """The command a shortcut runs, read back from what was written."""
    if sys.platform == "win32":
        lnk = next(p for p in made if p.endswith(".lnk"))
        ps = ("$l = (New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); "
              "Write-Output $l.TargetPath; Write-Output $l.Arguments; Write-Output $l.IconLocation")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=dict(os.environ, LNK=lnk),
                             capture_output=True, text=True, check=True).stdout.splitlines()
        print("  shortcut ->", out)
        icon = out[2].rsplit(",", 1)[0]
        assert os.path.isfile(icon), icon
        return [out[0], *(out[1].split() if out[1].strip() else [])]
    if sys.platform == "darwin":
        app = next(p for p in made if p.endswith(".app"))
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            info = plistlib.load(f)
        assert os.path.isfile(os.path.join(app, "Contents", "Resources", info["CFBundleIconFile"] + ".icns"))
        return [os.path.join(app, "Contents", "MacOS", info["CFBundleExecutable"])]
    desktop = next(p for p in made if p.endswith(".desktop"))
    with open(desktop, encoding="utf-8") as f:
        entry = dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)
    assert os.path.isfile(entry["Icon"]), entry["Icon"]
    return shlex.split(entry["Exec"])


def main() -> int:
    made = shortcut.install()
    for p in made:
        print("  +", p)
        assert os.path.lexists(p), p
    assert len(made) >= 2, made
    cmd = target_of(made) + ["--version"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    print("  started through the shortcut:", cmd, "->", r.returncode, (r.stdout + r.stderr).strip())
    assert r.returncode == 0, r
    assert not shortcut.refresh_if_stale(), "fresh shortcuts were remade"
    with open(shortcut._state_path(), encoding="utf-8") as f:
        st = json.load(f)
    st["fingerprint"] = "an older version"
    with open(shortcut._state_path(), "w", encoding="utf-8") as f:
        json.dump(st, f)
    assert shortcut.refresh_if_stale(), "an upgrade did not remake the shortcuts"
    for p in made:
        assert os.path.lexists(p), ("missing after the upgrade", p)
    gone = shortcut.uninstall()
    for p in made:
        assert not os.path.lexists(p), ("still there", p)
    print(f"SHORTCUTS OK ({len(gone)} removed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
