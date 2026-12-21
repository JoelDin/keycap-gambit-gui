## Download

| System | File |
|---|---|
| **Windows** 10/11 · **recommended** | `KeycapGambit-windows-portable.zip` → unzip → **`Instalar - Install.bat`** (desktop + Start menu + Settings › Apps), or **`Jugar - Play.bat`** to play from a USB stick. Only Python's own signed `python.exe` inside: no antivirus false positives |
| **Windows** 10/11 · single app | `KeycapGambit-windows-x64.zip` → unzip → open `KeycapGambit\KeycapGambit.exe` |
| **macOS** Apple Silicon (M1–M4) | `KeycapGambit-macos-arm64.zip` |
| **macOS** Intel | `KeycapGambit-macos-x64.zip` |
| **Linux** x64 | `KeycapGambit-linux-x64.tar.gz` → `KeycapGambit` |

No Python needed. Your progress is shared with the terminal edition.
Or play it in your browser, nothing to install: https://joeldin.github.io/keycap-gambit-gui/

**First launch**: the game is free and not signed with a paid certificate, so the system asks once.
- **Windows**: "Windows protected your PC" → **More info** → **Run anyway**. Keep the `_internal` folder
  next to the exe. If your antivirus still complains, it is a false positive common to Python games
  (the code and the build are public in this repository): allow it from *Protection history*.
- **macOS**: unzip, move to Applications, then **right-click → Open → Open**
  (or System Settings → Privacy & Security → **Open Anyway**).
- **Linux**: `tar xzf KeycapGambit-*.tar.gz` and run `./KeycapGambit` (or double-click it).
