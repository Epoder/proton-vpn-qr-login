# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep download links and scan reports aligned with the release verifier."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import PUBLISHED


class ReleaseDocumentationTests(unittest.TestCase):
    def test_release_links_point_to_the_correct_tag(self):
        downloads = set()
        for path in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
            links = re.findall(r"/releases/download/([^/]+)/([^)\s]+)", path.read_text(encoding="utf-8"))
            for tag, filename in links:
                with self.subTest(page=path.name, file=filename):
                    if filename == "SHA256SUMS":
                        self.assertIn(tag, {release for release, _ in PUBLISHED.values()})
                    else:
                        self.assertIn(filename, PUBLISHED)
                        self.assertEqual(tag, PUBLISHED[filename][0])
                        downloads.add(filename)
        self.assertIn("qr-login-winui-x64.zip", downloads)
        self.assertIn("qr-login-linux.zip", downloads)

    def test_reports_link_to_the_published_bytes(self):
        reports = set()
        for page in ("scan-results.md", "winui-checks.md"):
            text = (ROOT / "docs" / page).read_text(encoding="utf-8")
            for name, digest in re.findall(
                r"\[([^]]+)\]\(https://www\.virustotal\.com/gui/file/([a-f0-9]+)/detection\)", text
            ):
                with self.subTest(file=name):
                    self.assertIn(name, PUBLISHED)
                    self.assertEqual(digest, PUBLISHED[name][1])
                    reports.add(name)
        self.assertEqual(reports, {name for name in PUBLISHED if not name.endswith("-source.zip")})

    def test_local_documentation_links_resolve(self):
        pages = [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]
        for page in pages:
            for url in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
                if "://" in url or url.startswith("mailto:"):
                    continue
                name, _, fragment = url.partition("#")
                target = (page.parent / name).resolve() if name else page
                with self.subTest(page=page.name, link=url):
                    self.assertTrue(target.is_relative_to(ROOT) and target.exists())
                    if fragment and target.suffix == ".md":
                        # The linked headings in these guides use plain words and punctuation.
                        headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE)
                        anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                        self.assertIn(fragment, anchors)


if __name__ == "__main__":
    unittest.main()
