#!/usr/bin/env python3
"""Check the short social links and both ways to use them without JavaScript."""
import re
import unittest
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOME = "https://outlier.host/"
PLATFORMS = {"yt": "youtube", "tt": "tiktok", "ig": "instagram"}


class ShortLinksTest(unittest.TestCase):
    def test_redirect_stubs(self):
        for slug, platform in PLATFORMS.items():
            path = ROOT / slug / "index.html"
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertTrue(path.is_file())
                html = path.read_text(encoding="utf-8")
                destination = f"{HOME}?utm_source={platform}&utm_medium=social"
                escaped = escape(destination)

                self.assertIn('<meta name="robots" content="noindex,follow">', html)
                self.assertIn(f'<link rel="canonical" href="{HOME}">', html)
                # Allow only the inline redirect, with no script source or analytics code.
                scripts = re.findall(r"<script\b[^>]*>.*?</script\s*>", html, re.I | re.S)
                self.assertEqual(scripts, [f"<script>location.replace('{destination}');</script>"])
                self.assertIn(f'<noscript><meta http-equiv="refresh" content="0; url={escaped}"></noscript>', html)
                self.assertEqual(re.findall(r"<a\b[^>]*>", html, re.I), [f'<a href="{escaped}">'])

    def test_short_links_are_absent_from_sitemap(self):
        sitemap = ET.parse(ROOT / "sitemap.xml")
        locations = {urlsplit(loc.text.strip()).path.rstrip("/") for loc in sitemap.findall(".//{*}loc")}
        for slug in PLATFORMS:
            with self.subTest(slug=slug):
                self.assertNotIn(f"/{slug}", locations)
                self.assertNotIn(f"/{slug}/index.html", locations)


if __name__ == "__main__":
    unittest.main()
