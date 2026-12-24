"""Core tests: run headless (no display, no audio device, no GPU needed)."""

import argparse
import os
import tempfile
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["KG_NO_MUSIC_RENDER"] = "1"
os.environ["KG_GUI_STRICT"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
_TMP = tempfile.mkdtemp(prefix="kg-test-")
os.environ["KG_SAVE"] = os.path.join(_TMP, "save.json")

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((64, 64))

from keycap_gambit import kbdesign as KD  # noqa: E402
from keycap_gambit import trainer as TR  # noqa: E402

from keycap_gambit_gui import config as C  # noqa: E402
from keycap_gambit_gui import gfx  # noqa: E402
from keycap_gambit_gui.ui import draw as D  # noqa: E402
from keycap_gambit_gui.ui import fonts, widgets  # noqa: E402
from keycap_gambit_gui.ui.keyboard import KeyboardView, code_for, switch_colors  # noqa: E402
from keycap_gambit_gui.ui.particles import Particles  # noqa: E402
from keycap_gambit_gui.ui.tween import Spring, Tween, ease  # noqa: E402


def make_args(**kw):
    ns = argparse.Namespace(lang="es", mute=False, soft=True, unlock_all=False, seed=1, debug_scene=None,
                            fullscreen=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def key(name_const, scancode=0, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, name_const), scancode=scancode, mod=mod,
                              unicode="")


class TestTween(unittest.TestCase):
    def test_spring_settles(self):
        s = Spring(0.0, 400, 24)
        s.target = 1.0
        for _ in range(120):
            s.update(1 / 60)
        self.assertAlmostEqual(s.value, 1.0, places=2)
        self.assertTrue(s.settled)

    def test_spring_big_dt_is_stable(self):
        s = Spring(0.0, 600, 20)
        s.target = 1.0
        s.update(0.5)
        self.assertLess(abs(s.value), 10)

    def test_tween_and_easings(self):
        tw = Tween(0, 10, 1.0, "out_back", delay=0.5)
        tw.update(0.4)
        self.assertAlmostEqual(tw.value, 0)
        tw.update(1.2)
        self.assertTrue(tw.done)
        self.assertAlmostEqual(tw.value, 10)
        for name in ("linear", "out_cubic", "in_out_quad", "out_elastic", "out_bounce", "in_back"):
            self.assertAlmostEqual(ease(name, 0.0), 0.0, places=5)
            self.assertAlmostEqual(ease(name, 1.0), 1.0, places=5)


class TestFonts(unittest.TestCase):
    def test_cache_returns_same_surface(self):
        a = fonts.text("Hola", 24, C.CREAM)
        b = fonts.text("Hola", 24, C.CREAM)
        self.assertIs(a, b)

    def test_fallback_glyphs(self):
        for s in ("★☆✓", "⏎ ⌫ ⇧ ⇥ ⇪", "♠♥♦♣♞", "ñ á ç ã œ", "←→↑↓"):
            for kind in ("ui", "title", "mono"):
                img = fonts.text(s, 28, C.CREAM, kind)
                self.assertGreater(img.get_width(), 10, (s, kind))
                self.assertGreater(img.get_bounding_rect().width, 4, (s, kind))

    def test_wrap_and_fit(self):
        lines = fonts.wrap("uno dos tres cuatro cinco seis siete ocho nueve diez", 24, 120)
        self.assertGreater(len(lines), 1)
        for ln in lines:
            self.assertLessEqual(fonts.measure(ln, 24)[0], 120 + fonts.measure("cuatro", 24)[0])
        self.assertLessEqual(fonts.fit_size("una frase bastante larga", 40, 100), 40)
        self.assertTrue(fonts.clip("una frase bastante larga", 24, 80).endswith("…"))

    def test_draw_helpers(self):
        s = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        D.panel(s, (10, 10, 300, 200), header="TITLE", ticket=True)
        D.keycap(s, (10, 240, 200, 64), C.BRASS, "Jugar", sub="récord", icon_name="play", align="left", press=0.5,
                 shadow=5)
        D.tile(s, (300, 240, 140, 90), "120", "chips", label="FICHAS", scale=1.3)
        D.sticker(s, (500, 40, 200, 80), text="hola")
        D.hint_row(s, (640, 700), [("↑↓", "elegir"), ("Enter", "abrir")])
        for name in sorted(D.ICONS):
            D.icon(s, name, (600, 400), 40)
        D.icon(s, "does-not-exist", (600, 400), 40)


class TestRenderers(unittest.TestCase):
    def _frame(self):
        return gfx.Frame(time=3.0, energy=0.5, shake=(3, -2), flash=0.3, aberr=4.0, crt=True)

    def test_soft_renderer(self):
        r = gfx.create((800, 600), headless=True, prefer="soft")
        self.assertEqual(r.kind, "soft")
        ui = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        for _ in range(3):
            r.present(ui, self._frame())
        snap = r.snapshot()
        self.assertEqual(snap.get_size(), (800, 600))
        cr = r.canvas
        self.assertEqual(cr.width / C.W, cr.height / C.H)
        r.resize(1024, 768)
        r.present(ui, self._frame())
        self.assertEqual(r.snapshot().get_size(), (1024, 768))

    def test_auto_renderer_falls_back(self):
        r = gfx.create((640, 360), headless=True, prefer="auto")
        self.assertIn(r.kind, ("gl", "soft"))
        ui = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        ui.fill((255, 0, 0, 255), (0, 0, 100, 100))
        r.present(ui, self._frame())
        r.set_quality("low")
        r.present(ui, self._frame())
        self.assertEqual(r.snapshot().get_size(), (640, 360))
        r.close()

    def test_fx_decays(self):
        fx = gfx.FX()
        fx.impact(1.0)
        fx.hitstop(0.05)
        self.assertNotEqual(fx.offset, (0.0, 0.0))
        self.assertEqual(fx.consume_hitstop(0.016), 0.0)
        for _ in range(120):
            fx.update(1 / 60)
        self.assertEqual(fx.offset, (0.0, 0.0))
        self.assertLess(fx.flash_amt, 0.01)
        self.assertEqual(fx.aberr, 0.0)

    def test_palette_blend(self):
        pb = gfx.PaletteBlend("menu")
        pb.set("boss")
        for _ in range(240):
            pb.update(1 / 60)
        self.assertEqual(pb.ints()[1], C.SCENE_PALETTES["boss"][1])


class TestKeyboardView(unittest.TestCase):
    def test_every_model_size_theme_layout(self):
        surf = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        rects = [pygame.Rect(0, 0, 1200, 500), pygame.Rect(10, 10, 320, 130), pygame.Rect(0, 0, 640, 260)]
        layouts = [TR.LAYOUTS[k] for k in list(TR.LAYOUTS)[:4]]
        for lay in layouts:
            for mid in KD.MODEL_IDS:
                prefs = {"kb_model": mid}
                if mid == "custom":
                    combos = [dict(prefs, kb_size=s, kb_theme=th) for s in KD.SIZES for th in KD.THEME_IDS[:3]]
                    combos += [dict(prefs, kb_size="75", kb_theme=th) for th in KD.THEME_IDS]
                    combos += [dict(prefs, kb_size="65", kb_theme="ocean", kb_art=a) for a in KD.ART_IDS]
                else:
                    combos = [prefs]
                for p in combos:
                    d = KD.design_for(p, lay)
                    for rect in rects:
                        kb = KeyboardView(d, rect)
                        self.assertTrue(rect.contains(kb.rect) or kb.unit <= 8.0, (mid, p, rect))
                        kb.set_targets([code_for("a", lay), "Space"])
                        kb.press("KeyF")
                        kb.tap("Enter", wrong=True)
                        kb.flash("ArrowDown", C.MINT)
                        kb.set_colors(switch_colors({"e": "red", "a": "panda"}, lay))
                        kb.update(1 / 60)
                        kb.draw(surf)
                        kb.dim = 0.5
                        kb.release("KeyF")
                        kb.update(0.5)
                        kb.draw(surf)
                        self.assertIsNotNone(kb.key_rect("KeyA"))
                        self.assertEqual(kb.code_at(kb.key_rect("KeyA").center), "KeyA")

    def test_show_options(self):
        d = KD.design_for({"kb_model": "custom", "kb_size": "tkl"}, TR.LAYOUTS["us"])
        kb = KeyboardView(d, (0, 0, 900, 300), art=False, frow=False, legends=False)
        kb.draw(pygame.Surface(C.SIZE, pygame.SRCALPHA))
        self.assertIsNone(kb.key_rect("F1"))


class TestWidgets(unittest.TestCase):
    def test_menu_keys_and_mouse(self):
        m = widgets.Menu([("a", "A"), ("b", "B"), ("c", "C", {"enabled": False})], (0, 0), width=200)
        self.assertEqual(m.selected, "a")
        m.handle_key("DOWN")
        self.assertEqual(m.selected, "b")
        m.handle_key("DOWN")                 # skips the disabled one and wraps
        self.assertEqual(m.selected, "a")
        self.assertEqual(m.handle_key("ENTER"), "a")
        self.assertEqual(m.handle_text(" "), "a")
        r = m.rect_of("b")
        m.handle_mouse("move", r.center, 0)
        self.assertEqual(m.selected, "b")
        m.handle_mouse("down", r.center, 1)
        self.assertEqual(m.handle_mouse("up", r.center, 1), "b")
        m.update(1 / 60)
        m.draw(pygame.Surface(C.SIZE, pygame.SRCALPHA))

    def test_row_slider_toggle_tabs_scroll(self):
        surf = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        row = widgets.Row([("x", "X"), ("y", "Y")], (0, 0))
        row.handle_key("RIGHT")
        self.assertEqual(row.selected, "y")
        sl = widgets.Slider((0, 100, 500, 50), "Vol", 0.5)
        self.assertAlmostEqual(sl.handle_key("RIGHT"), 0.6)
        tg = widgets.Toggle((0, 200, 500, 50), "Sound", False)
        self.assertEqual(tg.handle_key("ENTER"), ("toggle", True))
        tabs = widgets.Tabs(["a", "b", "c"], (0, 300))
        self.assertEqual(tabs.handle_key("LEFT"), 2)
        drawn = []
        sc = widgets.ScrollList((0, 400, 400, 200), 50, 30, lambda s, r, i, sel: drawn.append(i))
        sc.handle_key("END")
        self.assertEqual(sc.index, 49)
        self.assertEqual(sc.handle_key("ENTER"), ("activate", 49))
        tip = widgets.Tooltip()
        tip.show("hola que tal", (100, 100))
        for w in (row, sl, tg, tabs, sc, tip):
            w.update(0.2)
            w.draw(surf)
        self.assertTrue(drawn)


class TestParticles(unittest.TestCase):
    def test_bursts(self):
        p = Particles(limit=100)
        for kind in ("cap", "chip", "letter", "coin", "scrap"):
            p.burst((640, 360), 30, kind, letters="AB")
        self.assertLessEqual(len(p), 100)
        surf = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        for _ in range(90):
            p.update(1 / 60)
            p.draw(surf)
        self.assertEqual(len(p), 0)


class TestApp(unittest.TestCase):
    def setUp(self):
        if os.path.exists(os.environ["KG_SAVE"]):
            os.remove(os.environ["KG_SAVE"])

    def make_app(self, **kw):
        from keycap_gambit_gui.app import App
        return App(make_args(**kw), headless=True, size=(960, 540), prefer="soft")

    def run_frames(self, app, n):
        for _ in range(n):
            app.step(1 / 60)

    def test_scene_stack_and_transitions(self):
        from keycap_gambit_gui.scenes.menu import MenuScene
        from keycap_gambit_gui.scenes.placeholder import SoonOverlay, SoonScene
        app = self.make_app(debug_scene="menu")
        self.assertIsInstance(app.scene, MenuScene)
        app.push(SoonOverlay(app, "menu.options"))
        self.assertIs(app.top, app.overlays[-1])
        self.run_frames(app, 5)
        app.pop()
        self.assertIs(app.top, app.scene)
        app.goto(SoonScene(app, "home.play", "play"), "keys")
        self.assertIsInstance(app.scene, MenuScene)      # still covering
        self.run_frames(app, 90)
        self.assertIsInstance(app.scene, SoonScene)
        self.assertIsNone(app.transition)
        app.goto(MenuScene(app), "ink")
        self.run_frames(app, 80)
        self.assertIsInstance(app.scene, MenuScene)
        app.goto(SoonScene(app, "home.play"), "cut")
        self.assertIsInstance(app.scene, SoonScene)
        app.close()

    def test_keyboard_navigation_opens_items(self):
        from unittest import mock

        from keycap_gambit_gui import scenes
        from keycap_gambit_gui.scenes.placeholder import SoonOverlay, SoonScene
        # independent of the team modules: every hook points at a module that does not exist
        with mock.patch.dict(scenes.HOOKS, {k: ("_missing_" + k, "x") for k in scenes.HOOKS}):
            self._navigate(SoonOverlay, SoonScene)

    def _navigate(self, SoonOverlay, SoonScene):
        app = self.make_app(debug_scene="menu")
        app.inject(key("K_DOWN", 81))
        app.inject(key("K_RETURN", 40))
        self.run_frames(app, 90)
        self.assertIsInstance(app.scene, SoonScene)
        app.inject(key("K_ESCAPE", 41))
        self.run_frames(app, 90)
        app.inject(key("K_RIGHT", 79))
        app.inject(key("K_RIGHT", 79))
        app.inject(key("K_RIGHT", 79))
        app.inject(key("K_RETURN", 40))        # Options -> overlay
        self.run_frames(app, 10)
        self.assertTrue(app.overlays and isinstance(app.overlays[-1], SoonOverlay))
        app.inject(key("K_ESCAPE", 41))
        self.run_frames(app, 3)
        self.assertFalse(app.overlays)
        app.close()

    def test_text_and_key_translation(self):
        from keycap_gambit_gui.scenes.base import Scene

        class Probe(Scene):
            def __init__(self, app):
                super().__init__(app)
                self.got = []

            def on_text(self, ch):
                self.got.append(("text", ch))

            def on_key(self, k, mods):
                self.got.append(("key", k))

            def on_key_event(self, kind, code):
                self.got.append((kind, code))

        app = self.make_app(debug_scene="menu")
        probe = Probe(app)
        app.goto(probe, "cut")
        app.inject(key("K_BACKSPACE", 42, pygame.KMOD_LCTRL))
        app.inject(key("K_TAB", 43, pygame.KMOD_LSHIFT))
        app.inject(key("K_F5", 62))
        app.inject(pygame.event.Event(pygame.TEXTINPUT, text="ñé"))
        app.inject(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, scancode=4, mod=0, unicode="a"))
        app.inject(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, scancode=4, mod=0, unicode="a"))   # repeat
        app.inject(pygame.event.Event(pygame.KEYUP, key=pygame.K_a, scancode=4, mod=0, unicode="a"))
        app.step(1 / 60)
        got = probe.got
        self.assertIn(("key", "CTRL_W"), got)
        self.assertIn(("key", "BTAB"), got)
        self.assertIn(("key", "F5"), got)
        self.assertIn(("text", "ñ"), got)
        self.assertIn(("text", "é"), got)
        self.assertEqual(got.count(("down", "KeyA")), 1)
        self.assertIn(("up", "KeyA"), got)
        app.close()

    def test_first_launch_language_pick(self):
        from keycap_gambit_gui.scenes.boot import LangScene
        from keycap_gambit_gui.scenes.menu import MenuScene
        app = self.make_app(lang=None)
        self.assertIsNone(app.save["ui_lang"])
        app.inject(key("K_RETURN", 40))       # skip the splash
        self.run_frames(app, 60)
        app.inject(key("K_RETURN", 40))
        self.run_frames(app, 70)
        self.assertIsInstance(app.scene, LangScene)
        app.inject(key("K_RIGHT", 79))
        app.inject(key("K_RETURN", 40))
        self.run_frames(app, 90)
        self.assertIsInstance(app.scene, MenuScene)
        self.assertIsNotNone(app.save["ui_lang"])
        app.close()

    def test_quit_saves(self):
        app = self.make_app(debug_scene="menu")
        app.inject(pygame.event.Event(pygame.QUIT))
        app.step(1 / 60)
        self.assertFalse(app.running)
        self.assertTrue(os.path.exists(os.environ["KG_SAVE"]))
        app.close()

    def test_menu_with_saved_run_lists_continue(self):
        from keycap_gambit.engine import Run
        from keycap_gambit.save import Save

        from keycap_gambit_gui.scenes.menu import MenuScene
        save = Save()
        save["ui_lang"] = "es"
        run = Run("office", "es", seed=3)
        save.store_run({"phase": "blind", "run": run.to_dict(), "shop": None, "hand": None})
        app = self.make_app(debug_scene="menu")
        self.assertIsInstance(app.scene, MenuScene)
        self.assertEqual(app.scene.main_ids[0], "continue")
        self.assertIn("Ante 1", app.scene.status("continue"))
        self.run_frames(app, 30)
        app.close()


