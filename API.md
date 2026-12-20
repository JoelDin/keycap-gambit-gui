# Core API (for scene engineers)

Read `DESIGN.md` first. This is the API the core provides; read the docstrings in the code for details.

## Scene registry — `scenes/__init__.py`
Create the module with the matching function and the menu opens it (until then a "coming soon" scene):

| owner | module | functions |
|---|---|---|
| run | `scenes/run_select.py` | `open_play(app)`, `continue_run(app)` |
| school | `scenes/learn.py` | `open_learn(app)` |
| school | `scenes/free.py` | `open_free(app)` |
| school | `scenes/stats.py` | `open_stats(app)` |
| workshop | `scenes/workshop.py` | `open_workshop(app)` |
| workshop | `scenes/options.py` | `open_options(app)` (pushes an overlay) |
| workshop | `scenes/howto.py` | `open_howto(app)` |

Back home: `scenes.go_menu(app, select="continue"|"play"|..., transition="keys"|"ink"|"cut")`.
Any module may define `DEBUG_SCENES = {"shop": lambda app: ShopScene(app)}` for the harness (`--scene shop`).

## Scene — `scenes/base.py`
Class attrs: `palette` (config.SCENE_PALETTES name), `music` (None keeps, "" fades out), `music_scale`,
`key_sounds` (play the player's switch sound on physical key down).
Callbacks: `enter`, `leave`, `resumed`, `on_text(ch)` (real chars incl. accents/ñ),
`on_key(key, mods)` (`"ESC" "ENTER" "BACKSPACE" "TAB" "BTAB" "UP".."END" "DELETE" "CTRL_W" "CTRL_<L>" "F1".."F12"`, mods.ctrl/.shift/.alt/.meta),
`on_key_event("down"|"up", code)` (physical codes like "KeyA", "Space", no auto-repeat),
`on_mouse(kind, pos, button)` (move/down/up/wheel, canvas coords), `update(dt)`, `draw(surf)` (transparent 1280×720),
`on_focus(focused)` (**new**: window focus lost/regained or minimized; held keys were already released with
`on_key_event("up", …)`. Timed scenes, e.g. PlayScene, should open Pause / stop the hand clock here).
Run scenes define `save_point()` (called when the window closes mid-run).
`Overlay` keeps the palette/music below; call `self.draw_backdrop(surf)` first in draw.

## App
`goto(scene, transition="keys"|"ink"|None|"cut", origin)`, `push(overlay)`, `pop()`, `top`,
`toast(text, kind="info|good|bad|error|money|accent", dur)`, `save` (shared with the terminal game),
`gui_pref(k)` / `set_gui_pref(k, v)` (save["gui"]), `run`, `checkpoint(phase, shop, hand)`, `save_and_leave()`,
`end_run()`, `record_win()`, `load_saved_run()`, `discard_saved_run()`, `resume_run()` (same semantics as the
terminal App), `quit()`, `typing_lang`, `music_scale_game`, `toggle_fullscreen()` (F11 / Alt+Enter),
`audio`, `keyplayer`, `fx`, `palette`, `mouse`, `held_codes`, `time`, `perf`,
`focused` / `minimized`, `bg_phase` (accumulated background phase),
`now` (**new**: UNCLAMPED seconds since start, use it for every typing clock: TypingSession start/elapsed, WPM,
timed tests. `app.time` is the animation clock and drops time on slow frames / window drags).
`covered` (**new**, on every scene/overlay): True while an overlay is open on top of it (set by push/pop).
Lower overlays (e.g. Pause under Keyboard/Hands) should skip their panel and hint row when `self.covered`;
`draw_backdrop` of an overlay stacked on another overlay is at least 85 % ink automatically.
The save is repaired on load (`savefix.sanitize`): broken PB/history/lesson records are dropped, wrong types reset.
GUI prefs (`save["gui"]`): `fullscreen`, `fx_quality` ("high"|"low"), `crt`, `shake` (off also caps flashes and
aberration), `renderer` ("auto"|"soft"; the slow-GPU watchdog sets "soft"; setting "auto" from Options retries
OpenGL on the next start), `gl_probe` (internal crash guard: don't touch).
Errors: an exception in the main loop saves the run (`save_point()`), appends the traceback to
`<data dir>/gui-crash.log` and re-raises. `KG_GUI_STRICT=1` (tests, smoke, CI) or `KG_GUI_DEBUG=1` makes errors that a
player's session would only log (save_point on exit, menu status, delayed audio callbacks) raise.
Renderer env: `KG_FORCE_GL=1` (allow software GL like llvmpipe, skip the benchmark), `KG_GL_MAX_MS` (startup
benchmark limit, default 20).

## Effects — `app.fx`
`shake(px, dur)`, `flash(amount, color, decay)`, `aberration(px)`, `pulse(amount)` (background energy),
`impact(strength)` (all of them), `hitstop(sec)`. `app.palette.set("boss")` fades the background inks.

## Audio
`app.audio.play(name, gain, min_gap, pan)` (terminal synth sfx names), `play_switch(profile, space, pan, gain)`,
`music(name|None, scale)` (crossfade), `set_volumes`, `set_enabled`, `after(delay, fn)`.
`app.keyplayer`: `select(pack_id, mode, layout, tone, stereo)` / `select_prefs(prefs, layout)`, `down(code)`, `up(code)`, `press(ch)`.
Silent (never raises) without an audio device.

## Drawing
`ui/fonts`: `draw(surf, s, pos, size, color, kind="title|ui|mono", anchor, shadow=, outline=, alpha) -> Rect`,
`draw_cap(...)`, `text`, `measure` (cheap now: Font.size, no rendering), `prewarm(sizes={"title": (40,), "ui": (22,)})`
(**new**: load sizes and fill glyph caches behind a loading card; the common sizes are warmed once at start), `wrap`, `fit_size`, `clip`, `line_height`. Missing symbols fall back to procedural glyphs.

`ui/draw` (D): `panel(surf, rect, fill, header=, ticket=, …) -> inner rect`, `keycap(surf, rect, face, legend, …, sub=, icon_name=, press=, align=)`,
`keycap_surface` (cached), `tile(surf, rect, value, "chips|mult|money|good|dark|plain", label, scale)`, `sticker`, `progress_bar`,
`dashed_line`, `scribble_underline`, `key_hint`, `hint_row` (default colour `C.HINT`),
`sticker_size(text, size, max_width)` (**new**: size stickers from their copy; `sticker` sprites are now cached), `icon(surf, name, center, size, color)` (~60 icons incl. all 16 gadgets,
knight, coin, chip, lock, skull, flame, boss, blinds), `veil(surf, color, alpha, rect)` — **always use `D.veil` (or a SRCALPHA
surface) to darken/tint; never blit a plain surface with set_alpha onto the canvas.**

`ui/widgets`: `Menu(items=[(id, label, {icon, sub, enabled, face, hot_face, size, align, legend_color})], pos, width, item_h, gap, audio=)`,
`Row` (per-item width: `{"w": px}` in the item opts), `Slider`, `Toggle`, `Tabs`, `ScrollList(rect, count, row_h, draw_row(surf, rect, i, sel))`, `Tooltip`, `Button`;
each has `handle_key/handle_text/handle_mouse`, `update(dt)`, `draw(surf)`.

`ui/particles`: `Particles.burst(pos, n, "cap|chip|letter|coin|scrap", …)`. `ui/tween`: `Spring`, `Tween`, `ease`. `ui/logo`: `Logo(pos, unit)`.

`ui/keyboard`: `KeyboardView(design, rect, art=, frow=, legends=)` with `set_design/set_rect/set_colors/set_targets`, `dim`,
`press/release/tap(code, wrong)/flash(code, color)`, `key_rect`, `code_at`, `prewarm()` (the static image is now built
on construction, not on the first draw); helpers `design_from_save(save, layout)`,
`layout_of(save)`, `code_for(ch, layout)`, `switch_colors(...)`, `finger_colors(layout)`.

Palettes: menu, boot, lang, blind, play, boss, shop, cashout, victory, gameover, school, results, workshop, stats, howto, options, dark.
Colours in `config`: INK LACQUER PLUM OXBLOOD BRASS CREAM SMOKE COBALT SIGNAL MINT TEAL TANGERINE.

## Harness
```
.venv/bin/python -m keycap_gambit_gui.shots --scene menu --frames 120 --out .shots/menu.png [--soft] [--size 1920x1080] [--lang en] [--perf]
  --keys "40:DOWN ENTER ESC CTRL+W SHIFT+TAB"  --text "70:hola"  --click "50:640,360"  --move ...
  --shot-at 30,60,90 (-> out-1.png…)  --gif x.gif --gif-range 1:120:3  --save file.json  --first-launch  --list
```
Always a temp save (KG_SAVE), never the user's real one. Tests/smoke set `KG_NO_MUSIC_RENDER=1`.
