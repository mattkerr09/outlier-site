#!/usr/bin/env python3
"""Offline regression checks for meta last-modified sync, using tracked fixtures."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("meta_lastmod_sync.py").resolve()
OLD_META = b'<meta name="last-modified" content="2026-09-01">'
NEW_META = b'<meta name="last-modified" content="2026-11-20">'
PAGE = (b'<!doctype html>\r\n' + OLD_META + b'\r\n'
        b'<script type="application/ld+json">\r\n'
        b'{"datePublished":"2026-06-09", "dateModified": "2026-11-20"}\r\n'
        b'</script>\r\n<p>Last updated 2026-11-20. Caf\xc3\xa9.</p>\r\n')


class MetaLastmodSync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args],
                              check=True, capture_output=True, text=True)

    def page(self, name="index.html", raw=PAGE, tracked=True):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        if tracked:
            self.git("add", "--", name)
        return path

    def run_sync(self, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *args, str(self.root)],
                              cwd=self.root, capture_output=True, text=True)

    def test_sync_changes_only_the_meta_date_bytes(self):
        path = self.page()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), PAGE.replace(OLD_META, NEW_META))
        self.assertIn("1 pages synced; 0 already current; 0 skipped", result.stdout)
        # An unchanged page must not be rewritten on a second pass.
        stamp = path.stat().st_mtime_ns
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0 pages synced; 1 already current", result.stdout)
        self.assertEqual(path.stat().st_mtime_ns, stamp)

    def test_check_reports_a_lag_without_writing_and_passes_after_sync(self):
        path = self.page()
        stamp = path.stat().st_mtime_ns
        result = self.run_sync("--check")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("needs sync: index.html", result.stdout)
        self.assertEqual(path.read_bytes(), PAGE)
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        synced_stamp = path.stat().st_mtime_ns
        result = self.run_sync("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), PAGE.replace(OLD_META, NEW_META))
        self.assertEqual(path.stat().st_mtime_ns, synced_stamp)

    def test_conflicting_dates_are_skipped_and_listed(self):
        raw = PAGE + (b'<script type="application/ld+json">'
                      b'{"dateModified":"2026-11-21"}</script>')
        path = self.page("conflict/index.html", raw)
        for args in [(), ("--check",)]:
            with self.subTest(args=args):
                result = self.run_sync(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("skipped: conflict/index.html: conflicting dateModified values: "
                              "2026-11-20, 2026-11-21", result.stdout)
                self.assertIn("1 skipped", result.stdout)
                self.assertEqual(path.read_bytes(), raw)

    def test_repeated_identical_dates_are_eligible(self):
        raw = PAGE + (b"<script type='application/ld+json'>"
                      b'{"@graph":[{"dateModified":"2026-11-20"}]}</script>')
        path = self.page(raw=raw)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), raw.replace(OLD_META, NEW_META))
        self.assertIn("0 skipped", result.stdout)

    def test_no_meta_tag_is_added(self):
        raw = PAGE.replace(OLD_META, b'')
        path = self.page("no-meta/index.html", raw)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skipped: no-meta/index.html: no meta last-modified tag", result.stdout)
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(self.run_sync("--check").returncode, 0)

    def test_only_jsonld_supplies_date_modified(self):
        # An unrelated JSON script must neither supply a date nor cause a conflict.
        other_json = (b'<script type="application/json">'
                      b'{"dateModified":"2026-12-01"}</script>')
        no_date = PAGE.replace(b', "dateModified": "2026-11-20"', b'') + other_json
        missing = self.page("no-date/index.html", no_date)
        eligible = self.page("dated/index.html", PAGE + other_json)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skipped: no-date/index.html: no JSON-LD dateModified", result.stdout)
        self.assertEqual(missing.read_bytes(), no_date)
        self.assertEqual(eligible.read_bytes(), (PAGE + other_json).replace(OLD_META, NEW_META))

    def test_only_tracked_index_and_root_privacy_pages_are_synced(self):
        included = ["index.html", "privacy.html", "a/index.html", "a/b/index.html",
                    "a/b/c/index.html"]
        excluded = ["notes.html", "a/privacy.html", "a/notindex.html"]
        for name in included + excluded:
            self.page(name)
        self.page("untracked/index.html", tracked=False)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("5 pages synced", result.stdout)
        for name in included:
            with self.subTest(name=name):
                self.assertEqual((self.root / name).read_bytes(), PAGE.replace(OLD_META, NEW_META))
        for name in excluded + ["untracked/index.html"]:
            with self.subTest(name=name):
                self.assertEqual((self.root / name).read_bytes(), PAGE)

    def test_a_meta_date_ahead_of_jsonld_is_also_synced(self):
        raw = PAGE.replace(b'content="2026-09-01"', b'content="2026-12-01"')
        path = self.page(raw=raw)
        result = self.run_sync("--check")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(path.read_bytes(), raw)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), PAGE.replace(OLD_META, NEW_META))


if __name__ == "__main__":
    unittest.main(verbosity=2)
