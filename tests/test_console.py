"""Offline checks. A disposable Git fixture never modifies the project checkout."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from console.lab import CASES, challenge
from console.tools import COMMANDS, compare, console_graph, draft, parse_diff
from console.ui import PAGES, Screen, render


class ConsoleTests(unittest.TestCase):
    def test_repair_matrix(self):
        self.assertEqual(len(CASES), 3)
        for i, attempts in enumerate([9, 4, 4]):
            for policy in range(3):
                with self.subTest(case=i, policy=policy):
                    result = challenge(i, policy)
                    self.assertEqual(result["attempts"], attempts)
                    self.assertEqual(result["repair_calls"], 4)
                    self.assertEqual(result["repairs"], [[True, False], [False, True]])
                    self.assertEqual(result["split"], policy == 0 or (policy == 2 and i != 0))
                    a, b = result["witnesses"]
                    self.assertNotEqual(a["label"], b["label"])
                    self.assertEqual(a["feature"] == b["feature"], result["collision"])

    def test_navigation_and_reading(self):
        state = Screen()
        self.assertEqual(len(PAGES), 6)
        for number in range(1, 6):
            state.handle("TAB")
            self.assertEqual(state.page, number)
        self.assertTrue(state.docs)
        state.handle("ENTER")
        self.assertEqual(state.book, 0)
        self.assertIn("README.md", state.detail())
        state.handle("ESC")
        self.assertIsNone(state.book)
        state.handle("TAB")
        self.assertEqual(state.page, 0)
        state.handle("ENTER")
        self.assertTrue(state.result["split"])
        state.handle("p")
        self.assertFalse(state.result["collision"])
        state.handle("q")
        self.assertTrue(state.done)

    def test_plain_viewports(self):
        state = Screen()
        self.assertIn("Resize", render(state, 55, 15, False)[0])
        for page in range(len(PAGES)):
            state.go(page)
            for width, height in [(56, 16), (77, 25), (100, 30)]:
                with self.subTest(page=page, width=width):
                    lines = render(state, width, height, False)
                    self.assertLessEqual(len(lines), height)
                    self.assertNotIn("\x1b", "".join(lines))
                    self.assertLess(max(map(len, lines)), width)

    def test_all_drafts_stay_local(self):
        fields = dict(file="result.json", incident="00000000-0000-4000-8000-000000000001",
                      app="demo_orders", policy="demo_v1")
        state = Screen()
        state.handle("3")
        with patch("subprocess.run", side_effect=AssertionError("unexpected process")):
            for index in range(len(COMMANDS)):
                state.handle("ENTER")
                for field in list(state.fields):
                    for key in fields[field]:
                        state.handle(key)
                    state.handle("ENTER")
                self.assertEqual(state.preview, draft(index, fields))
                self.assertNotIn("{", state.preview)
                state.handle("DOWN")

    def test_invalid_drafts_and_cancel(self):
        for title, values in (("Start recorder", {"app": "demo & bad"}),
                              ("Export test", {"file": "../a.json"}),
                              ("Inspect incident", {"incident": "not-a-uuid"})):
            index = next(i for i, cmd in enumerate(COMMANDS) if cmd[0] == title)
            with self.assertRaises(ValueError):
                draft(index, values)
        state = Screen()
        state.handle("2")
        for key in ["ENTER", "q", "ESC"]:
            state.handle(key)
        self.assertFalse(state.done)
        self.assertFalse(state.buffer or state.fields or state.values)
        state.handle("3")
        state.row = next(i for i, cmd in enumerate(COMMANDS) if cmd[0] == "Start recorder")
        for key in ["ENTER", "a", "\u00e9", "ENTER"]:
            state.handle(key)
        self.assertFalse(state.preview)
        self.assertIn("Invalid app", state.notice)

    def test_source_map(self):
        graph = console_graph()
        self.assertIn(("console.lab", "console.ui"), graph["console.lab"])
        self.assertEqual(graph["btm_tui"], [])

    def test_diff_display(self):
        self.assertEqual(parse_diff(b"M\0name\n\x1b\0"), [("M", "name??")])
        with self.assertRaises(ValueError):
            parse_diff(b"R100\0old\0")
        with self.assertRaises(ValueError):
            compare("--option", "HEAD")

    @unittest.skipUnless(shutil.which("git"), "Git unavailable")
    def test_git_comparison(self):
        clean = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, clean, clear=True):
            root = Path(tmp)
            def git(*args):
                subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                                "-c", "core.hooksPath=" + str(root / "no-hooks"), *args],
                               cwd=root, capture_output=True, check=True, timeout=10)

            git("init", "--quiet")
            for name in ["old", "edit", "gone"]:
                (root / name).write_text(name, encoding="utf-8")
            git("add", "-A")
            git("commit", "-m", "before")
            (root / "old").rename(root / "new name")
            (root / "edit").write_text("changed", encoding="utf-8")
            (root / "gone").unlink()
            git("add", "-A")
            git("commit", "-m", "after")
            self.assertCountEqual(compare("HEAD~1", "HEAD", root)[2],
                                  [("M", "edit"), ("D", "gone"), ("R", "old -> new name")])
            self.assertEqual(compare("HEAD", "HEAD", root)[2], [])
            with self.assertRaises(ValueError):
                compare("missing", "HEAD", root)


if __name__ == "__main__":
    unittest.main()
