#!/usr/bin/env python3
"""Check sale bar coverage on published pages."""
import hashlib
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git", "_seo_build", "_tools", "dist", "functions", "held",
    "node_modules", "scripts", "site-tools", "test", "tests", "workers",
}
EXCLUDED = {"thank-you", "thankyou", "thanks", "404"}
REFRESH = re.compile(r'<meta\b[^>]*\bhttp-equiv\s*=\s*["\']?refresh\b', re.I)
CLOSE_HEAD = re.compile(r"</head>", re.I)


class SaleBarTag(unittest.TestCase):
    def test_script_exists(self):
        self.assertTrue((ROOT / "sale-bar.js").is_file(), "sale-bar.js is missing")

    def test_published_pages(self):
        version = hashlib.sha256((ROOT / "sale-bar.js").read_bytes()).hexdigest()[:8]
        tag = f'<script src="/sale-bar.js?v={version}" data-app="outlier" defer></script>'
        tag_line = re.compile(r"(?m)^[ \t]*" + re.escape(tag) + r"\n[ \t]*(?i:</head>)")
        files = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "*.html"],
            cwd=ROOT,
        ).decode("utf-8")
        checked = 0
        for path in sorted({Path(name) for name in files.split("\0") if name}):
            if SKIP_DIRS.intersection(path.parts[:-1]) or not (ROOT / path).is_file():
                continue
            with self.subTest(page=path.as_posix()):
                raw = (ROOT / path).read_text(encoding="utf-8")
                head = CLOSE_HEAD.search(raw)
                parts = path.with_suffix("").as_posix().lower().split("/")
                if EXCLUDED.intersection(parts) or REFRESH.search(raw) or not head:
                    self.assertNotIn("sale-bar.js", raw)
                    continue
                checked += 1
                self.assertEqual(raw.count(tag), 1, "Expected one exact sale bar tag")
                self.assertEqual(raw.count("sale-bar.js"), 1, "Unexpected sale bar reference")
                self.assertRegex(raw[:head.end()], tag_line, "Expected the tag on its own line before </head>")
        self.assertGreater(checked, 0, "No published pages checked")


if __name__ == "__main__":
    unittest.main(verbosity=2)
