"""Build KeycapGambit-windows-portable.zip: the official embeddable Python + the game, no PyInstaller.

    python packaging/portable_windows.py          # on Windows x64, with the same Python version to embed

Why: antivirus heuristics flag PyInstaller executables of unknown games. Here the only programs are
Python's own ``python.exe`` / ``pythonw.exe``, signed by the Python Software Foundation (checked below),
started by two small .bat files. ``Instalar - Install.bat`` installs it like a normal app (desktop and
Start-menu shortcuts, Settings > Apps); ``Jugar - Play.bat`` plays it straight from a USB stick.
"""

from __future__ import annotations

import glob
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "dist")
APP = os.path.join(HERE, "build", "portable", "KeycapGambit")
ASSET = os.path.join(OUT, "KeycapGambit-windows-portable.zip")

PLAY = r"""@echo off
rem Keycap Gambit: play from this folder (a USB stick too). Nothing is installed.
start "" "%~dp0python\pythonw.exe" -m keycap_gambit_gui %*
"""

INSTALL = r"""@echo off
chcp 65001 >nul
rem Keycap Gambit: install it for this user like a normal app (no administrator needed).
"%~dp0python\python.exe" -m keycap_gambit_gui --install-portable
echo.
pause
"""

README = """Keycap Gambit {version} - Windows (portable)
=============================================

ESPAÑOL
  Instalar.......  doble clic en "Instalar - Install.bat". Crea los accesos directos en el escritorio
                   y en el menú Inicio, y aparece en Configuración > Aplicaciones (desde ahí se
                   desinstala). No hace falta ser administrador.
  Sin instalar...  doble clic en "Jugar - Play.bat" (por ejemplo, desde un pen USB).
  Actualizar.....  descarga la versión nueva y vuelve a ejecutar su "Instalar - Install.bat".
                   Tu progreso se conserva.
  Si Windows avisa al abrir el .bat: antes de descomprimir, clic derecho en el .zip >
  Propiedades > marca "Desbloquear" > Aceptar.

ENGLISH
  Install........  double-click "Instalar - Install.bat". It adds desktop and Start-menu shortcuts
                   and shows up in Settings > Apps (uninstall it from there). No admin rights needed.
  No install.....  double-click "Jugar - Play.bat" (from a USB stick, for example).
  Update.........  download the new version and run its "Instalar - Install.bat" again.
                   Your progress is kept.
  If Windows warns about the .bat: before unzipping, right-click the .zip > Properties >
  tick "Unblock" > OK.

The only programs inside are Python's own python.exe / pythonw.exe, signed by the Python Software
Foundation. Source code: https://github.com/JoelDin/keycap-gambit-gui
"""


def run(cmd: list) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def signer(path: str) -> str:
    ps = f"(Get-AuthenticodeSignature -LiteralPath '{path}') | ForEach-Object {{ $_.Status.ToString() + '|' + $_.SignerCertificate.Subject }}"
    # Windows PowerShell started from PowerShell 7 (the CI shell) inherits its PSModulePath and then
    # cannot load its own Security module: start it with its default module path
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        sys.exit(f"Get-AuthenticodeSignature failed: {r.stderr.strip()}")
    return r.stdout.strip()


def main() -> None:
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        sys.exit("build the portable zip on Windows x64")
    version = platform.python_version()
    shutil.rmtree(os.path.dirname(APP), ignore_errors=True)
    py = os.path.join(APP, "python")
    os.makedirs(py)
    # 1. the official embeddable Python, the same version as this one (the wheels must match it)
    url = f"https://www.python.org/ftp/python/{version}/python-{version}-embed-amd64.zip"
    embed = os.path.join(HERE, "build", "embed.zip")
    print("download", url, flush=True)
    urllib.request.urlretrieve(url, embed)
    with zipfile.ZipFile(embed) as z:
        z.extractall(py)
    for exe in ("python.exe", "pythonw.exe"):
        s = signer(os.path.join(py, exe))
        print(exe, "signature:", s)
        if not s.startswith("Valid|") or "Python Software Foundation" not in s:
            sys.exit(f"{exe} is not signed by the Python Software Foundation: {s}")
    # 2. the game and its libraries into python/lib, on the embedded interpreter's path
    lib = os.path.join(py, "lib")
    run([sys.executable, "-m", "pip", "install", "--no-compile", "--target", lib, ROOT])
    for d in glob.glob(os.path.join(lib, "bin")) + glob.glob(os.path.join(lib, "*", "__pycache__")):
        shutil.rmtree(d, ignore_errors=True)
    pth = glob.glob(os.path.join(py, "python*._pth"))[0]
    with open(pth, encoding="utf-8") as f:
        lines = [ln.rstrip("\n") for ln in f]
    lines = [ln for ln in lines if ln.strip() not in ("#import site", "import site")] + ["lib", "import site"]
    with open(pth, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    # 3. the launchers and the read-me
    sys.path.insert(0, lib)
    from keycap_gambit_gui import __version__
    for name, text in (("Jugar - Play.bat", PLAY), ("Instalar - Install.bat", INSTALL),
                       ("LEEME - README.txt", README.format(version=__version__))):
        with open(os.path.join(APP, name), "w", encoding="utf-8", newline="\r\n") as f:
            f.write(text)
    # 4. zip it
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(ASSET):
        os.remove(ASSET)
    with zipfile.ZipFile(ASSET, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _dirs, files in os.walk(APP):
            for f in files:
                full = os.path.join(dirpath, f)
                z.write(full, os.path.relpath(full, os.path.dirname(APP)))
    print("portable:", ASSET, os.path.getsize(ASSET) // 1024 // 1024, "MB")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"folder={APP}\nasset={ASSET}\n")


if __name__ == "__main__":
    main()
