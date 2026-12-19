"""Regression tests for bin/geminiwatch.

The README installs the tool by symlinking bin/geminiwatch into a
directory on PATH, so the launcher must resolve that symlink to find
the project root instead of looking for src/ next to the link.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = PROJECT_ROOT / "bin" / "geminiwatch"


class GeminiwatchBinTest(unittest.TestCase):
    def run_launcher(self, launcher):
        return subprocess.run(
            ["bash", str(launcher), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_runs_directly(self):
        result = self.run_launcher(LAUNCHER)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Monitor Gemini CLI usage", result.stdout)

    def test_runs_through_absolute_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "geminiwatch"
            link.symlink_to(LAUNCHER)
            result = self.run_launcher(link)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Monitor Gemini CLI usage", result.stdout)

    def test_runs_through_relative_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "geminiwatch"
            link.symlink_to(os.path.relpath(LAUNCHER, tmp))
            result = self.run_launcher(link)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Monitor Gemini CLI usage", result.stdout)


if __name__ == "__main__":
    unittest.main()
