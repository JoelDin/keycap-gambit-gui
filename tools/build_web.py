"""Build the web version (WebAssembly, via pygbag) into build-web/keycapgambit/build/web.

    python tools/build_web.py            # then serve build-web/keycapgambit/build/web with any web server

It copies both game packages and web/main.py into one folder, pre-renders the music (the browser
is too slow to synthesise it) and runs pygbag. Needs: pip install . pygbag==0.9.3 (web/keycap.tmpl is its default page, recoloured)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build-web")
APP = os.path.join(OUT, "keycapgambit")


def main() -> int:
    sys.path.insert(0, ROOT)
    import keycap_gambit
    import keycap_gambit_gui
    shutil.rmtree(APP, ignore_errors=True)
    os.makedirs(APP)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for pkg in (keycap_gambit, keycap_gambit_gui):
        src = os.path.dirname(pkg.__file__)
        shutil.copytree(src, os.path.join(APP, os.path.basename(src)), ignore=ignore)
    shutil.copy(os.path.join(ROOT, "web", "main.py"), os.path.join(APP, "main.py"))
    # pure-Python standard modules that pygbag's trimmed CPython leaves out
    import wave
    for mod in (wave,):
        shutil.copy(mod.__file__, os.path.join(APP, os.path.basename(mod.__file__)))
    # the music, rendered here once (synth.cache_dir() with XDG_CACHE_HOME = <app>/cache)
    from keycap_gambit import synth
    music = os.path.join(APP, "cache", "keycap-gambit", f"music-v{synth.SYNTH_VERSION}")
    synth.render_all(music)
    print("music:", sorted(os.listdir(music)))
    cmd = [sys.executable, "-m", "pygbag", "--build", "--app_name", "keycap-gambit",
           "--title", "Keycap Gambit", "--package", "io.github.joeldin.keycapgambit",
           "--template", os.path.join(ROOT, "web", "keycap.tmpl"), APP]   # pygbag's page, in our colours
    subprocess.run(cmd, check=True, cwd=OUT)
    web = os.path.join(APP, "build", "web")
    print("built:", web, sorted(os.listdir(web)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
