"""Regression cases for the published comment and text scan."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from no_internal_docs_gate import COMMENT_MARKERS, content_regions, main


class InternalCommentsTest(unittest.TestCase):
    def test_unresolved_sources_block_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for i in range(5):
                (root / f"{i}.txt").write_text("Public text")
            (root / "scripts").mkdir()
            (root / "scripts/example.html").write_text("<!-- SOURCE: test fixture -->")
            page = root / "learn/draft/index.html"
            page.parent.mkdir(parents=True)
            clean = "<p>Source: project documentation</p>\n<!-- source link checked -->\n"
            for note in ("<!-- SOURCE: verify the file header -->", "<!--\n source : check Apple\n-->"):
                page.write_text(clean + note)
                with self.subTest(note=note), contextlib.redirect_stdout(io.StringIO()) as report:
                    self.assertEqual(main(directory), 1)
                    self.assertIn("learn/draft/index.html:3:", report.getvalue())
            page.write_text(clean)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(directory), 0)

    def test_markers(self):
        samples = (
            "RULES 42", "CEO", "work order", "fix 21",
            'Matthew: "Change it"', "Matthew, 23 November", "Matthew (2026-11-23)",
            "Matthew 2026-11-23", "Matthew, 'Change it'", "Matthew November 23",
            "(Matthew)", "Matthew confirmed",
            "Article Studio", "Quality Desk", "Conversion Desk", "Growth Guard",
            "Merge Desk", "Ad Studio", "Saban", "Listings and Outreach",
            "the Example Team chat", "Opus", "Sonnet", "Codex",
            "launch/", "ops/", "~/", "/Users/", "HANDOFF", "SITE-BLUEPRINT",
            "MATTHEW-SAID", "codex/jobs", "Re-read and re-dated every 14 days",
        )
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertIsNotNone(COMMENT_MARKERS.search(sample))
        for sample in ("Matthew Kerr", "microCEO", "devops/", "the same chat"):
            with self.subTest(sample=sample):
                self.assertIsNone(COMMENT_MARKERS.search(sample))

    def test_scan_archive_and_keep_line_numbers(self):
        marker = " ".join(("stand", "down"))
        files = {
            "index.html": """<title>Matthew Kerr</title>
<p title="<!-- CEO -->">Claude Opus</p>
<!--
  RULES 42 -->
<style>p::after { content: "/* Codex */"; }
/* Quality Desk */</style>
<script>const url = 'https://example.test/Codex';
// Growth Guard
const template = `// Merge Desk ${ /* Work order */ value }`;
</script>
<script type="application/ld+json">{"description":"/* CEO */"}</script>
""",
            "nested/style.css": 'p::after { content: "/* RULES 88 */"; }\n/* fix 21 */\n',
            "nested/app.js": (
                'const literal = /[/*]Codex/;\n'
                'if (test) /[/]Sonnet/.test(str);\n'
                'const divide = a / b; // Matthew (2026-11-23)\n'
                '/* Saban */\n'
            ),
            "llms.txt": "Outlier\nRe-read and re-dated every 14 days.\n",
            "robots.txt": "User-agent: *\n# HandOff\n",
            "scripts/sample.py": '# CEO\n',
            "_seo_build/template.html": "<!-- Article Studio -->",
            "seo/_data/sample.js": "// Conversion Desk",
            "README.md": f"Old allowlist sample: {marker}",
            "one.md": "", "two.txt": "", "three.json": "",
        }
        expected = [
            "index.html:4: RULES 42", "index.html:6: Quality Desk",
            "index.html:8: Growth Guard", "index.html:9: Work order",
            "llms.txt:2: Re-read and re-dated every",
            "nested/app.js:3: Matthew (2026-11-23", "nested/app.js:4: Saban",
            "nested/style.css:2: fix 21", "robots.txt:2: HandOff",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")

            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                self.assertEqual(main(str(root)), 1)
            diagnostics = [line.strip() for line in report.getvalue().splitlines()
                           if line.startswith("  ") and not line.startswith("  [allow]")]
            self.assertEqual(diagnostics, expected)

            for name in ("index.html", "nested/style.css", "nested/app.js", "llms.txt", "robots.txt"):
                (root / name).write_text("", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(str(root)), 0)
            (root / "one.md").write_text(f"Ordinary text.\nPlease {marker}.\n", encoding="utf-8")
            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                self.assertEqual(main(str(root)), 1)
            self.assertIn(f"one.md:2: {marker}", report.getvalue())

    def test_unclosed_css_comment_is_scanned(self):
        self.assertEqual(list(content_regions("style.css", "\n/* CEO")), [(2, " CEO")])

    def test_published_text_and_pages_exclusions(self):
        marker = " ".join(("CEO", "fix", "131"))
        manifest_name = "fonts/fonts_manifest.json"
        manifest = (Path(__file__).resolve().parents[1] / manifest_name).read_text(encoding="utf-8")
        files = {
            manifest_name: manifest,
            "data/outlier-vs-claude-54-prompt-benchmark/dataset.json": '{"model": "Claude Opus 4.7"}',
            "sitemap.xml": "<loc>https://outlier.host/vs/outlier-core-27b-vs-claude-opus/</loc>\n",
            "note.txt": "",
            "index.html": "",
            "scripts/sample.json": marker,
            "_seo_build/sample.txt": marker,
            "seo/_data/sample.json": marker,
            "_site/sample.xml": marker,
            ".github/sample.json": marker,
            "archive.bak/sample.txt": marker,
            "note.bak_copy.txt": marker,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(str(root)), 0)

            (root / manifest_name).write_text(f'{{\n  "_why": "({marker})"\n}}\n', encoding="utf-8")
            (root / "note.txt").write_text(f"({marker})\n", encoding="utf-8")
            with (root / "sitemap.xml").open("a", encoding="utf-8") as sitemap:
                sitemap.write(f"<!-- ({marker}) Ask Opus to check. -->\n")
            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                self.assertEqual(main(str(root)), 1)
            for name, line in ((manifest_name, 2), ("note.txt", 1), ("sitemap.xml", 2)):
                for hit in ("CEO", "fix 131"):
                    self.assertIn(f"{name}:{line}: {hit}", report.getvalue())
            self.assertIn("sitemap.xml:2: Opus", report.getvalue())


if __name__ == "__main__":
    unittest.main()
