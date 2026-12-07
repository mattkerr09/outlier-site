#!/usr/bin/env python3
"""Check where the product box lead appears and which pages are skipped."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pbox_lead
import product_box

LEAD = ("<p>Outlier is AI without the data center. The AI runs on your Mac's own chip, "
        "and chats work with the Wi-Fi off.</p>")


class TestProductBoxLead(unittest.TestCase):
    def test_builder(self):
        box = product_box.box("example", "answer", "1.0.0")
        self.assertTrue(box.startswith(f'<div class="pbox" data-pbox="answer">\n{LEAD}\n'))
        self.assertNotIn("AI without the data center", product_box.end_box("example", "1.0.0"))

    def test_site_update(self):
        opener = b'<div class="pbox" data-pbox="answer">\r\n'
        prefix = b'<!-- <div class="pbox"> -->\r\n<p>AI without the data center</p>\r\n'
        end_box = b'<div class="pbox" data-pbox="end"><p>Buy</p></div>\r\n'
        page = prefix + opener + b'<p>Download</p></div>\r\n' + end_box
        expected = page.replace(opener, opener + LEAD.encode() + b"\r\n", 1)
        hand = page.replace(b'<p>Buy</p>', b'<div><p>AI without the <em>data center</em>.</p></div>')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", "--template=", str(root)], check=True)
            registry = root / "ARMS.md"
            registry.write_text("outlier.host | /arm/ | treatment\noutlier.host | /arm.html | control\n",
                                encoding="utf-8")
            files = {"new.html": page, "hand.html": hand, "arm/index.html": page, "arm.html": page,
                     "index.html": page, "_seo_build/template.html": page}
            for name, original in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(original)

            with patch.dict(os.environ, {"ARMS_REGISTRY": ""}), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pbox_lead.main([], root), 2)
            with patch.dict(os.environ, {"ARMS_REGISTRY": str(registry)}), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pbox_lead.main(["--check"], root), 1)
                self.assertIn("would update: new.html", out.getvalue())
                self.assertEqual((root / "new.html").read_bytes(), page)
                self.assertEqual(pbox_lead.main([], root), 0)
                self.assertEqual((root / "new.html").read_bytes(), expected)
                self.assertEqual(pbox_lead.main([], root), 0)
                self.assertIn("0 pages updated", out.getvalue())
                self.assertEqual(pbox_lead.main(["--check"], root), 0)
            files["new.html"] = expected
            for name, original in files.items():
                with self.subTest(name=name):
                    self.assertEqual((root / name).read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
