"""Unit tests for Smart File Organizer."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from organizer.cli import main
from organizer.core import find_duplicates, organize_directory, undo_last_organize


class TestSmartFileOrganizer(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_organize_by_type_and_undo(self) -> None:
        (self.root / "photo.png").write_bytes(b"pngdata")
        (self.root / "report.pdf").write_bytes(b"pdfdata")
        (self.root / "script.py").write_text("print('hi')", encoding="utf-8")
        (self.root / "notes.unknown").write_text("misc", encoding="utf-8")

        report = organize_directory(self.root, mode="type", dry_run=False)
        self.assertEqual(report.moved_count, 4)
        self.assertTrue((self.root / "Images" / "photo.png").exists())
        self.assertTrue((self.root / "Documents" / "report.pdf").exists())
        self.assertTrue((self.root / "Code" / "script.py").exists())
        self.assertTrue((self.root / "Other" / "notes.unknown").exists())

        restored = undo_last_organize(self.root)
        self.assertEqual(restored, 4)
        self.assertTrue((self.root / "photo.png").exists())
        self.assertFalse((self.root / "Images").exists())

    def test_dry_run_does_not_move_files(self) -> None:
        sample = self.root / "archive.zip"
        sample.write_bytes(b"PK\x03\x04")

        report = organize_directory(self.root, mode="type", dry_run=True)
        self.assertEqual(report.moved_count, 1)
        self.assertTrue(sample.exists())
        self.assertFalse((self.root / "Archives").exists())

    def test_name_collision_resolution(self) -> None:
        (self.root / "Documents").mkdir()
        (self.root / "Documents" / "readme.txt").write_text("existing", encoding="utf-8")
        (self.root / "readme.txt").write_text("incoming", encoding="utf-8")

        report = organize_directory(self.root, mode="type")
        self.assertEqual(report.moved_count, 1)
        self.assertTrue((self.root / "Documents" / "readme.txt").exists())
        self.assertTrue((self.root / "Documents" / "readme (1).txt").exists())

    def test_find_duplicates(self) -> None:
        (self.root / "a.txt").write_text("same content", encoding="utf-8")
        sub = self.root / "nested"
        sub.mkdir()
        (sub / "b.txt").write_text("same content", encoding="utf-8")
        (self.root / "unique.txt").write_text("different", encoding="utf-8")

        dups = find_duplicates(self.root)
        self.assertEqual(len(dups), 1)
        group = next(iter(dups.values()))
        self.assertEqual(len(group), 2)

    def test_cli_organize_and_duplicates(self) -> None:
        (self.root / "song.mp3").write_bytes(b"1234")
        (self.root / "song_copy.mp3").write_bytes(b"1234")

        self.assertEqual(main(["duplicates", str(self.root)]), 0)
        self.assertEqual(main(["organize", str(self.root), "--dry-run"]), 0)
        self.assertEqual(main(["organize", str(self.root), "--mode", "date"]), 0)
        self.assertEqual(main(["undo", str(self.root)]), 0)


if __name__ == "__main__":
    unittest.main()
