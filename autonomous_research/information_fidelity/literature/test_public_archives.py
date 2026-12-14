"""Offline checks against the pinned BenchGuard archive, in disposable directories."""
import shutil
from pathlib import Path
import tempfile
import unittest

from public_archives import BG_ROOT, CACHE, prepare_benchguard, safe_relative


class ArchivePreparation(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.cache = Path(scratch.name).resolve()
        shutil.copyfile(CACHE / "benchguard.zip", self.cache / "benchguard.zip")

    def test_fresh_unpack_and_rerun(self):
        first = prepare_benchguard(self.cache, False)
        second = prepare_benchguard(self.cache, False)
        self.assertEqual(first, second)
        paths = sorted(p for p in (self.cache / "benchguard-src").rglob("*") if p.is_file())
        self.assertEqual(len(paths), 56)
        self.assertEqual(len(first["verified_files"]), len(paths))

    def test_modified_source_is_preserved(self):
        prepare_benchguard(self.cache, False)
        source = self.cache / "benchguard-src/src/benchguard/agent/runner.py"
        source.write_bytes(b"temporary edited source")
        with self.assertRaises(ValueError):
            prepare_benchguard(self.cache, False)
        self.assertEqual(source.read_bytes(), b"temporary edited source")

    def test_incorrect_archive_stops_before_unpack(self):
        archive = self.cache / "benchguard.zip"
        with archive.open("ab") as output:
            output.write(b"test")
        with self.assertRaises(ValueError):
            prepare_benchguard(self.cache, False)
        self.assertFalse((self.cache / "benchguard-src").exists())

    def test_nonportable_member_names_rejected(self):
        for name in ("../outside", "C:/temp", "con", "file.", "/absolute", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_relative(f"{BG_ROOT}/{name}")


if __name__ == "__main__":
    unittest.main()
