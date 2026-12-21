"""Regression tests for print_report with NULL fields.

Sync can insert request rows with NULL timestamp/model/token counts
from incomplete Gemini session files; the report must render those
rows (as "unknown"/0) instead of crashing.
"""

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import geminiwatch  # noqa: E402

ZERO_STATS = {
    "today_input_tokens": 0,
    "today_output_tokens": 0,
    "today_thought_tokens": 0,
    "today_cached_tokens": 0,
    "total_requests": 2,
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "total_thought_tokens": 0,
}


class PrintReportNullRowTest(unittest.TestCase):
    def run_report(self, model_counts, recent):
        out = io.StringIO()
        with mock.patch.object(geminiwatch.db, "sync_from_gemini", return_value=0), \
                mock.patch.object(geminiwatch.db, "get_stats", return_value=dict(ZERO_STATS)), \
                mock.patch.object(geminiwatch.db, "get_model_stats", return_value=model_counts), \
                mock.patch.object(geminiwatch.db, "get_recent_requests", return_value=recent), \
                contextlib.redirect_stdout(out):
            geminiwatch.print_report()
        return out.getvalue()

    def test_null_timestamp_model_and_tokens(self):
        # Row layout: id, ts, session, msg, model, in, out, cached, thought, total
        recent = [(1, None, "s", "m", None, None, None, None, None, None)]
        output = self.run_report({None: 1}, recent)
        self.assertIn("unknown", output)
        self.assertIn("0/0/0", output)

    def test_normal_row_still_renders(self):
        recent = [(2, "2026-12-22T01:00:00", "s", "m2",
                   "a-very-long-model-name-here", 1500, 20, 0, 0, 1520)]
        output = self.run_report({"gemini-x": 1}, recent)
        self.assertIn("2026-12-22 01:00:00", output)
        self.assertIn("a-very-long-model...", output)
        self.assertIn("1.5k/20/0", output)

    def test_format_tokens_none(self):
        self.assertEqual(geminiwatch.format_tokens(None), "0")


if __name__ == "__main__":
    unittest.main()
