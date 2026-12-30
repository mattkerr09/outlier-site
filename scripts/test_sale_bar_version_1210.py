"""Check sale bar stamping, generated pages and browser script lookup."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

import pytest

import build_chip_bandwidth_pages
import build_mac_checker
import build_mac_pages
import typed_url_pages
from test_thank_you_sale_lines import run_node


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sale-bar.js"
STAMP = ROOT / "scripts/stamp_sale_bar_version.py"
UNVERSIONED = b'<script src="/sale-bar.js" data-app="outlier" defer></script>'
EXCLUDED = {"thank-you", "thankyou", "thanks", "404"}


def expected_tag(source=SOURCE):
    version = hashlib.sha256(source.read_bytes()).hexdigest()[:8]
    return f'<script src="/sale-bar.js?v={version}" data-app="outlier" defer></script>'.encode("ascii")


def assert_tag(raw, tag, page):
    assert raw.count(tag) == 1, page
    assert raw.lower().count(b"sale-bar.js") == 1, page


def stamp(root, *args):
    return subprocess.run([sys.executable, str(STAMP), *args], cwd=root,
                          capture_output=True, text=True, timeout=30)


def test_repo_tags_and_check():
    tag = expected_tag()
    tagged = 0
    excluded = set()
    for path in ROOT.rglob("*.html"):
        page = path.relative_to(ROOT)
        raw = path.read_bytes()
        if EXCLUDED.intersection(page.with_suffix("").as_posix().lower().split("/")):
            excluded.add(page)
            assert b"sale-bar.js" not in raw.lower(), page
        elif b"sale-bar.js" in raw.lower():
            assert_tag(raw, tag, page)
            tagged += 1
    assert {Path("thank-you.html"), Path("404.html")} <= excluded
    assert tagged > 0
    result = stamp(ROOT, "--check")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
def site(tmp_path):
    shutil.copyfile(SOURCE, tmp_path / SOURCE.name)
    page = tmp_path / "nested" / "page.html"
    page.parent.mkdir()
    shutil.copyfile(ROOT / "thank-you.html", tmp_path / "thank-you.html")
    shutil.copyfile(ROOT / "404.html", tmp_path / "404.html")
    return page


def stale_tag(tag):
    prefix, version = tag.split(b"?v=", 1)
    first = b"1" if version.startswith(b"0") else b"0"
    return prefix + b"?v=" + first + version[1:]


@pytest.mark.parametrize("invalid", ["stale", "unversioned", "duplicate", "wrong-form"])
def test_check_rejects_invalid_tags_without_writing(site, invalid):
    tag = expected_tag()
    bad = {
        "stale": stale_tag(tag),
        "unversioned": UNVERSIONED,
        "duplicate": tag + b"\n" + tag,
        "wrong-form": tag.replace(b'" data-app=', b'"  data-app='),
    }[invalid]
    site.write_bytes(b"<head>\r\n" + bad + b"\r\n</head>\r\n")
    before = site.stat().st_mtime_ns
    result = stamp(site.parent.parent, "--check")
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.splitlines() == ["nested/page.html"]
    assert site.read_bytes() == b"<head>\r\n" + bad + b"\r\n</head>\r\n"
    assert site.stat().st_mtime_ns == before


def test_write_stamps_both_forms_and_is_idempotent(site):
    root = site.parent.parent
    tag = expected_tag()
    shell = b"<head>\r\n%s\r\n</head>\n<body>\xc3\xa9</body>"
    site.write_bytes(shell % UNVERSIONED)
    other = root / "stale.html"
    other.write_bytes(shell % stale_tag(tag))
    before = {path: path.read_bytes() for path in (root / "thank-you.html", root / "404.html", root / SOURCE.name)}
    first = stamp(root, "--write")
    assert first.returncode == 0, first.stdout + first.stderr
    assert first.stdout.strip() == "Stamped 2 HTML files."
    for path in (site, other):
        assert path.read_bytes() == shell % tag
    checked = stamp(root, "--check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    times = {path: path.stat().st_mtime_ns for path in (site, other, *before)}
    second = stamp(root)
    assert second.returncode == 0, second.stdout + second.stderr
    assert second.stdout.strip() == "Stamped 0 HTML files."
    assert all(path.read_bytes() == raw for path, raw in before.items())
    assert all(path.stat().st_mtime_ns == mtime for path, mtime in times.items())


def test_generators_read_current_source_at_render_time(tmp_path):
    source = tmp_path / SOURCE.name
    script = SOURCE.read_bytes()
    (tmp_path / "seo").symlink_to(ROOT / "seo", target_is_directory=True)
    output = tmp_path / "checker.html"
    day = "2026-12-10"
    version = build_mac_pages.current_version()
    guide = build_mac_pages.plan()[0]
    chip = build_chip_bandwidth_pages.plan()["M1"]
    with patch.object(typed_url_pages, "SALE_BAR_SOURCE", source), \
         patch.object(build_mac_checker, "ROOT", tmp_path), \
         patch.object(build_mac_checker, "OUT", output), \
         patch.object(build_mac_pages, "ROOT", tmp_path):
        for raw in (script, script + b"\n"):
            source.write_bytes(raw)
            tag = expected_tag(source)
            for slug in (*typed_url_pages.PAGES, *typed_url_pages.HELP_PAGES):
                assert_tag(typed_url_pages.build(slug).encode("utf-8"), tag, slug)
            build_mac_checker.main(day)
            assert_tag(output.read_bytes(), tag, output)
            for page in (guide, chip):
                built = build_mac_pages.render_revision(page, day, version, old=None)
                assert_tag(built.encode("utf-8"), tag, page.path)


HARNESS = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { script, useCurrentScript } = JSON.parse(fs.readFileSync(0, 'utf8'));

class Clock extends Date {
  static now() { return Date.parse('2026-12-30T12:00:00Z'); }
}

const attrs = { src: '/sale-bar.js?v=0123abcd', 'data-app': 'outlier' };
const tag = { src: attrs.src, getAttribute: name => attrs[name] };
let bar;
const document = {
  readyState: 'complete',
  currentScript: useCurrentScript ? tag : null,
  querySelector(selector) {
    assert.equal(useCurrentScript, false);
    assert.equal(selector, 'script[src*="sale-bar"][data-app]');
    return tag.src.includes('sale-bar') && tag.getAttribute('data-app') ? tag : null;
  },
  querySelectorAll: () => [],
  createElement: () => ({
    style: {}, children: [],
    setAttribute() {}, addEventListener() {},
    appendChild(child) { this.children.push(child); },
  }),
  body: { insertBefore(node) { bar = node; } },
};
const window = { document, sessionStorage: { getItem: () => null }, setInterval: () => 1 };
vm.runInNewContext(script, { Date: Clock, window }, { filename: 'sale-bar.js' });
assert.equal(bar.className, 'kc-sale');
assert.equal(bar.children[0].textContent, 'New Year sale: Outlier, only $16.99 until January 31 at midnight Eastern. Then $39. ');
process.stdout.write(JSON.stringify(bar.className));
"""


@pytest.mark.parametrize("use_current_script", [True, False], ids=["currentScript", "querySelector"])
def test_versioned_src_mounts_outlier(use_current_script):
    assert run_node(HARNESS, {
        "script": SOURCE.read_text(encoding="utf-8"),
        "useCurrentScript": use_current_script,
    }) == "kc-sale"


# test_sale_bar_matches_kit_master was replaced on 2026-12-16 by test_last_second_1216.py::test_the_end_edge_lines_match_the_kit_master.
# The kit master now holds the shipped 14 Dec reserved-space code (commit 14ef1dbf2c) that the site has not adopted, so a byte compare
# cannot hold until a job adopts it with a touch test.
