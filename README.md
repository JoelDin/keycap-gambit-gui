<div align="center">

# ♞ Keycap Gambit — with a window

**A typing roguelike where your keyboard is the deck.**
Type hands against the clock, stack chips × mult, wire switches into your keys, buy silly gadgets and
beat eight bosses. Then go learn to type properly in the school, or just type for fun.

[![tests](https://github.com/JoelDin/keycap-gambit-gui/actions/workflows/tests.yml/badge.svg)](https://github.com/JoelDin/keycap-gambit-gui/actions/workflows/tests.yml)
![Windows · macOS · Linux](https://img.shields.io/badge/Windows%20·%20macOS%20·%20Linux-e8b04b?labelColor=130f1c)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3d7bff?labelColor=130f1c)
![MIT](https://img.shields.io/badge/license-MIT-7cf2b0?labelColor=130f1c)

[Español](README.es.md) · [Terminal edition](https://github.com/JoelDin/keycap-gambit)

<a href="docs/trailer.mp4"><img src="docs/trailer.webp" alt="Trailer: the menu, a hand typed at full speed, the score adding up, a boss, the shop, the typing course, a personal best and the keyboard workshop" width="800"></a>

<sub><a href="docs/trailer.mp4">▶ Watch the trailer in full quality (MP4, 33 s)</a></sub>

</div>

**Play it right now in your browser** (nothing to install):

<p align="center">
<a href="https://joeldin.github.io/keycap-gambit-gui/"><img src="https://img.shields.io/badge/▶%20Play%20in%20your%20browser-e8b04b?style=for-the-badge&labelColor=130f1c&logo=googlechrome&logoColor=e8b04b" alt="Play in your browser" height="44"></a>
</p>

<sub>Works in Chrome, Edge and Firefox on any computer (Safari should work too, but is untested). Your progress stays in the browser. For the full effects (OpenGL shaders) download it below.</sub>

**Or download and play** (no Python needed):

<p align="center">
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-portable.zip"><img src="https://img.shields.io/badge/Windows%20(no%20antivirus%20fuss)-e8b04b?style=for-the-badge&labelColor=130f1c" alt="Windows portable"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-x64.zip"><img src="https://img.shields.io/badge/Windows%20.exe-c9a24a?style=for-the-badge&labelColor=130f1c" alt="Windows"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-arm64.zip"><img src="https://img.shields.io/badge/macOS%20Apple%20Silicon-f4e8cc?style=for-the-badge&labelColor=130f1c" alt="macOS Apple Silicon"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-x64.zip"><img src="https://img.shields.io/badge/macOS%20Intel-8d81a0?style=for-the-badge&labelColor=130f1c" alt="macOS Intel"></a>
<a href="https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-linux-x64.tar.gz"><img src="https://img.shields.io/badge/Linux-7cf2b0?style=for-the-badge&labelColor=130f1c" alt="Linux"></a>
</p>

<sub>All versions on the <a href="https://github.com/JoelDin/keycap-gambit-gui/releases">Releases page</a>. The first time, your system asks once because the game is not signed with a paid certificate: see <a href="#download">how to open it</a>.</sub>

Or, if you have Python 3.9+ and [pipx](#with-python), from a terminal:

```bash
pipx install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

<sub>On Windows, <a href="#with-python">use this line</a>.</sub>

| ♠ Play | ✎ Learn | ≋ Type freely | ⌨ My keyboard |
|---|---|---|---|
| A roguelike: blinds, bosses, a shop, chips × mult | 22 lessons, finger by finger, with stars | Endless texts and timed tests, with records | Build it, pick from 49 real switch sounds |

## What is this?

Keycap Gambit started as a terminal game. This is the same game in a proper window: a riso-printed
backroom casino for keyboard nerds, with ink-marbling shaders, springy animations, a drawn
mechanical keyboard that lights up as you type, and real recorded switch sounds.

It is **the same game, not a remake**: it runs on the terminal edition's rules, and both share one
save file. Start a run in the terminal, continue it in the window, right in the middle of the hand
you were typing.

<table>
<tr>
<td><img src="docs/menu.jpg" alt="Home menu"></td>
<td><img src="docs/typing.jpg" alt="Typing a hand"></td>
</tr>
<tr>
<td align="center"><b>Home</b>: four things to do, each showing where you are</td>
<td align="center"><b>A hand</b>: your keyboard, your switches, the next key lit up</td>
</tr>
</table>

## ♠ Play: the roguelike

Each round is a **blind** with a score to beat. You get a few **hands**: every hand is a line of
words you type as fast and as clean as you can.

- Your speed and accuracy decide the **hand type** (Stumble, Streak, Sprinter, Flawless… Divine
  Typist), which gives base **chips × mult**.
- **Switches** installed on letters add chips, mult or money every time you type that letter.
  Glass ones can break.
- **Gadgets** (a rubber duck, a coffee mug, an energy drink…) bend the rules.
- Beat the blind, cash out, spend it in the **shop**, and face a **boss** at the end of every ante:
  no backspace, mirrored text, fog, shouting in capitals, a clock…
- Clear ante 8 to win, then keep going in endless mode if you dare.

Press **Esc → Save & go to menu** at any moment: *Continue run* puts you back on the same letter.

<div align="center">
<img src="docs/scoring.gif" alt="A hand being scored: the receipt prints, chips and mult count up and the total slams into the score" width="720">
</div>

<table>
<tr>
<td><img src="docs/boss.jpg" alt="Boss blind"></td>
<td><img src="docs/shop.jpg" alt="The shop"></td>
</tr>
<tr>
<td><img src="docs/scoring.jpg" alt="The score receipt"></td>
<td><img src="docs/victory.jpg" alt="Victory"></td>
</tr>
</table>

## ✎ Learn to type

A course of 22 lessons laid out like a board game: home row, top row, bottom row, then words and
real texts. Each lesson shows which finger to use on a colour-coded keyboard, and gives you up to
three stars.

## ≋ Type freely

Endless texts, timed tests or word-count tests, in Spanish, English, Portuguese, French, German,
Italian or Galician. Results show wpm, accuracy, raw speed, consistency and a little graph, and a
new personal best gets a proper fanfare.

<table>
<tr>
<td><img src="docs/learn.jpg" alt="The typing course"></td>
<td><img src="docs/free_result.jpg" alt="Test results with a personal best"></td>
</tr>
</table>

## ⌨ My keyboard

One place for your keyboard:

- **Look**: pick a famous keyboard or build your own (60 % to full size, colour themes, pixel art,
  key legends for your layout, or blank keycaps).
- **Sound**: 49 real switch recordings (linear, tactile, clicky, topre, buckling spring, typewriter…).
  Press Enter on *Switches* to browse the full list: every switch plays as you scroll, Enter keeps
  it, Esc puts the old one back.
- **In runs**: play with your keyboard and its sound, or the classic board.

Type anywhere on these screens to hear the switch and watch the key go down.

<div align="center">
<img src="docs/workshop.gif" alt="My keyboard: changing models, colours and switches, then typing" width="720">
</div>

<table>
<tr>
<td><img src="docs/workshop.jpg" alt="My keyboard"></td>
<td><img src="docs/switches.jpg" alt="The full switch list"></td>
</tr>
</table>

## Install

### Download

| System | File | How to open it the first time |
|---|---|---|
| **Windows** 10/11 · **recommended** | [`KeycapGambit-windows-portable.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-portable.zip) | Unzip and double-click **`Instalar - Install.bat`**: it adds desktop and Start-menu shortcuts and shows up in Settings → Apps (uninstall it from there). Or **`Jugar - Play.bat`** to play straight from a USB stick. The only programs inside are Python's own `python.exe`/`pythonw.exe`, signed by the Python Software Foundation, so antivirus software has nothing to complain about. If Windows warns about the .bat, right-click the .zip → Properties → **Unblock** before unzipping. To update, run the new version's installer: your progress is kept. |
| **Windows** 10/11 · single app | [`KeycapGambit-windows-x64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-windows-x64.zip) | Unzip and open `KeycapGambit\KeycapGambit.exe` (keep the `_internal` folder next to it). If you see "Windows protected your PC": **More info → Run anyway**. If your antivirus blocks it, it is a false positive: Windows Security → Protection history → **Allow**. |
| **macOS** M1–M4 | [`KeycapGambit-macos-arm64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-arm64.zip) | Unzip, drag it to Applications, then **right-click → Open → Open**. Or System Settings → Privacy & Security → **Open Anyway**. |
| **macOS** Intel | [`KeycapGambit-macos-x64.zip`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-macos-x64.zip) | The same. |
| **Linux** x64 | [`KeycapGambit-linux-x64.tar.gz`](https://github.com/JoelDin/keycap-gambit-gui/releases/latest/download/KeycapGambit-linux-x64.tar.gz) | `tar xzf KeycapGambit-linux-x64.tar.gz` and run `./KeycapGambit`. |

Everything is inside: Python, the sounds, the fonts. Your progress is shared with the
[terminal edition](https://github.com/JoelDin/keycap-gambit).

### With Python

You need **Python 3.9 or newer**. With [pipx](https://pipx.pypa.io), on macOS and Linux:

```bash
pipx install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

On **Windows**, use this line to install instead. It runs the game on Python 3.14, and downloads it if you
don't have it, because one of the libraries is not ready for Python 3.15 on Windows yet:

```powershell
pipx install --python 3.14 --fetch-python missing https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

<details>
<summary><b>I don't have pipx yet</b></summary>

| System | Commands |
|---|---|
| Windows | Install [Python](https://www.python.org/downloads/), then `py -m pip install --user pipx` and `py -m pipx ensurepath`, and open a new terminal |
| macOS | `brew install pipx` and `pipx ensurepath`, and open a new terminal |
| Fedora | `sudo dnf install pipx` |
| Debian, Ubuntu | `sudo apt install pipx` and `pipx ensurepath`, and open a new terminal |

</details>

Or with pip in a virtual environment:

```bash
python -m pip install https://github.com/JoelDin/keycap-gambit-gui/archive/refs/heads/main.zip
keycap-gambit-gui
```

With pipx, update later with `pipx upgrade keycap-gambit-gui`. With pip, run the install line again with
`--upgrade`.

**As a normal app, with its icon.** After installing, run this once:

```bash
keycap-gambit-gui --install-shortcut
```

| System | What you get |
|---|---|
| **Windows** | Shortcuts on the desktop and in the Start menu (no console window; you can pin it to the taskbar) |
| **macOS** | *Keycap Gambit* in `~/Applications` (Launchpad, Spotlight, the Dock) and an alias on the desktop |
| **Linux** | An entry in your app menu (GNOME, KDE, rofi, wofi, fuzzel…); also on the desktop if yours shows icons |

They stay up to date by themselves: after `pipx upgrade keycap-gambit-gui`, the next time the game
starts it puts the new icon, name or launcher in place. Remove them with
`keycap-gambit-gui --uninstall-shortcut` (before `pipx uninstall`).

Installing Python on **Windows** for this: get it from [python.org](https://www.python.org/downloads/)
(tick *Add python.exe to PATH*) and then install pipx as above. This route has no antivirus warnings: it runs
Python's own standard launcher, not a packaged `.exe`.

It works on **Windows, macOS and Linux**. It uses OpenGL 3.3 for the shaders. On machines without
a usable GPU (virtual machines, remote desktops, very old laptops) it notices on its own and switches
to a software renderer that looks almost the same. You can force that with `--soft`,
and switch either way at any time in **Options → Shaders (OpenGL)**.

### Options

| Flag | What it does |
|---|---|
| `--lang es\|en\|pt\|fr\|gl` | interface language (it asks on first launch) |
| `--fullscreen` / `--windowed` | start in fullscreen or in a window (F11 or Alt+Enter toggles) |
| `--soft` | software renderer, no OpenGL |
| `--mute` | start without sound |
| `--seed N` | fixed random seed for the run |

Everything else (volumes, effects quality, the CRT filter, screen shake) is in **Options**.

### Controls

| Key | |
|---|---|
| type | type the words (accents and ñ included) |
| Space | next word |
| Backspace / Ctrl+W | delete a letter / a word |
| Tab | discard the hand (before you start typing) |
| Esc | pause / back |
| arrows, Enter, mouse | menus |

## Saving

The game saves itself all the time, in the same file as the terminal edition:

| System | Save file |
|---|---|
| Linux / macOS | `~/.local/share/keycap-gambit/save.json` |
| Windows | `%APPDATA%\keycap-gambit\save.json` |

If the game ever crashes, it saves your run first and writes what happened to `gui-crash.log` in
the same folder.

## Credits

- Game, code and design: [JoelDin](https://github.com/JoelDin). MIT licence.
- Switch recordings: see the terminal edition's
  [sound credits](https://github.com/JoelDin/keycap-gambit/blob/main/keycap_gambit/sounds/CREDITS.md).
- Fonts (SIL Open Font License): [Bungee](https://github.com/djrrb/Bungee) by David Jonathan Ross,
  [Jersey 10](https://fonts.google.com/specimen/Jersey+10) by Sarah Cadigan-Fried,
  [JetBrains Mono](https://www.jetbrains.com/lp/mono/) by JetBrains.
- Built with [pygame-ce](https://pyga.me) and [ModernGL](https://github.com/moderngl/moderngl).

Made for fun, and for people who like keyboards a bit too much.

## Development

```bash
python -m pip install -e .
python -m unittest discover -s tests -t .   # headless, SDL_VIDEODRIVER=dummy
python tools/smoke.py                       # every scene, both renderers
python -m keycap_gambit_gui.shots --list    # screenshot any scene headless
python tools/trailer.py clips && python tools/trailer_edit.py clips docs   # rebuild the trailer
```
