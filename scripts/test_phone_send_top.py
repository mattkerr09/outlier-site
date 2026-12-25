"""The phone order of 2026-12-22: "Send the Mac link to yourself" on the first phone screen, nothing new on a computer."""
import json
import re
import shutil
import subprocess

import pytest

import phone_send_top as top
from sitemap_lastmod_from_content import main_text

PAGES = top.listed()
BLOCK = re.compile(re.escape(top.OPEN) + r"\n(.*?)\n" + re.escape(top.CLOSE), re.S)


def read(rel):
    return (top.ROOT / rel).read_text(encoding="utf-8")


def test_the_list():
    # Phone order of 2026-12-22: the pages with no send button on the first 390x844 screen. The first list held 255; the review
    # loaded them all as an iPhone and found nine whose Download strip already shows one there.
    assert len(PAGES) == len(set(PAGES)) == 253  # 246, and the seven learn pages of 2026-12-25
    assert not {"index.html", "privacy.html", "terms.html", "pricing/index.html", "download/index.html", "404.html"} & set(PAGES)


@pytest.mark.parametrize("rel", PAGES)
def test_page_has_one_hidden_block_and_a_handler(rel):
    text = read(rel)
    assert "data-phone-send" not in text, "the Download strip already shows a Send button on a phone"
    # The date checks skip this class: one element per page, and the last line of this test pins every byte of it.
    assert len(re.findall(r'class="[^"]*phone-send-top', text)) == 1
    blocks = BLOCK.findall(text)
    assert len(blocks) == 1 and text.count(top.OPEN) == 1
    assert blocks[0].startswith('<div class="phone-send-top" hidden>')
    assert re.search(r'<button type="button" data-send-mac-link [^>]*min-height:44px[^>]*>' + top.TEXT + "</button>", blocks[0])
    assert text.index("</h1>") < text.index(top.OPEN)
    handler = top.HANDLER.search(text)
    assert handler and handler.start() > text.index(top.OPEN), "the handler must run after the button is parsed"
    assert len(top.HANDLER.findall(text)) == 1, "two handlers would open two share sheets"
    assert top.add(text, rel) == text


def test_no_other_page_carries_the_block():
    assert top.stray(top.ROOT) == []


def test_the_button_is_not_a_text_change():
    """The page's words are the same, so its dates stay."""
    assert main_text("<main><h1>a</h1>" + top.BLOCK + "</main>") == main_text("<main><h1>a</h1></main>")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_a_phone_or_tablet_shows_it():
    shown = BLOCK.search(read(PAGES[0])).group(1)
    script = re.search(r"<script>(.*?)</script>", shown, re.S).group(1)
    devices = {
        "iphone": ["Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)", 5, True],
        "android": ["Mozilla/5.0 (Linux; Android 15; Pixel 9)", 5, True],
        "ipad as Mac": ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 5, True],
        "mac": ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", 0, False],
        "windows": ["Mozilla/5.0 (Windows NT 10.0; Win64; x64)", 0, False],
        "windows touch": ["Mozilla/5.0 (Windows NT 10.0; Win64; x64)", 10, False],
        "linux": ["Mozilla/5.0 (X11; Linux x86_64)", 0, False],
    }
    run = (
        "const out={};for(const [k,[u,t]] of Object.entries(" + json.dumps(devices) + ")){"
        "const box={hidden:true};new Function('navigator','document'," + json.dumps(script) + ")"
        "({userAgent:u,maxTouchPoints:t},{currentScript:{parentNode:box}});out[k]=!box.hidden;}"
        "console.log(JSON.stringify(out));"
    )
    result = subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {name: row[2] for name, row in devices.items()}
