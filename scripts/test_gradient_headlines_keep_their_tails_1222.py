"""CEO, 22 Dec 2026: the "y" of "already own." on the home page had its tail sliced off on a Mac, a PC and an iPhone.

A gradient headline is painted only inside its own box. The box was one 1.08 line high and ended above the letter's lowest point.
Rule: a gradient box reaches at least as low as the letters on its last line. CONTROL: the home page of dfaac8ae5 fails at 390 and 1440 px (at 1280 the last line is "own.", which has no tail).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from base64 import b64encode
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("SITE_ROOT") or Path(__file__).resolve().parents[1])
CLIP = re.compile(r"background-clip:\s*text")
PAGES = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.html")
               if "node_modules" not in p.parts and CLIP.search(p.read_text(encoding="utf-8", errors="replace")))

PROBE = r"""
<style>*{transform:none!important;transition:none!important;animation:none!important}</style>
<script>
document.fonts.ready.then(function () {
  var out = [], pen = document.createElement('canvas').getContext('2d');
  [].forEach.call(document.querySelectorAll('body, body *'), function (e) {
    var c = getComputedStyle(e), boxes = e.getClientRects();
    if ((c.webkitBackgroundClip || c.backgroundClip) !== 'text' || !boxes.length || !e.textContent.trim()) return;
    var box = boxes[boxes.length - 1], letters = [], walk = document.createTreeWalker(e, 4), n, r = document.createRange();
    while ((n = walk.nextNode())) for (var i = 0; i < n.length; i++) {
      r.setStart(n, i); r.setEnd(n, i + 1); var b = r.getClientRects()[0];
      if (b && b.width) letters.push([n.data[i], b]);
    }
    var low = Math.max.apply(null, letters.map(function (l) { return l[1].bottom; }));
    var last = letters.filter(function (l) { return low - l[1].bottom < 4; }).map(function (l) { return l[0]; }).join('');
    var p = document.createElement('span'); p.style.cssText = 'display:inline-block;width:0;height:0'; e.appendChild(p);
    var base = p.getBoundingClientRect().bottom; p.remove();
    pen.font = c.fontStyle + ' ' + c.fontWeight + ' ' + c.fontSize + ' ' + c.fontFamily;
    out.push({ text: e.textContent.trim().slice(0, 60), last: last, ink: base + pen.measureText(last).actualBoundingBoxDescent, box: box.bottom });
  });
  var s = document.createElement('script'); s.type = 'application/json'; s.id = 'tails'; s.textContent = JSON.stringify(out);
  document.body.appendChild(s);
});
</script>"""


def test_the_home_headline_has_room_under_its_gradient_and_moves_nothing():
    """Runs everywhere, browser or not."""
    rule = re.search(r"h1 \.accent\{([^}]*)\}", (ROOT / "index.html").read_text(encoding="utf-8"))[1]
    room, back = re.search(r"padding-bottom:(\.\d+)em", rule), re.search(r"margin-bottom:-(\.\d+)em", rule)
    assert room and back and room[1] == back[1] and float(room[1]) >= .12, rule


@pytest.mark.parametrize("width", [390, 1280, 1440])
@pytest.mark.parametrize("page", PAGES)
def test_no_gradient_box_ends_above_its_letters(page, width, tmp_path):
    chrome = os.environ.get("OUTLIER_HEADLESS_CHROME") or shutil.which("chrome-headless-shell")
    if not chrome:
        pytest.skip("Chrome Headless Shell is unavailable")
    fonts = re.sub(r"url\('/(fonts/[^']+)'\)", lambda m: "url('data:font/woff2;base64," + b64encode((ROOT / m[1]).read_bytes()).decode() + "')",
                   (ROOT / "fonts/fonts.css").read_text(encoding="utf-8"))
    html = (ROOT / page).read_text(encoding="utf-8")
    html = re.sub(r"<script\b(?![^>]*ld\+json).*?</script>", "", html, flags=re.S)
    html = html.replace("<head>", '<head><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; '
                                  'style-src \'unsafe-inline\'; font-src data:; img-src data:">', 1)
    html = re.sub(r'<link rel="stylesheet" href="/fonts/fonts\.css[^" ]*">', lambda _: f"<style>{fonts}</style>", html)
    path = tmp_path / "page.html"
    path.write_text(html.replace("</body>", PROBE + "</body>", 1), encoding="utf-8")
    # A plain start only: see test_home_sale_line.py for why single-process mode is not used here.
    # The width comes from a frame, because a headless window can't be as narrow as a phone.
    frame = tmp_path / "frame.html"
    frame.write_text(f'<!doctype html><iframe id="f" src="page.html" style="border:0;width:{width}px;height:900px"></iframe>'
                     "<script>setTimeout(function(){var t=document.getElementById('f').contentDocument.getElementById('tails');"
                     "document.body.setAttribute('data-tails',encodeURIComponent(t?t.textContent:'none'))},1500)</script>", encoding="utf-8")
    got = subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--mute-audio", "--disable-background-networking",
                          "--disable-component-update", "--no-first-run", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND",
                          "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}", "--window-size=1600,1000",
                          "--virtual-time-budget=4000", "--dump-dom", frame.as_uri()], capture_output=True, text=True, timeout=60)
    from urllib.parse import unquote
    found = re.search(r'data-tails="([^"]*)"', got.stdout)
    assert found and found[1] != "none", got.stderr[-600:]
    tails = json.loads(unquote(found[1]))
    assert tails, f"{page}: no gradient words found"
    cut = [f'{t["text"]!r}: the gradient stops {t["ink"] - t["box"]:.1f}px above the lowest letter' for t in tails if t["ink"] > t["box"] + .5]
    assert not cut, cut
