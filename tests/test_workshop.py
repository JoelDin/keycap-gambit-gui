"""Workshop screens: My keyboard, the switch list, options and how to play (headless)."""

import argparse
import os
import tempfile
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["KG_NO_MUSIC_RENDER"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
if "KG_SAVE" not in os.environ:
    os.environ["KG_SAVE"] = os.path.join(tempfile.mkdtemp(prefix="kg-test-ws-"), "save.json")

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((64, 64))

from keycap_gambit import kbdesign as KD  # noqa: E402
from keycap_gambit import keysound as KS  # noqa: E402

from keycap_gambit_gui.app import App  # noqa: E402
from keycap_gambit_gui.i18n import get_lang, set_lang  # noqa: E402
from keycap_gambit_gui.scenes import howto, options, switches, workshop  # noqa: E402


def key(const, scancode=0, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, const), scancode=scancode, mod=mod, unicode="")


KEYS = {"ESC": ("K_ESCAPE", 41), "ENTER": ("K_RETURN", 40), "UP": ("K_UP", 82), "DOWN": ("K_DOWN", 81),
        "LEFT": ("K_LEFT", 80), "RIGHT": ("K_RIGHT", 79), "TAB": ("K_TAB", 43)}


class Base(unittest.TestCase):
    def setUp(self):
        path = os.environ["KG_SAVE"]
        if os.path.exists(path):
            os.remove(path)
        ns = argparse.Namespace(lang="es", mute=False, soft=True, unlock_all=False, seed=1, debug_scene="menu",
                                fullscreen=False)
        self.app = App(ns, headless=True, size=(640, 360), prefer="soft")
        self.steps(3)

    def tearDown(self):
        set_lang("es")
        self.app.close()

    def steps(self, n=1):
        for _ in range(n):
            self.app.step(1 / 60)

    def press(self, *names, settle=2):
        for n in names:
            const, sc = KEYS[n]
            self.app.inject(key(const, sc))
            self.app.inject(pygame.event.Event(pygame.KEYUP, key=getattr(pygame, const), scancode=sc, mod=0,
                                               unicode=""))
            self.steps(settle)

    def goto(self, scene):
        self.app.goto(scene, "cut")
        self.steps(2)
        return scene

    @property
    def p(self):
        return self.app.save["practice"]


class TestWorkshop(Base):
    def test_model_and_theme_change_save(self):
        sc = self.goto(workshop.WorkshopScene(self.app))
        self.assertEqual(sc.rows(), ["kb_model", "kb_size", "kb_theme", "kb_art", "layout", "kb_blank"])
        self.press("DOWN", "DOWN", "RIGHT")             # Colours -> next theme
        self.assertEqual(self.p["kb_theme"], KD.THEME_IDS[1])
        self.assertEqual(self.p["kb_art"], KD.THEME_ART[KD.THEME_IDS[1]])   # the drawing follows the colours
        self.press("UP", "RIGHT")                        # size 75 -> tkl
        self.assertEqual(self.p["kb_size"], "tkl")
        self.steps(40)                                   # the springy re-layout settles
        self.press("UP", "RIGHT")                        # model -> first famous board: rows shrink
        self.assertEqual(self.p["kb_model"], KD.MODEL_IDS[1])
        self.assertEqual(sc.rows(), ["kb_model", "layout", "kb_blank"])
        self.assertEqual(sc.kb.design.name, KD.FAMOUS_BY_ID[KD.MODEL_IDS[1]].name)
        self.press("LEFT")
        self.assertEqual(self.p["kb_model"], "custom")
        self.press("ESC")
        self.steps(60)
        self.assertEqual(type(self.app.scene).__name__, "MenuScene")
        self.assertEqual(self.app.scene.selected, "kb")

    def test_blank_keycaps(self):
        sc = self.goto(workshop.WorkshopScene(self.app))
        self.press("UP", "RIGHT")                        # last row (Legends on the keys) -> blank
        self.assertTrue(self.p["kb_blank"])
        self.assertFalse([k.label for k in sc.kb.design.board.keys
                          if k.label and not (k.code == "Escape" and sc.kb.design.theme.esc)])
        for i in range(len(sc.rows())):                  # six rows still fit their panel
            self.assertLessEqual(sc.row_rect(i).bottom, workshop.ROWS_RECT.bottom)
        self.press("RIGHT")
        self.assertFalse(self.p["kb_blank"])
        self.assertTrue(any(k.label == "Q" for k in sc.kb.design.board.keys))

    def test_tabs_sound_and_run_rows(self):
        sc = self.goto(workshop.WorkshopScene(self.app))
        self.press("TAB")
        self.assertEqual(sc.tab_id, "sound")
        self.assertEqual(sc.rows(), ["sound", "sound_mode", "sound_tone", "sound_stereo"])
        before = KS.info(self.p.get("sound")).id
        self.press("RIGHT")
        self.assertNotEqual(self.p["sound"], before)
        self.press("DOWN", "RIGHT", "DOWN", "RIGHT", "DOWN", "ENTER")
        self.assertEqual(self.p["sound_mode"], "press")
        self.assertEqual(self.p["sound_tone"], "deep")
        self.assertFalse(self.p["sound_stereo"])
        self.press("TAB")
        self.assertEqual(sc.rows(), ["kb_game", "game_sound"])
        self.press("ENTER", "DOWN", "RIGHT")
        self.assertFalse(self.p["kb_game"])
        self.assertEqual(self.p["game_sound"], "keyboard")
        self.assertGreater(sc.kb.dim, 0)

    def test_typing_lights_keys_and_mouse(self):
        sc = self.goto(workshop.WorkshopScene(self.app))
        self.app.inject(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, scancode=4, mod=0, unicode="a"))
        self.app.inject(pygame.event.Event(pygame.TEXTINPUT, text="a"))
        self.steps(2)
        self.assertIn("KeyA", sc.kb._press)
        self.assertEqual(sc.typed, "a")
        self.app.inject(pygame.event.Event(pygame.KEYUP, key=pygame.K_a, scancode=4, mod=0, unicode="a"))
        for kind in ("move", "down", "up", "wheel"):
            sc.on_mouse(kind, sc.dial_rect(0).center, 1)
        self.steps(5)


