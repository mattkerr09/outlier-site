#!/usr/bin/env python3
"""Check sale wording in pages and source, and the home hero button labels."""
from html import unescape
from pathlib import Path
from offer_source import current
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_TYPES = {".html", ".htm", ".js", ".mjs", ".cjs", ".ts", ".py", ".sh",
                ".txt", ".md", ".json", ".xml", ".csv", ".yml", ".yaml"}
OLD_COPY = re.compile(
    r"\bonce\s+with\s+code\b|"
    r"""\$(?:\s*\d[\d,]*(?:\.\d+)?|\{[^}\n]+\}|['"]\s*\+[^;\n]+\s*\+\s*['"])"""
    r"""\s+with\s+code\s+(?:(?:HOLIDAY|NEWYEAR(?:27)?)\b|['"]\s*\+\s*\w+\.code\b)""",
    re.I,
)
NONVISIBLE = re.compile(r"<!--.*?-->|<(script|style|template)\b[^>]*>.*?</\1>", re.I | re.S)


def visible_text(markup):
    text = re.sub(r"<[^>]+>", "", NONVISIBLE.sub("", markup))
    return " ".join(unescape(text).split())


class FiftyOffWording(unittest.TestCase):
    def test_no_price_with_sale_code(self):
        files = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT,
        ).decode("utf-8")
        for name in sorted(set(filter(None, files.split("\0")))):
            path = Path(name)
            if (path.suffix not in SOURCE_TYPES or path.stem.startswith("test_")
                    or path.stem.endswith("_test") or {"tests", "fixtures"}.intersection(path.parts)
                    or not (ROOT / path).is_file()):
                continue
            with self.subTest(path=name):
                source = (ROOT / path).read_text(encoding="utf-8")
                self.assertNotRegex(unescape(source), OLD_COPY)
                if path.suffix in {".html", ".htm"}:
                    self.assertNotRegex(visible_text(source), OLD_COPY)

    def test_home_hero_buttons(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        hero = re.search(r'<section class="hero">(.*?)</section>', home, re.S)
        self.assertIsNotNone(hero, "Home hero is missing")
        links = [(attrs, visible_text(label))
                 for attrs, label in re.findall(r"<a\b([^>]*)>(.*?)</a>", hero[1], re.S)]
        self.assertIn("Download for Mac", [label for attrs, label in links if "/dl/" in attrs or ".dmg" in attrs])
        self.assertIn("Buy Outlier Pro" + current().hero, [label for attrs, label in links if 'data-buy="hero"' in attrs])


if __name__ == "__main__":
    unittest.main(verbosity=2)
