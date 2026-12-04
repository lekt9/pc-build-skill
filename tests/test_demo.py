"""The demo command replays the fixture and does not spawn Unbrowse."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def test_demo_prints_the_labelled_example(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "pcbuild", "demo", "--json"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["example_label"], "Example from 3 Dec 2026")
        self.assertEqual(payload["totals"]["used_gpu"], 2904)
        self.assertEqual(payload["totals"]["new_gpu"], 3087)
        parts = {line["part"]: line for line in payload["lines"]}
        self.assertEqual(parts["GPU"]["condition"], "used")
        self.assertEqual(parts["GPU"]["source"], "Carousell")
        self.assertTrue(payload["posts"][0]["titles_only"])
        self.assertTrue(any(timing["ms"] == 4100 and timing["recorded"] for timing in payload["timings"]))

    def test_help_title_is_the_use_case(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "pcbuild", "--help"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PC Build Skill: best-value PC builds in seconds.", proc.stdout)
        self.assertIn("Powered by Unbrowse (unbrowse.ai).", proc.stdout)
        description = proc.stdout.split("positional arguments:", 1)[0]
        self.assertNotIn("Unbrowse", description)

    def test_dry_run_learn_has_no_pages_batch(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "pcbuild", "learn", "--dry-run"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        steps = json.loads(proc.stdout)
        self.assertTrue(all("pages" not in step for step in steps))
        self.assertIn("resources[type]=product", steps[0]["url"])


if __name__ == "__main__":
    unittest.main()