class TestSwitchList(Base):
    def open(self):
        self.goto(workshop.WorkshopScene(self.app, "sound"))
        self.press("ENTER", settle=40)
        self.assertIsInstance(self.app.scene, switches.SwitchListScene)
        return self.app.scene

    def test_move_and_escape_reverts(self):
        original = self.p.get("sound")
        sc = self.open()
        self.assertTrue(sc.packs)
        self.press("DOWN", "DOWN")
        self.assertEqual(self.p["sound"], sc.packs[sc.pi].id)
        self.assertNotEqual(self.p["sound"], original)
        self.press("ESC", settle=60)
        self.assertEqual(self.p.get("sound"), original)
        self.assertIsInstance(self.app.scene, workshop.WorkshopScene)
        self.assertEqual(self.app.scene.tab_id, "sound")

    def test_move_and_enter_keeps(self):
        sc = self.open()
        self.press("DOWN", "DOWN", "DOWN")
        chosen = sc.packs[sc.pi].id
        self.press("ENTER", settle=60)
        self.assertEqual(self.p["sound"], chosen)
        self.assertEqual(self.app.audio.keys.current, chosen)

    def test_grouped_by_kind_and_draws(self):
        sc = self.open()
        heads = [e for e in sc.entries if e[0] == "head"]
        packs = [e for e in sc.entries if e[0] == "pack"]
        self.assertEqual(len(packs), len(sc.packs))
        self.assertGreaterEqual(len(heads), 3)
        sc.on_mouse("wheel", switches.LIST_RECT.center, -1)
        self.steps(10)
        surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
        real = KS.user_dirs
        long = "C:\\Users\\someone\\AppData\\Roaming\\keycap-gambit\\" + "x" * 80 + "\\soundpacks"
        KS.user_dirs = lambda: [long]
        try:
            sc.draw(surf)          # the footer path is clipped from the left: its end stays visible
        finally:
            KS.user_dirs = real
        for kind in list(switches.KIND_COLORS):
            switches.draw_switch(surf, (300, 300), 140, kind, 0.5, 1.0)


class TestOptions(Base):
    def test_volume_and_language(self):
        self.app.inject(key("K_RIGHT", 79))
        self.steps(2)
        options.open_options(self.app)
        self.steps(20)
        ov = self.app.top
        self.assertIsInstance(ov, options.OptionsOverlay)
        vol = self.app.save["sfx_vol"]
        self.press("DOWN", "DOWN", "DOWN", "LEFT")      # sfx volume down
        self.assertAlmostEqual(self.app.save["sfx_vol"], round(vol - 0.1, 1))
        self.assertAlmostEqual(self.app.audio.sfx_vol, self.app.save["sfx_vol"])
        self.press("DOWN", "RIGHT")                      # music volume up
        self.assertAlmostEqual(self.app.save["music_vol"], 0.6)
        self.press("UP", "UP", "UP", "UP", "RIGHT")      # language es -> en
        self.assertEqual(get_lang(), "en")
        self.assertEqual(self.app.save["ui_lang"], "en")
        self.press("UP", "RIGHT")                        # wraps to "Effects quality"? no: up from ui_lang = shake
        self.assertFalse(self.app.gui_pref("shake"))
        self.press("ESC", settle=30)
        self.assertNotIsInstance(self.app.top, options.OptionsOverlay)

    def test_gui_prefs(self):
        options.open_options(self.app)
        self.steps(20)
        ov = self.app.top
        ov.change("fx_quality", 1)
        self.assertEqual(self.app.gui_pref("fx_quality"), "low")
        ov.change("crt", 1)
        self.assertTrue(self.app.gui_pref("crt"))
        for item, rect, _ in ov.rows():
            if item:
                ov.on_mouse("move", rect.center, 0)
        self.steps(3)


class TestHowTo(Base):
    def test_pages_cycle_and_back(self):
        sc = self.goto(howto.HowToScene(self.app))
        for _ in range(len(howto.PAGES)):
            self.press("RIGHT", settle=25)
        self.assertEqual(sc.page, 0)
        self.press("LEFT", settle=10)
        self.assertEqual(sc.page, len(howto.PAGES) - 1)
        self.press("ESC", settle=60)
        self.assertEqual(self.app.scene.selected, "howto")


if __name__ == "__main__":
    unittest.main()
