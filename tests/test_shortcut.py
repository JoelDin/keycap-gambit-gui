import json
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

from keycap_gambit_gui import shortcut


class IconTests(unittest.TestCase):
    def test_icon_files_are_well_formed(self):
        with open(shortcut._icon_file("png"), "rb") as f:
            self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
        with open(shortcut._icon_file("ico"), "rb") as f:
            data = f.read()
        zero, kind, n = struct.unpack("<HHH", data[:6])
        self.assertEqual((zero, kind), (0, 1))
        for i in range(n):
            size, off = struct.unpack("<II", data[6 + 16 * i + 8: 6 + 16 * i + 16])
            self.assertEqual(data[off:off + 4], b"\x89PNG")
            self.assertLessEqual(off + size, len(data))
        with open(shortcut._icon_file("icns"), "rb") as f:
            data = f.read()
        self.assertEqual(data[:4], b"icns")
        self.assertEqual(struct.unpack(">I", data[4:8])[0], len(data))


@unittest.skipUnless(sys.platform.startswith("linux"), "the Linux .desktop entry")
class LinuxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.tmp.name, "XDG_CURRENT_DESKTOP": "Hyprland"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def entry(self):
        with open(os.path.join(self.tmp.name, "applications", "keycap-gambit.desktop"), encoding="utf-8") as f:
            return dict(line.split("=", 1) for line in f.read().splitlines() if "=" in line)

    def test_install_refresh_uninstall(self):
        self.assertFalse(shortcut.refresh_if_stale())           # never installed: nothing to do
        made = shortcut.install()
        e = self.entry()
        self.assertEqual(e["Name"], "Keycap Gambit")
        self.assertTrue(os.path.isfile(e["Icon"]), e["Icon"])
        self.assertIn(e["Icon"], made)
        self.assertFalse(shortcut.refresh_if_stale())           # up to date
        # an upgrade with a new icon: the next start replaces it, the old file goes
        old_icon = e["Icon"]
        with mock.patch.object(shortcut, "_icon_hash", lambda: "newicon123"):
            self.assertTrue(shortcut.refresh_if_stale())
            new_icon = self.entry()["Icon"]
            self.assertTrue(new_icon.endswith("keycap-gambit-newicon123.png"))
            self.assertTrue(os.path.isfile(new_icon))
            self.assertFalse(os.path.exists(old_icon))
            with open(shortcut._state_path(), encoding="utf-8") as f:
                self.assertIn(new_icon, json.load(f)["paths"])
            gone = shortcut.uninstall()
        self.assertIn(new_icon, gone)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "applications", "keycap-gambit.desktop")))
        self.assertFalse(os.path.exists(shortcut._state_path()))

    def test_exec_quoting(self):
        self.assertEqual(shortcut._exec_quote("/usr/bin/x"), "/usr/bin/x")
        self.assertEqual(shortcut._exec_quote("/home/a b/x"), '"/home/a b/x"')
        self.assertEqual(shortcut._exec_quote('a"$b'), '"a\\"\\$b"')


if __name__ == "__main__":
    unittest.main()
