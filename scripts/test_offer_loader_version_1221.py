#!/usr/bin/env python3
"""A page whose text js/offer-price.js rewrites in the browser must load the script by its content hash.

2026-12-21: the bundle strings in js/offer-price.js changed ($53.50 to $48.50, $71.69 to $64.99) and the pages were
right on arrival, but Cloudflare serves /js/offer-price.js with max-age=14400 and keeps its copy for hours (a browser
keeps it too). The old script then rewrote the correct bundle price on /pricing/ and /download/ back to the old one.
sale-bar.js solved the same thing with ?v=<first 8 of its sha256>; these two pages now do the same for offer-price.js,
so a changed script is a new URL. Run offline with no network.
"""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from offer_source import javascript  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOADER = re.compile(r'<script src="(/js/offer-price\.js[^"]*)" defer></script>')


def pages():
    files = subprocess.check_output(["git", "ls-files", "-z", "*.html"], cwd=ROOT)
    return [name for name in files.decode().split("\0") if name]


class OfferLoaderVersion(unittest.TestCase):
    def digest(self):
        return hashlib.sha256(javascript().encode("utf-8")).hexdigest()[:8]

    def test_the_committed_script_is_the_generated_one(self):
        committed = (ROOT / "js/offer-price.js").read_text(encoding="utf-8")
        self.assertEqual(committed, javascript(), "run python3 -B scripts/apply_offer.py --write")

    def test_bundle_pages_load_the_script_by_its_hash(self):
        bundle_pages = [n for n in pages() if "data-bundle-price" in (ROOT / n).read_text(encoding="utf-8")]
        self.assertTrue(bundle_pages, "no page carries a data-bundle-price span any more: retire this test on purpose")
        for name in bundle_pages:
            loaders = LOADER.findall((ROOT / name).read_text(encoding="utf-8"))
            self.assertEqual(loaders, [f"/js/offer-price.js?v={self.digest()}"], name)

    def test_sale_line_pages_load_the_script_by_its_hash(self):
        """22 Dec 2026: a cached script would have put the old sale words back beside Buy on the home page."""
        texts = {n: (ROOT / n).read_text(encoding="utf-8") for n in pages()}
        sale = [n for n, t in texts.items() if "data-sale-offer" in t or "data-hero-sale" in t]
        self.assertIn("index.html", sale)
        for name in sale:
            self.assertEqual(LOADER.findall(texts[name]), [f"/js/offer-price.js?v={self.digest()}"], name)

    def test_every_price_writer_uses_its_content_hash(self):
        expected = f"/js/offer-price.js?v={self.digest()}"
        for name in pages():
            for url in LOADER.findall((ROOT / name).read_text(encoding="utf-8")):
                self.assertEqual(url, expected, name)

    def test_every_page_has_at_most_one_loader(self):
        for name in pages():
            found = LOADER.findall((ROOT / name).read_text(encoding="utf-8"))
            self.assertLessEqual(len(found), 1, f"{name}: {found}")


if __name__ == "__main__":
    unittest.main()
