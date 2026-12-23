# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline tests for single-file release checks. No executable fixtures."""
from contextlib import redirect_stderr
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.file = self.folder / "qr-login-winui-x64.zip"
        self.file.write_bytes(b"fixture")

    def test_published_mode_ignores_forged_local_checksums(self):
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        (self.folder / "SHA256SUMS").write_text(f"{digest}  {self.file.name}\n")
        result = subprocess.run([sys.executable, str(ROOT / "tools/verify.py"),
                                 "--published", str(self.file)], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Checksum mismatch", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_known_file_and_changed_contents(self):
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        with patch.dict(verify.PUBLISHED, {self.file.name: ("test", digest)}):
            self.assertEqual(verify.check_download(self.file), ("test", digest))
            self.file.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                verify.check_download(self.file)

    def test_unknown_filename(self):
        with self.assertRaisesRegex(ValueError, "Unknown download"):
            verify.check_download(self.file.rename(self.folder / "unrelated.zip"))

    def test_helper_warning_survives_matching_digest(self):
        helper = self.file.rename(self.folder / verify.WINDOWS)
        digest = hashlib.sha256(helper.read_bytes()).hexdigest()
        with patch.dict(verify.PUBLISHED, {helper.name: ("test", digest)}):
            output = io.StringIO()
            with redirect_stderr(output):
                verify.check_download(helper)
            self.assertIn("Bkav", output.getvalue())
            self.assertNotIn(str(ROOT), output.getvalue())

    def test_missing_file_does_not_disclose_path(self):
        self.file.unlink()
        result = subprocess.run([sys.executable, str(ROOT / "tools/verify.py"),
                                 "--published", str(self.file)], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(str(self.folder), result.stderr)


if __name__ == "__main__":
    unittest.main()
