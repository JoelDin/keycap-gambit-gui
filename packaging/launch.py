"""PyInstaller entry script for the downloadable builds (the same as ``keycap-gambit-gui``)."""

import sys

from keycap_gambit_gui.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
