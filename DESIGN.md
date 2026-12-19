# Keycap Gambit GUI — design bible

Everyone working on this folder follows this file. If something here is wrong, say so in your
report; don't silently diverge.

## 1. What we are building

A desktop GUI edition of **Keycap Gambit** (the terminal typing roguelike in the parent folder,
`../keycap_gambit`). It has the same game and the same features as the terminal version, and it
should look like a lovingly made indie game: juicy, animated, with shaders. It must feel
hand-crafted and have its own personality. It must not look AI-generated (see §3).

Same features as the terminal version (read `../keycap_gambit/app.py`, `practice.py`,
`workshop.py` to mirror behaviour exactly):

* **Home**: Continue run (if saved) · Play · Learn to type · Type freely · My keyboard, plus How to
  play · Stats · Options · Quit. Each item shows a progress line, as `MenuScreen.status` does.
* **Play (roguelike)**: keyboard select → blind select → typing hand (chips × mult scoring, hand
  types, discards, switches, gadgets, bosses) → cash out → shop → … → game over / victory /
  endless. Pause: Resume · Hand types · View keyboard · Options · **Save & go to menu** · Abandon.
  Continue run resumes *the exact hand* (see `PlayScreen.save_point/restore_hand` in
  `../keycap_gambit/app.py`).
* **Learn to type**: the course (lessons from `trainer.py`), lessons with drills, stars, results.
* **Type freely**: one setup screen with a Mode row (endless texts / timed test / word-count
  test), the typing screen with live keyboard, results with personal bests.
* **My keyboard**: tabs Look · Sound · In runs. Enter on Switches opens the full switch list
  (Enter keeps, Esc reverts, current marked ✓). Typing anywhere plays the sound and lights the
  key on the preview keyboard.
* Stats, How to play, Options (language, typing language, volumes, music in game, error sound,
  fullscreen, effects quality, CRT/print effect toggle).
* 5 UI languages like the terminal version: es, en, pt, fr, gl.

**Reuse, don't rewrite, the game logic.** Import from the `keycap_gambit` package:
`engine` (Run, Shop, TypingSession, scoring), `content`, `words`, `texts`, `trainer`,
`kbdesign` (keyboard models, sizes, themes, layouts, art), `keysound` (switch sound packs),
`synth` (sfx bank + music tracks), `save` (the SAME save file as the terminal game, so progress
and a saved run are shared between both editions), `i18n` / `i18n_practice` / `i18n_gl`
(reuse existing strings with `t()`; add only GUI-specific strings to `keycap_gambit_gui/i18n.py`).
GUI-only settings live in `save["gui"]` (a dict).
Never modify `../keycap_gambit` from this folder. If the logic package needs a change, write it
in your report.

## 2. Tech

* Python ≥ 3.9, `pygame-ce` ≥ 2.4, `moderngl` ≥ 5.8, `numpy`, and `keycap-gambit` (installed
  from git, tag v2.6.0). Nothing else at runtime.
* Must run on **Windows, macOS and Linux**. Rules:
  * Paths via `os.path` / `importlib.resources`-style `os.path.dirname(__file__)`; no shell calls.
  * OpenGL 3.3 **core** profile (macOS needs core + forward-compatible). Every shader must compile
    on GLSL `#version 330 core`. No GL extensions.
  * If OpenGL fails for any reason (old GPU, VM, Windows CI), fall back to the software renderer
    with no crash and a decent look. Both renderers expose the same API.
  * Text input via `pygame.TEXTINPUT` events (accents, ñ, dead keys, IME), control keys via
    `KEYDOWN`. Never derive characters from key codes.
  * Audio via `pygame.mixer`; if there is no audio device, the game runs silently.
* Logical canvas **1280×720**. The window is resizable; the canvas is scaled to fit and the
  background shader fills the whole window (no black bars). Mouse coords are mapped back to
  logical coords. F11 toggles fullscreen.
* 60 fps target. Budget: < 8 ms CPU per frame on a laptop. Cache rendered text
  (`ui/fonts.py`), don't re-render static things each frame.

## 3. Art direction — "El Garito" (the backroom)

A late-night backroom where mechanical-keyboard nerds gamble on how fast they type. Think
riso-printed casino flyer meets lacquered desk mat and brass hardware. **Not** Balatro's look,
even though the structure (chips × mult, blinds, shop) is similar.

**Palette (use these names, in `config.py`):**

| name | hex | use |
|---|---|---|
| ink | `#130f1c` | darkest, outlines, hard shadows |
| lacquer | `#24162e` | panels |
| plum | `#3a2045` | raised panels |
| oxblood | `#6e1f2c` | boss / danger backgrounds |
| brass | `#e8b04b` | headings, money, highlights |
| cream | `#f4e8cc` | main text, paper |
| smoke | `#8d81a0` | secondary text |
| cobalt | `#3d7bff` | chips |
| signal | `#ff4d3d` | mult, errors |
| mint | `#7cf2b0` | correct letters, success |
| teal | `#25a99a` | calm scenes (school) |
| tangerine | `#ff8a3d` | accents, streak fire |

**Backgrounds (shader):** "ink marbling": domain-warped fbm swirl that slowly flows, posterized
into a few bands and printed with an ordered-dither/halftone grain, like riso ink. Each scene sets
a palette of 3 colours and the renderer blends smoothly between palettes (menu: ink/plum/teal;
blinds: ink/lacquer/cobalt; boss: ink/oxblood/signal; shop: ink/plum/brass; school: ink/teal/mint;
workshop: ink/lacquer/tangerine).

