"""Typing school scenes: course, lessons, type freely, stats (headless)."""

import argparse
import os
import random
import tempfile
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["KG_NO_MUSIC_RENDER"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
if "KG_SAVE" not in os.environ:
    os.environ["KG_SAVE"] = os.path.join(tempfile.mkdtemp(prefix="kg-test-school-"), "save.json")

import pygame  # noqa: E402

pygame.init()
if pygame.display.get_surface() is None:
    pygame.display.set_mode((64, 64))

from keycap_gambit import trainer as TR  # noqa: E402


def make_args(**kw):
    ns = argparse.Namespace(lang="es", mute=False, soft=True, unlock_all=False, seed=1, debug_scene=None,
                            fullscreen=False)
    for k, v in kw.items():
        setattr(ns, k, v)
    return ns


def key(name_const, scancode=0):
    return pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, name_const), scancode=scancode, mod=0, unicode="")


class SchoolTest(unittest.TestCase):
    def setUp(self):
        if os.path.exists(os.environ["KG_SAVE"]):
            os.remove(os.environ["KG_SAVE"])
        from keycap_gambit_gui.app import App
        self.app = App(make_args(), headless=True, size=(960, 540), prefer="soft")

    def tearDown(self):
        self.app.close()

    def frames(self, n):
        for _ in range(n):
            self.app.step(1 / 60)

    def go(self, scene):
        self.app.goto(scene, "cut")
        self.frames(2)

    # ------------------------------------------------------------ course / lesson
    def test_course_opens_and_navigates(self):
        from keycap_gambit_gui.scenes import learn
        learn.open_learn(self.app)
        self.frames(90)
        sc = self.app.scene
        self.assertIsInstance(sc, learn.CourseScene)
        self.assertEqual(sc.index, 0)
        sc.on_key("RIGHT", None)
        self.assertEqual(sc.index, 1)
        sc.open(1)                                   # locked: stays
        self.frames(5)
        self.assertIsInstance(self.app.scene, learn.CourseScene)
        sc.on_key("TAB", None)
        sc.on_key("BTAB", None)
        sc.on_mouse("move", sc.pos[0], 0)
        self.assertEqual(sc.index, 0)
        self.frames(10)
        sc.on_key("ESC", None)
        self.frames(90)
        from keycap_gambit_gui.scenes.menu import MenuScene
        self.assertIsInstance(self.app.scene, MenuScene)
        self.assertEqual(self.app.scene.selected, "learn")

    def test_complete_lesson_writes_save(self):
        from keycap_gambit_gui.scenes.lesson import LessonScene
        sc = LessonScene(self.app, 0, random.Random(1))
        self.go(sc)
        sc.on_key("ENTER", None)
        self.assertEqual(sc.state, "drill")
        t = 100.0
        for _n in range(len(sc.texts)):
            if sc.state == "between":
                sc.on_key("ENTER", None)
            text = sc.drills[-1].text
            sc.type_char("ñ" if text[0] != "ñ" else "q", t)       # one wrong key
            for ch in text:
                t += 0.12                                          # 100 wpm
                sc.type_char(ch, t)
            self.frames(2)
        self.assertEqual(sc.state, "result")
        rec = self.app.save["lessons"][TR.LESSONS[0].id]
        self.assertEqual(rec["stars"], sc.result.stars)
        self.assertGreaterEqual(rec["stars"], 2)
        self.assertGreater(rec["wpm"], 50)
        self.assertLess(rec["acc"], 100)
        self.frames(120)                                           # stars pop
        sc.on_text("r")
        self.frames(80)
        self.assertIsInstance(self.app.scene, LessonScene)
        self.assertEqual(self.app.scene.index, 0)
        from keycap_gambit.practice import lesson_unlocked
        self.assertTrue(lesson_unlocked(self.app, 1))

    def test_failed_lesson_saves_nothing(self):
        from keycap_gambit_gui.scenes.lesson import LessonScene, simulate
        sc = LessonScene(self.app, 2, random.Random(2))
        self.go(sc)
        simulate(sc, cps=4, wrong_every=2)
        self.assertEqual(sc.state, "result")
        self.assertEqual(sc.result.stars, 0)
        self.assertNotIn(TR.LESSONS[2].id, self.app.save["lessons"])
        self.frames(60)

    def test_lesson_toggle_keyboard_and_escape(self):
        from keycap_gambit_gui.scenes.learn import CourseScene
        from keycap_gambit_gui.scenes.lesson import LessonScene, simulate
        sc = LessonScene(self.app, 4, random.Random(3))
        self.go(sc)
        simulate(sc, drills=1, upto=5, wrong_every=3)
        self.frames(10)
        before = self.app.save["practice"]["show_kb"]
        sc.on_key("TAB", None)
        self.assertNotEqual(before, self.app.save["practice"]["show_kb"])
        self.frames(5)
        sc.on_key("TAB", None)
        sc.on_key("ESC", None)
        self.frames(90)
        self.assertIsInstance(self.app.scene, CourseScene)
        self.assertEqual(self.app.scene.index, 4)

    # ------------------------------------------------------------ type freely
    def test_setup_cycles_modes(self):
        from keycap_gambit_gui.scenes import free
        free.open_free(self.app)
        self.frames(90)
        sc = self.app.scene
        self.assertIsInstance(sc, free.FreeSetupScene)
        p = self.app.save["practice"]
        seen = []
        sc.i = 0
        for _ in range(3):
            sc.on_key("RIGHT", None)
            seen.append(p["free_kind"])
            self.frames(3)
        self.assertEqual(sorted(seen), ["text", "time", "words"])
        p["free_kind"] = "time"
        sc.change_kind(to="time")
        sc.rows = sc._rows()
        self.assertIn("amount", sc.rows)
        sc.i = sc.rows.index("amount")
        old = p["test_time"]
        sc.on_key("RIGHT", None)
        self.assertNotEqual(old, p["test_time"])
        sc.change_kind(to="text")
        self.assertIn("accents", sc.rows)
        sc.i = sc.rows.index("caps")
        caps = p["text_caps"]
        sc.on_text(" ")
        self.assertNotEqual(caps, p["text_caps"])
        self.frames(5)
        sc.on_key("ENTER", None)
        self.frames(90)
        self.assertIsInstance(self.app.scene, free.TypingScene)
        self.assertEqual(self.app.scene.cfg["kind"], "text")
        self.app.scene.on_key("ESC", None)                   # nothing typed: back to setup
        self.frames(90)
        self.assertIsInstance(self.app.scene, free.FreeSetupScene)
        self.app.scene.on_key("ESC", None)
        self.frames(90)
        self.assertEqual(self.app.scene.selected, "free")

    def test_timed_test_saves_pb_and_history(self):
        from keycap_gambit_gui.scenes import free
        from keycap_gambit_gui.scenes.school_common import pb_key
        cfg = {"kind": "test", "mode": "time", "amount": 15, "punct": False, "lang": "es"}
        sc = free.TypingScene(self.app, cfg, random.Random(4))
        self.go(sc)
        s = sc.session
        t0 = sc.now
        k = 0
        for w in s.words[:30]:
            for ch in w + " ":
                sc.type_char(ch, t0 + k * 0.1)
                k += 1
        self.assertFalse(sc.done)
        self.frames(16 * 60)                                   # the clock runs out
        self.assertTrue(sc.done)
        self.frames(80)
        self.assertIsInstance(self.app.scene, free.ResultScene)
        pb = self.app.save["pbs"][pb_key(cfg)]
        self.assertGreater(pb["wpm"], 20)
        hist = self.app.save["history"]
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[-1]["mode"], "time")
        self.assertTrue(self.app.scene.new_pb)
        self.assertGreater(self.app.save["stats"]["words"], 0)
        self.frames(100)
        self.app.scene.on_key("TAB", None)
        self.frames(90)
        self.assertIsInstance(self.app.scene, free.TypingScene)

    def test_word_test_and_endless_text(self):
        from keycap_gambit_gui.scenes import free
        cfg = {"kind": "test", "mode": "words", "amount": 10, "punct": True, "lang": "en"}
        sc = free.TypingScene(self.app, cfg, random.Random(5))
        self.go(sc)
        sc.on_key("BACKSPACE", None)
        free.simulate(sc, 10, cps=6)
        self.assertTrue(sc.done)
        self.frames(80)
        self.assertIsInstance(self.app.scene, free.ResultScene)
        cfg = {"kind": "text", "caps": False, "punct": False, "accents": False, "lang": "es"}
        sc = free.TypingScene(self.app, cfg, random.Random(6))
        self.go(sc)
        free.simulate(sc, 80, cps=7, wrong_every=31)          # streams more text as you go
        self.assertGreater(len(sc.session.words), 80)
        self.assertFalse(sc.done)
        sc.on_key("CTRL_W", None)
        self.frames(5)
        sc.on_key("ESC", None)                                  # endless: Esc finishes
        self.assertTrue(sc.done)
        self.frames(80)
        self.assertIsInstance(self.app.scene, free.ResultScene)
        self.assertEqual(self.app.save["history"][-1]["kind"], "text")

    # ------------------------------------------------------------ stats / harness scenes
    def test_stats_and_debug_scenes_draw(self):
        from keycap_gambit_gui import scenes
        from keycap_gambit_gui.scenes import stats
        stats.open_stats(self.app)
        self.frames(100)
        self.assertIsInstance(self.app.scene, stats.StatsScene)
        names = ["learn", "lesson", "lesson_drill", "lesson_between", "lesson_result", "lesson_fail", "free",
                 "free_text", "free_time", "free_words", "typing", "typing_words", "typing_text", "free_result",
                 "free_result_nopb", "stats"]
        dbg = scenes.debug_scenes()
        for n in names:
            self.assertIn(n, dbg)
            self.go(dbg[n](self.app))
            self.frames(30)

    def test_corrupted_save_entries_do_not_crash(self):
        from keycap_gambit_gui import scenes
        save = self.app.save
        save["pbs"] = {"time30": {}, "time:30:es:0": None, "words:25:es:0": {"wpm": "x"}, "ok": 5}
        save["history"] = [None, 3, {"kind": "test"}, {"kind": "test", "wpm": 50.0, "acc": 90.0}]
        save["lessons"] = {"f_j": None, "d_k": {"stars": "3"}, "s_l": 7}
        save["stats"]["words"] = None
        dbg = scenes.debug_scenes()
        for n in ("learn", "free_time", "free_text", "stats", "lesson"):
            self.go(dbg[n](self.app))
            self.frames(40)
        from keycap_gambit_gui.scenes import free
        cfg = {"kind": "test", "mode": "words", "amount": 10, "punct": False, "lang": "es"}
        sc = free.TypingScene(self.app, cfg, random.Random(7))
        self.go(sc)
        free.simulate(sc, 10, cps=5)
        self.assertTrue(sc.done)
        self.frames(60)

    def test_strings_in_every_language(self):
        from keycap_gambit_gui.i18n import G, UI_LANGS, set_lang, tg
        keys = [k for k in G if k.startswith("sc.")]
        self.assertGreater(len(keys), 20)
        for lang in UI_LANGS:
            set_lang(lang)
            for k in keys:
                self.assertTrue(tg(k, n=1, d=1))
        set_lang("es")


if __name__ == "__main__":
    unittest.main()
