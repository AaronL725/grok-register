"""Offline regressions for legacy TXT record separators."""

import json
import tempfile
import unittest
from pathlib import Path

from account_outputs import append_account_line, ensure_account_line, replace_account_session, retry_pending_file, queue_unsaved_account
from storage.database import Database
from storage.legacy_import import import_legacy_accounts


class LegacyRecordBoundaryTests(unittest.TestCase):
    def test_append_paths_keep_existing_records_separate(self):
        first = b"first@example.test----pw1----first"
        second = b"second@example.test----pw2----second"
        for ending in (b"", b"\n", b"\r\n", b"\r"):
            for writer in ("append", "ensure", "replace", "pending"):
                with self.subTest(ending=ending, writer=writer), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    target = root / "accounts.txt"
                    target.write_bytes(first + ending)
                    if writer == "append":
                        append_account_line(target, "second@example.test", "pw2", "second")
                    elif writer == "ensure":
                        ensure_account_line(target, "second@example.test", "pw2", "second")
                    elif writer == "replace":
                        replace_account_session(target, "second@example.test", "pw2", "old", "second")
                    else:
                        pending = root / "accounts.txt.pending.jsonl"
                        pending.write_text(json.dumps({
                            "email": "second@example.test", "password": "pw2", "sso": "second",
                        }) + "\n", encoding="utf-8")
                        result = retry_pending_file(pending)
                        self.assertEqual(result["restored"], 1)
                        self.assertFalse(pending.exists())

                    self.assertEqual(target.read_bytes(), first + (ending or b"\n") + second + b"\n")
                    db = Database(root / "accounts.sqlite3")
                    summary = import_legacy_accounts(db, target)
                    self.assertEqual(summary.imported, 2)
                    self.assertEqual(summary.malformed, 0)
                    self.assertEqual(db.account_count(), 2)

    def test_update_preserves_existing_record_terminators(self):
        for ending in (b"\r", b"\n", b"\r\n"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "accounts.txt"
                second = b"second@example.test----pw2----second\n"
                target.write_bytes(b"first@example.test----old----first" + ending + second)
                ensure_account_line(target, "first@example.test", "new", "first")
                self.assertEqual(target.read_bytes(), b"first@example.test----new----first" + ending + second)

    def test_jsonl_append_preserves_existing_record(self):
        for ending in (b"", b"\n", b"\r\n", b"\r"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "accounts.txt"
                pending = Path(str(target) + ".pending.jsonl")
                first = {"email": "first@example.test", "sso": "first"}
                second = {"email": "second@example.test", "sso": "second"}
                pending.write_bytes(json.dumps(first).encode("utf-8") + ending)
                queue_unsaved_account(target, second, "fixture")
                rows = [json.loads(line) for line in pending.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0], first)
                self.assertEqual(rows[1]["email"], second["email"])

    def test_append_to_empty_file_has_no_leading_separator(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "accounts.txt"
            for exists in (False, True):
                with self.subTest(exists=exists):
                    if exists:
                        target.write_bytes(b"")
                    append_account_line(target, "first@example.test", "pw1", "first")
                    self.assertEqual(target.read_bytes(), b"first@example.test----pw1----first\n")


if __name__ == "__main__":
    unittest.main()
