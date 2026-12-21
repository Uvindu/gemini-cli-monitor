"""Regression tests for sync_from_gemini with malformed session files.

Incomplete session files used to break sync two ways: a message with
no session/message id was re-inserted on every sync (SQLite UNIQUE
treats NULLs as distinct), inflating totals, and one malformed entry
aborted its whole file, losing the valid messages after it.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import db  # noqa: E402


def gemini_msg(msg_id, **overrides):
    msg = {
        "type": "gemini",
        "id": msg_id,
        "timestamp": "2026-12-22T01:00:00Z",
        "model": "gemini-x",
        "tokens": {"input": 10, "output": 5, "cached": 1,
                   "thoughts": 2, "total": 18},
    }
    msg.update(overrides)
    return msg


class SyncFromGeminiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.chats = root / "gemini" / "tmp" / "proj" / "chats"
        self.chats.mkdir(parents=True)
        patcher = mock.patch.multiple(
            db,
            DB_PATH=str(root / "data" / "geminiwatch.db"),
            GEMINI_DIR=str(root / "gemini"),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def write_session(self, name, payload):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        (self.chats / name).write_text(text)

    def test_id_less_messages_are_not_reinserted_every_sync(self):
        self.write_session("session-a.json", {"messages": [gemini_msg(None)]})
        self.write_session(
            "session-b.json",
            {"sessionId": "s2", "messages": [gemini_msg(None),
                                             gemini_msg("m2")]},
        )
        self.assertEqual(db.sync_from_gemini(), 1)
        self.assertEqual(db.sync_from_gemini(), 0)
        self.assertEqual(db.sync_from_gemini(), 0)
        stats = db.get_stats()
        self.assertEqual(stats["total_requests"], 1)
        self.assertEqual(stats["total_input_tokens"], 10)

    def test_malformed_entries_do_not_lose_rest_of_file(self):
        self.write_session("session-a.json", "not json at all")
        self.write_session("session-b.json", ["not", "a", "dict"])
        self.write_session(
            "session-c.json",
            {"sessionId": "s3", "messages": "not a list"},
        )
        self.write_session(
            "session-d.json",
            {"sessionId": "s4", "messages": [
                "junk",
                gemini_msg("m1", tokens=None),
                gemini_msg("m2", tokens={"input": None, "output": float("nan"),
                                         "cached": "5"}),
                {"type": "user", "id": "u1"},
                gemini_msg("m3"),
            ]},
        )
        self.assertEqual(db.sync_from_gemini(), 3)
        rows = {row[3]: row for row in db.get_recent_requests(limit=10)}
        self.assertEqual(set(rows), {"m1", "m2", "m3"})
        # Malformed token values are stored as 0, not NULL/text.
        self.assertEqual(rows["m1"][5:10], (0, 0, 0, 0, 0))
        self.assertEqual(rows["m2"][5], 0)
        self.assertEqual(rows["m2"][6], 0)
        self.assertEqual(rows["m2"][7], 0)
        # The valid message after the malformed ones keeps its values.
        self.assertEqual(rows["m3"][5:10], (10, 5, 1, 2, 18))

    def test_normal_sync_is_idempotent(self):
        self.write_session(
            "session-a.json",
            {"sessionId": "s1", "messages": [gemini_msg("m1"),
                                             gemini_msg("m2")]},
        )
        self.assertEqual(db.sync_from_gemini(), 2)
        self.assertEqual(db.sync_from_gemini(), 0)
        self.assertEqual(db.get_stats()["total_requests"], 2)


if __name__ == "__main__":
    unittest.main()