class TestRound2(unittest.TestCase):
    def setUp(self):
        if os.path.exists(os.environ["KG_SAVE"]):
            os.remove(os.environ["KG_SAVE"])

    def make_app(self, **kw):
        from keycap_gambit_gui.app import App
        return App(make_args(**kw), headless=True, size=(640, 360), prefer="soft")

    def test_background_phase_never_jumps(self):
        app = self.make_app(debug_scene="menu")
        app.time = 1800.0
        last = app.bg_phase
        for i in range(60):
            if i == 10:
                app.fx.impact(1.0)
            app.step(1 / 60)
            self.assertLess(app.bg_phase - last, 3.0 / 60)     # at most ~2.3x speed, never a leap
            last = app.bg_phase
        app.close()

    def test_measure_matches_render(self):
        for kind in ("ui", "title", "mono"):
            for txt in ("Hola qué tal", "★ récord ✓ ⏎", "♠♥ Ñandú ⇧", "Comment jouer"):
                self.assertEqual(fonts.measure(txt, 22, kind), fonts.text(txt, 22, C.CREAM, kind).get_size())

    def test_focus_loss_releases_keys_and_notifies(self):
        from keycap_gambit_gui.scenes.base import Scene

        class Probe(Scene):
            def __init__(self, app):
                super().__init__(app)
                self.got = []

            def on_key_event(self, kind, code):
                self.got.append((kind, code))

            def on_focus(self, focused):
                self.got.append(("focus", focused))

        app = self.make_app(debug_scene="menu")
        probe = Probe(app)
        app.goto(probe, "cut")
        app.inject(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, scancode=4, mod=0, unicode="a"))
        app.inject(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        app.step(1 / 60)
        self.assertIn(("up", "KeyA"), probe.got)
        self.assertIn(("focus", False), probe.got)
        self.assertFalse(app.focused)
        self.assertFalse(app.held_codes)
        app.inject(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
        app.step(1 / 60)
        self.assertIn(("focus", True), probe.got)
        app.close()

    def test_keywipe_ends_off_screen(self):
        from keycap_gambit_gui.ui.transitions import KeyWipe
        tr = KeyWipe(seed=3)
        surf = pygame.Surface(C.SIZE, pygame.SRCALPHA)
        while tr.phase == "cover":
            tr.update(1 / 60)
        while tr.phase == "reveal":
            tr.update(1 / 60)
        tr.phase, tr.t = "reveal", tr.reveal_time - 1 / 120     # the very last frame
        surf.fill((0, 0, 0, 0))
        tr.draw(surf)
        self.assertEqual(surf.get_bounding_rect().h, 0)

    def test_transition_covers_window_margins(self):
        from keycap_gambit_gui.app import App
        from keycap_gambit_gui.scenes.menu import MenuScene
        app = App(make_args(soft=True), headless=True, size=(480, 360), prefer="soft")   # 4:3: bars
        b = app.window_bounds()
        self.assertEqual((b.x, b.width), (0, C.W))
        self.assertLess(b.y, 0)
        self.assertGreaterEqual(b.height * 480 / C.W, 360)
        app.goto(MenuScene(app), "keys")
        app.step(1 / 60)
        self.assertIsNotNone(app.cover)                      # drawn on the full-window layer
        self.assertEqual(app.cover.get_size(), b.size)
        app.close()
        from keycap_gambit_gui.ui.transitions import KeyWipe
        for seed in range(5):
            tr = KeyWipe(seed=seed, bounds=b)
            tr.phase, tr.t = "reveal", 0.0                   # the swap: the window is fully covered
            surf = pygame.Surface(b.size, pygame.SRCALPHA)
            tr.draw(surf, (-b.x, -b.y))
            for corner in ((0, 0), (b.width - 1, 0), (0, b.height - 1), (b.width - 1, b.height - 1)):
                self.assertEqual(surf.get_at(corner).a, 255, (seed, corner))

    def test_slow_gl_falls_back(self):
        old = os.environ.get("KG_GL_MAX_MS")
        os.environ["KG_GL_MAX_MS"] = "0.001"
        try:
            r = gfx.create((320, 180), headless=True, prefer="auto")
            self.assertEqual(r.kind, "soft")
        finally:
            if old is None:
                os.environ.pop("KG_GL_MAX_MS", None)
            else:
                os.environ["KG_GL_MAX_MS"] = old


class TestRound3(unittest.TestCase):
    def setUp(self):
        if os.path.exists(os.environ["KG_SAVE"]):
            os.remove(os.environ["KG_SAVE"])

    def make_app(self, **kw):
        from keycap_gambit_gui.app import App
        return App(make_args(**kw), headless=True, size=(640, 360), prefer="soft")

    def test_now_is_unclamped(self):
        app = self.make_app(debug_scene="menu")
        t0, a0 = app.now, app.time
        app.step(1 / 20, 2.5)                    # a 2.5 s window drag: animation clamped, clock not
        self.assertAlmostEqual(app.now - t0, 2.5)
        self.assertAlmostEqual(app.time - a0, 1 / 20)
        app.step(1 / 60)
        self.assertAlmostEqual(app.now - t0, 2.5 + 1 / 60)
        app.close()

    def test_corrupt_save_is_repaired(self):
        import json
        bad = {"ui_lang": "xx", "sfx_vol": "loud", "stats": {"runs": "2"}, "unlocked": ["nope", 3],
               "practice": {"kb_size": 75, "show_kb": "yes"}, "lessons": {"l1": "bad", "l2": {"stars": 9}},
               "pbs": {"x": 5, "time30": {}, "time60": {"wpm": "a"}, "ok": {"wpm": 50, "acc": 97}},
               "history": [None, {"wpm": "a"}, {"wpm": 40}], "run": 7, "gui": []}
        with open(os.environ["KG_SAVE"], "w", encoding="utf-8") as f:
            json.dump(bad, f)
        app = self.make_app(debug_scene="menu", lang=None)
        d = app.save.data
        self.assertEqual(d["pbs"], {"ok": {"wpm": 50, "acc": 97}})
        self.assertEqual(d["history"], [{"wpm": 40}])
        self.assertEqual(d["lessons"], {"l2": {"stars": 3}})
        self.assertEqual(d["stats"]["runs"], 0)
        self.assertIsNone(d["ui_lang"])
        self.assertEqual(d["sfx_vol"], 0.8)
        self.assertIn("office", d["unlocked"])
        self.assertNotIn("nope", d["unlocked"])
        self.assertEqual(d["practice"]["kb_size"], "75")
        self.assertIsNone(app.save.saved_run())
        for _ in range(10):
            app.step(1 / 60)
        app.close()

    def test_covered_overlays(self):
        from keycap_gambit_gui.scenes.base import Overlay
        app = self.make_app(debug_scene="menu")
        a, b = Overlay(app), Overlay(app)
        app.push(a)
        self.assertTrue(app.scene.covered)
        self.assertFalse(a.covered)
        app.push(b)
        self.assertTrue(a.covered)
        self.assertFalse(b.covered)
        app.pop()
        self.assertFalse(a.covered)
        app.pop()
        self.assertFalse(app.scene.covered)
        app.close()


class TestAudioAndI18n(unittest.TestCase):
    def test_audio_calls_never_raise(self):
        from keycap_gambit_gui.audio import Audio
        for enabled in (False, True):
            a = Audio(enabled=enabled, render_music=False)
            a.ready_sfx.wait(5)
            a.play("confirm")
            a.play("nope")
            a.play_switch("blue", space=True, pan=0.5)
            a.music("menu")
            a.music(None)
            a.set_volumes(0.3, 0.2)
            a.set_enabled(not enabled)
            a.keys.select(None)
            a.keys.down("KeyA")
            a.keys.up("KeyA")
            a.keys.press("a")
            a.after(0.0, lambda: None)
            a.update(0.016)
            a.close()

    def test_gui_strings_complete(self):
        from keycap_gambit_gui.i18n import G, UI_LANGS, set_lang, tg
        for k, v in G.items():
            self.assertEqual(len(v), 5, k)
        for lang in UI_LANGS:
            set_lang(lang)
            for k in G:
                self.assertTrue(tg(k, r="x"), (lang, k))
        set_lang("es")


if __name__ == "__main__":
    unittest.main()
