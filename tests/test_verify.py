# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline tests for individual downloads and complete releases. No executable fixtures."""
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


class PublishedDirectoryTests(unittest.TestCase):
    """Each release has its own ZIPs and a file named SHA256SUMS."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.client = self.root / "qr-login-winui-x64.zip"
        self.source = self.root / "qr-login-winui-source.zip"
        self.manifest = self.root / "SHA256SUMS"
        self.client.write_bytes(b"client")
        self.source.write_bytes(b"source")
        self.write_manifest()
        pins = {item.name: (verify.WINUI, verify.file_digest(item))
                for item in (self.client, self.source)}
        self.enterContext(patch.dict(verify.PUBLISHED, pins))

    def write_manifest(self):
        lines = [f"{verify.file_digest(p)}  {p.name}\n" for p in (self.source, self.client)]
        self.manifest.write_bytes("".join(lines).encode("ascii"))

    def test_exact_release(self):
        self.assertEqual(verify.check_release(self.root), verify.WINUI)

    def test_missing_archive(self):
        self.source.unlink()
        with self.assertRaisesRegex(ValueError, "complete release"):
            verify.check_release(self.root)

    def test_mixed_releases(self):
        (self.root / verify.LINUX).write_bytes(b"other release")
        with self.assertRaisesRegex(ValueError, "complete release"):
            verify.check_release(self.root)

    def test_changed_zip(self):
        self.source.write_bytes(b"replacement")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            verify.check_release(self.root)

    def test_changed_zip_and_rewritten_manifest(self):
        self.source.write_bytes(b"replacement")
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
            verify.check_release(self.root)

    def test_untrusted_manifest_does_not_choose_paths(self):
        self.manifest.write_bytes(b"0" * 64 + b"  ../private.txt\n")
        with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
            verify.check_release(self.root)

    def make_symlink(self, link, target):
        try:
            link.symlink_to(target, target_is_directory=target.is_dir())
        except OSError:
            self.skipTest("Creating symlinks is unavailable")

    def test_download_symlink(self):
        target = self.client.rename(self.root / "other-file")
        self.make_symlink(self.client, target)
        with self.assertRaisesRegex(ValueError, "regular file"):
            verify.check_download(self.client)

    def test_manifest_symlink(self):
        self.manifest.unlink()
        self.make_symlink(self.manifest, self.source)
        with self.assertRaisesRegex(ValueError, "regular SHA256SUMS"):
            verify.check_release(self.root)

    def test_folder_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "download"
            self.make_symlink(link, self.root)
            with self.assertRaisesRegex(ValueError, "release folder"):
                verify.check_release(link)


if __name__ == "__main__":
    unittest.main()