**Post effects (GL):** paper grain, vignette, "riso misregistration" (RGB channel offset) that
pulses on impacts, screen shake, white flash, optional CRT curvature + scanlines (off by
default). Soft renderer: vignette + shake + flash only.

**Shapes:** panels are cut card-stock: 2 px ink outline, small radius (6–8 px), and a **hard
offset shadow** (ink, 6 px down-right, no blur). Buttons and cards are **keycaps**: a top face
plus a darker skirt below it (6–8 px extrusion); pressing pushes the top down. Gadgets/jokers are
keycap-cards with procedurally drawn pictograms (no emoji, no clip-art), idle sway with a phase
offset per card, lift + tilt toward the mouse on hover, and a moving sheen on rare ones.

**Type:** `Bungee` for titles and big numbers (brass with ink drop shadow), `Jersey 10` for UI
text, `JetBrains Mono` for the text being typed. Fonts are in `keycap_gambit_gui/assets/fonts`.

**Motion:** springs everywhere (`ui/tween.py`), nothing linear. Numbers pop (scale 1.35→1 spring),
score counters roll, screen shake scales with the hand total, particles are tiny keycaps /
letters / casino chips (not generic sparkles), typed letters "stamp" in, wrong letters shake and
turn signal red. Scene changes use a transition (e.g. a wipe of falling keycaps or an ink-blot
iris), never a hard cut.

**Things that make it look AI-made — never do these:** purple-to-blue gradients, glassmorphism,
glowing neon outlines on everything, emoji as icons, ✨ sparkles, generic rounded "cards" with
soft blurred drop shadows, centered-everything layouts with no hierarchy, lorem-ipsum-like filler
copy, overused phrases ("Unleash", "Elevate", "Level up your…"). Prefer asymmetry, hand-placed
details, little jokes in the copy (the croupier voice of the terminal version), consistent
offset shadows, and restraint: one strong accent per screen.

## 4. Code layout and ownership

```
keycap_gambit_gui/
  __init__.py, __main__.py          core
  app.py          App: window, main loop, scene stack, transitions, global keys       core
  config.py       sizes, palette, paths, scene palettes                               core
  i18n.py         tg(key) GUI strings in es/en/pt/fr/gl; re-exports t                 shared (add keys, don't remove)
  audio.py        sfx, music, switch sounds (keysound packs) via pygame.mixer         core
  gfx/            renderer (GL + soft), shaders, background, post                     core
  ui/             fonts, draw helpers, tween, particles, widgets, keyboard view        core
  shots.py        headless screenshot harness                                          core
  scenes/
    base.py       Scene base class                                                     core
    boot.py       splash, first-launch language pick                                   core
    menu.py       home                                                                 core
    run_*.py      keyboard select, blinds, play, cash out, shop, end, pause, hands      run
    learn.py, lesson.py, free.py, stats.py                                            school
    workshop.py, switches.py, options.py, howto.py                                    workshop
tests/            unittest tests (no display needed: SDL_VIDEODRIVER=dummy)
tools/smoke.py    headless smoke test used by CI
```

Only edit files you own. If you need something from a core file, add it in a new helper in your
own file or ask in your report. Small additive helpers in `ui/` are OK if you say so.

## 5. Scene API (contract)

```python
class Scene:
    palette = "menu"            # background palette name from config.SCENE_PALETTES
    music = "menu"              # synth track name or None (keep current)
    def __init__(self, app): ...
    def enter(self): ...        # became the top scene
    def leave(self): ...
    def on_text(self, ch: str): ...          # a typed character (from TEXTINPUT)
    def on_key(self, key: str, mods): ...    # "ESC", "ENTER", "BACKSPACE", "TAB", "UP", "DOWN", "LEFT", "RIGHT", "CTRL_W", "PGUP", "PGDN", "F1".."F12"...
    def on_mouse(self, kind: str, pos, button): ...   # kind: "move" | "down" | "up" | "wheel"
    def update(self, dt: float): ...
    def draw(self, surf): ...   # draw on the 1280x720 logical canvas (transparent: background shader shows through)
```

`app.goto(scene)` (with transition), `app.push(overlay)`, `app.pop()`, `app.save`, `app.audio`,
`app.run` (current `engine.Run` or None), `app.fx` (shake/flash/aberration impulses),
`app.toast(text, kind)`, `app.time` (seconds since start).

## 6. Checking your work

* Headless screenshots: `python -m keycap_gambit_gui.shots ...` (see its `--help`). It renders the
  real shaders through a standalone EGL context when available, else the soft renderer. Look at
  your screenshots with the Read tool and iterate until they look great.
* Tests: `python -m unittest discover -s tests -t .` with `SDL_VIDEODRIVER=dummy`
  `SDL_AUDIODRIVER=dummy`.
* Lint: `uvx ruff check --select F,E9,B --ignore B905,B008 keycap_gambit_gui tests tools`.
* Use the venv: `/home/joeldin/proyects/monkeytype/GUI/.venv/bin/python`.
* Never open a real window on the user's desktop. Always use the harness (dummy video driver).
* Do not run git commands that change history (no commit, no push); the coordinator commits.
