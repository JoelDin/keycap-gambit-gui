"""The roguelike, headless: a full hand, the count, cash out, the shop, save & leave, continue,
abandon. No display, no audio device, no GPU (soft renderer)."""

import argparse
import os
import tempfile
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["KG_NO_MUSIC_RENDER"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
_TMP = tempfile.mkdtemp(prefix="kg-test-run-")
os.environ["KG_SAVE"] = os.path.join(_TMP, "save.json")

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((64, 64))

from keycap_gambit.engine import Run, TypingSession  # noqa: E402

from keycap_gambit_gui import scenes  # noqa: E402
from keycap_gambit_gui.app import App  # noqa: E402
from keycap_gambit_gui.scenes import run_select  # noqa: E402
from keycap_gambit_gui.scenes.run_blind import BlindSelectScene  # noqa: E402
from keycap_gambit_gui.scenes.run_cashout import CashOutScene  # noqa: E402
from keycap_gambit_gui.scenes.run_pause import PauseOverlay  # noqa: E402
from keycap_gambit_gui.scenes.run_play import PlayScene  # noqa: E402
from keycap_gambit_gui.scenes.run_select import KeyboardSelectScene  # noqa: E402
from keycap_gambit_gui.scenes.run_shop import ShopScene  # noqa: E402


def make_app(**kw):
    path = os.path.join(_TMP, f"save-{kw.pop('name', 'x')}.json")
    if os.path.exists(path):
        os.remove(path)
    os.environ["KG_SAVE"] = path
    ns = argparse.Namespace(lang="es", mute=True, soft=True, unlock_all=False, seed=11, debug_scene=None,
                            fullscreen=False)
    app = App(ns, headless=True, size=(320, 180), prefer="soft")
    app.save["ui_lang"] = "es"
    return app


def pump(app, frames=60):
    for _ in range(frames):
        app.step(1 / 60)


def until(app, cond, limit=900):
    for _ in range(limit):
        if cond():
            return True
        app.step(1 / 60)
    return cond()


def key(app, name):
    k = {"ENTER": pygame.K_RETURN, "ESC": pygame.K_ESCAPE, "TAB": pygame.K_TAB,
         "BACKSPACE": pygame.K_BACKSPACE}[name]
    app.inject(pygame.event.Event(pygame.KEYDOWN, key=k, scancode=0, mod=0, unicode=""))
    app.step(1 / 60)


def text(app, s, every=3):
    for ch in s:
        app.inject(pygame.event.Event(pygame.TEXTINPUT, text=ch))
        pump(app, every)


class TestRunFlow(unittest.TestCase):
    def test_full_run_flow(self):
        app = make_app(name="flow")
        run_select.open_play(app)
        self.assertTrue(until(app, lambda: isinstance(app.scene, KeyboardSelectScene)))
        key(app, "ENTER")
        self.assertIsNotNone(app.run)
        app.run.target_scale = 0.0001          # an easy blind so the hand wins
        self.assertTrue(until(app, lambda: isinstance(app.scene, BlindSelectScene)))
        self.assertEqual(app.save.saved_run()["phase"], "blind")
        key(app, "ENTER")
        self.assertTrue(until(app, lambda: isinstance(app.scene, PlayScene)))
        play = app.scene
        self.assertEqual(play.state, "ready")
        # Tab discards before starting
        words0 = list(play.session.words)
        disc = app.run.discards_left
        key(app, "TAB")
        self.assertEqual(app.run.discards_left, disc - 1)
        self.assertNotEqual(words0, play.session.words)
        # type the whole hand
        text(app, " ".join(play.session.words), every=2)
        self.assertIn(play.state, ("scoring", "total", "result"))
        self.assertEqual(app.save.saved_run()["phase"], "play")
        self.assertIsNone(app.save.saved_run()["hand"])
        key(app, "ENTER")                           # speed up the count
        self.assertTrue(until(app, lambda: play.state == "result"))
        self.assertEqual(play.outcome, "won")
        self.assertGreater(app.run.score, 0)
        self.assertEqual(len(play.rows), len(play.breakdown.steps))
        pump(app, 30)
        key(app, "ENTER")
        self.assertTrue(until(app, lambda: isinstance(app.scene, CashOutScene)))
        cash = app.scene
        self.assertEqual(app.save.saved_run()["phase"], "shop")
        key(app, "ENTER")                           # skip the printing
        self.assertTrue(cash.done)
        key(app, "ENTER")
        self.assertTrue(until(app, lambda: isinstance(app.scene, ShopScene)))
        shop = app.scene
        run = app.run
        run.money = 60
        gi = next(i for i, it in enumerate(shop.shop.items) if it["kind"] == "gadget")
        gid = shop.shop.items[gi]["id"]
        shop.buy(gi)
        self.assertTrue(run.has(gid))
        si = next(i for i, it in enumerate(shop.shop.items) if it["kind"] == "switch")
        sid = shop.shop.items[si]["id"]
        shop.buy(si)
        self.assertEqual(shop.installing, si)
        app.inject(pygame.event.Event(pygame.TEXTINPUT, text="t"))
        pump(app, 2)
        self.assertEqual(run.switches.get("t"), sid)
        self.assertIsNone(shop.installing)
        snap = app.save.saved_run()
        self.assertEqual(snap["phase"], "shop")
        self.assertTrue(snap["shop"]["items"][gi]["sold"])
        # sell it back
        money = run.money
        shop.sell(run.gadgets.index(run.gadget(gid)))
        self.assertGreater(run.money, money)
        shop.leave_shop()
        self.assertTrue(until(app, lambda: isinstance(app.scene, BlindSelectScene)))
        self.assertEqual(app.run.blind_idx, 1)
        key(app, "ENTER")
        self.assertTrue(until(app, lambda: isinstance(app.scene, PlayScene)))
        play = app.scene
        words = list(play.session.words)
        typed = words[0] + " " + words[1][:2]
        text(app, typed)
        pump(app, 30)
        # pause -> save & go to menu
        key(app, "ESC")
        self.assertIsInstance(app.top, PauseOverlay)
        app.top.act("menu")
        self.assertIsNone(app.run)
        snap = app.save.saved_run()
        self.assertEqual(snap["phase"], "play")
        hand = snap["hand"]
        self.assertEqual(set(hand), {"session", "display", "track"})
        self.assertEqual(hand["session"]["words"], words)
        self.assertEqual(hand["session"]["typed"][:2], [words[0], words[1][:2]])
        el = hand["session"]["elapsed"]
        self.assertIsNotNone(el)
        self.assertTrue(until(app, lambda: type(app.scene).__name__ == "MenuScene"))
        pump(app, 120)                               # time in the menu doesn't count
        # continue run: the same hand, same typed text, clock stopped
        scenes.continue_run(app)
        self.assertTrue(until(app, lambda: isinstance(app.scene, PlayScene)))
        play = app.scene
        self.assertEqual(play.session.words, words)
        self.assertEqual(play.session.typed[:2], [words[0], words[1][:2]])
        self.assertEqual(play.session.idx, 1)
        self.assertEqual(play.state, "typing")
        self.assertAlmostEqual(play.session.elapsed(play.now), el, places=3)
        pump(app, 60)
        self.assertAlmostEqual(play.session.elapsed(play.now), el, places=3)   # still frozen
        text(app, words[1][2:3], every=1)
        pump(app, 30)
        self.assertGreater(play.session.elapsed(play.now), el)                  # runs again
        # abandon (asks first)
        runs = app.save["stats"]["runs"]
        key(app, "ESC")
        pause = app.top
        pause.act("abandon")
        self.assertIsNotNone(app.save.saved_run())
        pause.act("abandon")
        self.assertIsNone(app.save.saved_run())
        self.assertIsNone(app.run)
        self.assertEqual(app.save["stats"]["runs"], runs + 1)
        app.close()

    def test_snapshot_shared_with_terminal(self):
        """A hand saved by the GUI restores through the engine exactly like the terminal does."""
        app = make_app(name="snap")
        app.run = Run("redmech", "es", seed=3)
        play = PlayScene(app)
        for ch in play.session.words[0] + " " + play.session.words[1][:3]:
            play.typing(ch)
        app.now += 4.0                                # 4 s of typing on the typing clock
        play.save_point()
        snap = app.save.saved_run()
        self.assertEqual(set(snap), {"phase", "run", "shop", "hand"})
        r2 = Run.from_dict(snap["run"])
        s2 = TypingSession.from_dict(snap["hand"]["session"])
        self.assertEqual(s2.words, play.session.words)
        self.assertEqual(s2.typed, play.session.typed)
        r2.restore_hand_tracking(snap["hand"]["track"])
        self.assertEqual(r2.hand_tracking(), app.run.hand_tracking())
        self.assertAlmostEqual(snap["hand"]["session"]["elapsed"], 4.0, delta=0.05)
        app.close()

    def test_game_over_and_boss(self):
        app = make_app(name="over")
        app.run = Run("office", "es", seed=5)
        app.run.blind_idx = 2
        app.run.bosses[1] = {"id": "perfectionist", "effects": ["perfectionist"]}
        app.goto(PlayScene(app), "cut")
        play = app.scene
        self.assertTrue(play.session.sudden_death)
        app.run.hands_left = 1
        app.run.start_blind = lambda: None
        w = play.session.words[0]
        bad = "x" if w[1] != "x" else "q"
        text(app, w[0] + bad, every=1)
        self.assertEqual(play.state, "typing")                     # one slip: two left
        self.assertEqual(play.session.slips_left(), 2)
        text(app, bad + bad, every=1)                              # the third slip ends the hand
        self.assertNotIn(play.state, ("ready", "typing"))
        key(app, "ENTER")
        self.assertTrue(until(app, lambda: play.state == "result"))
        self.assertEqual(play.outcome, "lost")
        if play.outcome == "lost":
            pump(app, 30)
            key(app, "ENTER")
            self.assertTrue(until(app, lambda: type(app.scene).__name__ == "GameOverScene"))
            self.assertIsNone(app.save.saved_run())
            over = app.scene
            key(app, "ENTER")                          # too early: a stray key can't skip the screen
            self.assertIs(app.scene, over)
            pump(app, 50)
            key(app, "ENTER")
            self.assertTrue(until(app, lambda: type(app.scene).__name__ == "MenuScene"))
        app.close()

    def test_every_debug_scene_draws(self):
        names = [n for n in scenes.debug_scenes() if n.startswith("run_")]
        self.assertGreaterEqual(len(names), 15)
        for lang in ("es", "en"):
            for name in names:
                app = make_app(name=f"dbg-{name}")
                from keycap_gambit_gui.i18n import set_lang
                set_lang(lang)
                app.goto(scenes.debug_scenes()[name](app), "cut")
                pump(app, 40)
                app.close()


if __name__ == "__main__":
    unittest.main()
