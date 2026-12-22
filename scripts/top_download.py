#!/usr/bin/env python3
"""Put Download for Mac and Download for Windows above the fold on every answer page.

    python3 scripts/top_download.py [--check]     # write, or only report what would change

WHY (CEO order, 2026-12-16). Over 28 days Google
sent outlier.host 630 visitors (88% bounce). 52% of them were on a Mac or Windows PC, 23% on Windows. The ten pages
Google sends most visitors to keep their Download (when they have one at all) 650 to 1,570 px down: below the first
screen at 1280 x 800 on 7 of 9 article pages and on all 9 at 375 x 812. Only 3 of the 9 offered a Windows Download in
the page's box. The home page, which has a Download for Mac above the fold, kept 5 of its 40 Google visitors as
downloads (12.5%), 10 times the rate of the article pages (about 13 downloads from about 456 visitors, 2.9% at most).

WHAT. A small strip right under the headline block and before the Quick answer: one line saying the app is free to
start, the two Download buttons, and the requirements. It reuses the page's own `.pbox` look and button colours (no
new CSS), carries no price (so the sale and the price carriers are untouched) and has its own counting tags
(`<page>-top`, `<page>-top-windows`) so the hub shows how many downloads start there.

PHONES GET NO STRIP (CEO, "go B"). A phone or tablet cannot install either build, and the strip would push the Quick
answer down the screen. A one-line inline script at the end of the strip removes it before it paints (PHONE_OFF); the
same test is in js/mac-only.js, which also removes it if that script did not run, so the email button keeps its old
place under the answer box's own Download link.

HOW IT STAYS HONEST
- The Windows button follows data/windows_release.json like every other Windows button: windows_switch calls
  `remove` before it normalises a page and `add` after, so `windows_switch.py --off` takes the Windows button AND the
  Windows wording out of the strip, and a later run puts both back.
- The Mac link is the page's own answer-box Download link with only the tag changed, so the release bump (which
  re-points every Mac installer link) and the download gates see one more ordinary link.
- A page that shows a Download for Windows must name the platform on every other installer button, or a Windows
  visitor reaching the box lower down takes the Mac installer from a button that only says "Download free"
  (test_download_links_release_facts_1216 refuses such a page). So with Windows on, the box's Mac buttons read
  "Download for Mac" (and "Download Outlier for Mac"); with Windows off they read as they did before. Pages in
  windows_switch.BUTTONS already name both platforms and are left alone.
- Idempotent: a page that has the strip is rewritten to the same bytes.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from windows_buy_line import BUY_LINES, LINE as WINDOWS_LINE  # noqa: E402
from wrap_counting_links import DL_WORKER  # noqa: E402
from product_box import REFUND  # noqa: E402

#: The hub keeps 60 characters of a tag (product_box.SRC_MAX); the page part is shortened, never the suffix.
SRC_MAX = 60
MARK = 'data-pbox="top"'
#: RULES 112: the strip's buttons say where they sit in their accessible name (the same words as the box's, label in name).
PLACE = "at the top of the page"
QUICK = '<div class="quick-answer">'
ANSWER = 'data-pbox="answer"'
#: One block: the strip starts at its opening div and ends at the first closing div (it holds no nested div).
BLOCK = re.compile(r'<div class="pbox" data-pbox="top">\n.*?\n</div>\n\n?', re.S)
MAC_LINK = re.compile(
    r'<a class="pbox-dl" href="' + re.escape(DL_WORKER) + r'\?src=[a-z0-9-]+&amp;to='
    r'(https://github\.com/Outlier-host/outlier-app-releases/releases/download/v[^/"]+/Outlier-[^/"]+-arm64\.dmg)"'
)
#: The same link in a page's closing Download section (BOXLESS_PAGES have no answer box to copy it from).
END_MAC_LINK = re.compile(MAC_LINK.pattern.replace('class="pbox-dl"', 'class="btn"', 1))
WIN_ONLY_REQ = "Free to start (Nano and Lite). macOS 15+, Apple silicon."
#: The four answer pages that bring the most visitors (Plausible, 2026-12-12 to 12-18) say in plain words what is free, that it needs
#: no account, and which Macs it fits (Matthew via the CEO, 2026-12-18). Every other page keeps the shared box wording.
PLAIN_PAGES = frozenset({
    "learn/what-is-127-0-0-1-8766/index.html",
    "learn/does-chatgpt-use-a-data-center/index.html",
    "vs/mac-vs-pc-for-local-ai/index.html",
    "vs/mac-vs-nvidia-gpu-local-ai/index.html",
})
#: The two pages where most visitors land also carry one Buy link in the strip, first on a phone (CEO, 2026-12-22). It names no
#: price, so the sale and the price carriers stay in the answer box below.
#: 2026-12-22 (CEO): a phone meets Buy within about 1,100 px on every page. Six more pages whose strip a phone keeps had
#: their first Buy link lower than 1,200 px (1,326 to 11,060), so their strips carry it too.
BUY_PAGES = frozenset({
    "learn/what-is-127-0-0-1-8766/index.html",
    "vs/mac-vs-pc-for-local-ai/index.html",
    "learn/does-chatgpt-use-a-data-center/index.html",
    "vs/deepseek-vs-qwen/index.html",
    "vs/mac-vs-nvidia-gpu-local-ai/index.html",
    "vs/4-bit-vs-8-bit-quantization/index.html",
    "vs/gguf-vs-mlx-model-formats/index.html",
    "how-to/run-ai-on-8gb-mac/index.html",
})
#: Five more guides keep the phone version of the strip (CEO, 2026-12-22): /learn/what-is-127-0-0-1-8766/, which has it on the first
#: phone screen, gave all 4 link sends in 14 days, and these showed no send button there. Nothing changes for a computer.
PHONE_SEND_PAGES = PLAIN_PAGES | {
    "vs/deepseek-vs-qwen/index.html",
    "how-to/run-qwen-locally-mac/index.html",
    "how-to/run-ai-on-8gb-mac/index.html",
    "vs/4-bit-vs-8-bit-quantization/index.html",
    "vs/gguf-vs-mlx-model-formats/index.html",
}
#: The box under this page's Quick answer went (experiment cd-20261208-outlier-gguf, 0 clicks, verdict UNDO; CEO, 2026-12-22). Its
#: strip stays and copies the Mac link of the page's closing Download section.
BOXLESS_PAGES = frozenset({"vs/gguf-vs-mlx-model-formats/index.html"})
BUY_WORKER = "https://outlier.host/buy/outlier"
PLAIN_MAC = "Free: Nano and Lite, no account. Fits any Mac with an M1 chip or newer on macOS 15 or later (8 GB runs Nano, 16 GB runs both)."
PLAIN_BOTH = PLAIN_MAC[:-1] + ". Windows: 10 22H2 or 11, 64-bit with AVX2."
#: A phone or tablet can install neither build, and the strip would push the Quick answer down a screen on a page whose
#: visitors mostly leave at once (CEO, 2026-12-16, "go B"): they get no strip. It goes before it paints. The test is the
#: one js/mac-only.js uses for "phone" (an iPhone, an iPad, an Android device, or a Mac-looking device with a touch screen).
PHONE_OFF = (
    "(function(){var u=navigator.userAgent||'';"
    "if(/iPhone|iPod|iPad|Android/.test(u)||(/Macintosh/.test(u)&&(navigator.maxTouchPoints||0)>1)){"
    "var e=document.currentScript.parentNode;e.parentNode.removeChild(e);}})();"
)

#: PHONE_SEND_PAGES keep a phone version above the fold instead (CEO, 2026-12-18, answering the device mix: 211 of 475 visitors in
#: 12-12 to 12-18 were on phones and saw no Download at all). A phone cannot install either build, so its strip swaps to the free line, one
#: way to get the Mac link to a computer, and one line on what installs where. The line names only platforms that have a live installer:
#: "Mac and Windows" while data/windows_release.json is live, "Mac" when it is not (windows_switch re-renders the strip on that flip).
#: The link is a real mailto: so it works with no further script; js/mac-only.js turns a tap into the share sheet and counts it as
#: "Send Mac Link" with from=phone-strip. Where the swap cannot run (a strip with no price, button row or requirements line) the
#: strip is removed, as for every other page.
PHONE_BUTTON = "Send the Mac link to yourself"
PHONE_SUBJECT = "Outlier for Mac: download link"
PHONE_TEXT = "Outlier for Mac is free to start. Open this on your Mac to download it."
PHONE_URL = "https://outlier.host/?utm_source=phone-share&utm_medium=share"


def phone_lines(windows_on: bool) -> tuple[str, str]:
    """The phone strip's free line and its one requirements line; Windows is named only while its installer is live."""
    if windows_on:
        return ("Free for Mac and Windows, no account",
                "Installs on a Mac (M1 or newer, macOS 15 or later) or a Windows PC (10 22H2 or 11, 64-bit with AVX2), not on a phone.")
    return "Free for Mac, no account", "Installs on a Mac (M1 or newer, macOS 15 or later), not on a phone."


def phone_swap(windows_on: bool, buy: bool = False) -> str:
    label, req = phone_lines(windows_on)
    if buy and windows_on:
        req += " " + WINDOWS_LINE
    keep = "var y=b.querySelector('.pbox-buy');if(y)y.style.cssText=a.style.cssText;" if buy else ""
    put = "if(y)b.appendChild(y);" if buy else ""
    return (
        "(function(){var u=navigator.userAgent||'';"
        "if(/iPhone|iPod|iPad|Android/.test(u)||(/Macintosh/.test(u)&&(navigator.maxTouchPoints||0)>1)){"
        "var e=document.currentScript.parentNode,p=e.querySelector('.pbox-price'),b=e.querySelector('.pbox-btns'),"
        "r=e.querySelector('.pbox-req');"
        "if(!p||!b||!r){e.parentNode.removeChild(e);return;}"
        f"p.textContent={json.dumps(label)};r.textContent={json.dumps(req)};"
        "var a=document.createElement('a');a.className='pbox-dl';a.setAttribute('data-phone-send','');a.rel='nofollow';"
        f"a.href='mailto:?subject='+encodeURIComponent({json.dumps(PHONE_SUBJECT)})+'&body='+encodeURIComponent("
        f"{json.dumps(PHONE_TEXT)}+'\\n\\n'+{json.dumps(PHONE_URL)});"
        "a.style.cssText='display:block;box-sizing:border-box;width:100%;min-height:44px;padding:.7rem 1rem;text-align:center';"
        f"a.textContent={json.dumps(PHONE_BUTTON)};{keep}b.textContent='';{put}b.appendChild(a);"
        "}})();"
    )


def phone_script(rel: str, windows_on: bool) -> str:
    """What the strip's one inline script does on a phone: swap on PHONE_SEND_PAGES, remove everywhere else."""
    return phone_swap(windows_on, rel in BUY_PAGES) if rel in PHONE_SEND_PAGES else PHONE_OFF


def page_tag(rel: str) -> str:
    rel = re.sub(r"/index\.html$", "", rel)
    rel = re.sub(r"\.html$", "", rel)
    return re.sub(r"[^a-z0-9-]+", "-", rel.lower()).strip("-")[:80] or "page"


def src(rel: str, suffix: str) -> str:
    return page_tag(rel)[:SRC_MAX - len(suffix)].rstrip("-") + suffix


def wants_strip(text: str) -> bool:
    """An answer page: a Quick answer, then the answer box whose Mac Download link the strip copies.

    A page whose box already comes before its Quick answer (the /macs/ chip pages) has its Download high already."""
    if QUICK not in text or ANSWER not in text or text.index(ANSWER) < text.index(QUICK):
        return False
    return MAC_LINK.search(text, text.index(ANSWER)) is not None


#: A Mac installer button outside the strip (the strip's own tags end -top / -top-windows).
OTHER_MAC_BUTTON = (
    r'(<a\b[^>]*href="' + re.escape(DL_WORKER) + r'\?src=(?![a-z0-9-]*-top(?:-windows)?&amp;)[a-z0-9-]+&amp;to='
    r'[^"]+\.dmg"[^>]*>)'
)
SIZE = r'((?: \([^)<]*\))?)</a>'
UNNAMED = re.compile(OTHER_MAC_BUTTON + r'Download (free|Outlier)' + SIZE)
NAMED = re.compile(OTHER_MAC_BUTTON + r'Download (for Mac|Outlier for Mac)' + SIZE)


def relabel(text: str, rel: str, windows_on: bool) -> str:
    """Name the platform on the box's own Mac buttons while the page also offers Windows, and undo it when it does not."""
    from windows_switch import BUTTONS  # lazy: windows_switch imports this module

    if rel in BUTTONS:
        return text
    if windows_on:
        return UNNAMED.sub(lambda m: _rename(m.group(1), "Download " + m.group(2),
                                             "Download for Mac" if m.group(2) == "free" else "Download Outlier for Mac")
                           + m.group(3) + "</a>", text)
    return NAMED.sub(lambda m: _rename(m.group(1), "Download " + m.group(2),
                                       "Download free" if m.group(2) == "for Mac" else "Download Outlier")
                     + m.group(3) + "</a>", text)


def _rename(open_tag: str, old: str, new: str) -> str:
    """The button's opening tag followed by its new visible words. An aria-label that starts with the old visible words (the place
    follows them after a comma) starts with the new ones, so the accessible name still holds the visible words (WCAG 2.5.3)."""
    label = re.search(r'aria-label="([^"]*)"', open_tag)
    if label is None:
        return open_tag + new
    if not label.group(1).startswith(old + ","):
        raise ValueError(f"aria-label {label.group(1)!r} does not start with the visible words {old!r}")
    return open_tag.replace(f'aria-label="{old},', f'aria-label="{new},', 1) + new


def remove(text: str) -> str:
    return BLOCK.sub("", text)


def mac_installer(text: str, rel: str = "") -> str:
    if rel in BOXLESS_PAGES:
        match = END_MAC_LINK.search(text, text.index(QUICK))
    else:
        match = MAC_LINK.search(text, text.index(ANSWER))
    if not match:
        raise ValueError("no Mac Download link in the page's own box")
    return match.group(1)


def strip(rel: str, dmg: str, windows_url: str | None) -> str:
    from windows_switch import PBOX  # lazy: windows_switch imports this module

    mac = (f'<a class="pbox-dl" href="{DL_WORKER}?src={src(rel, "-top")}&amp;to={dmg}" rel="nofollow" '
           f'aria-label="Download for Mac, {PLACE}">Download for Mac</a>')
    if windows_url is None:
        label, buttons, req = "Free to start on Mac", mac, WIN_ONLY_REQ
        if rel in PLAIN_PAGES:
            req = PLAIN_MAC
    else:
        href = f"{DL_WORKER}?src={src(rel, '-top-windows')}&amp;to={quote(windows_url, safe=':/')}"
        win = (f'<a class="pbox-dl" data-windows-download href="{href}" rel="nofollow" '
               f'aria-label="Download for Windows, {PLACE}">Download for Windows</a>')
        label, buttons = "Free to start on Mac and Windows", f"{mac} {win}"
        req = PBOX[2][1].strip()      # "Free to start (Nano and Lite). Mac: macOS 15+, Apple silicon. Windows: 10 22H2 or 11, ..."
        if rel in PLAIN_PAGES:
            req = PLAIN_BOTH
    if rel in BUY_PAGES:
        buttons += (f' <a class="pbox-buy" href="{BUY_WORKER}?src={src(rel, "-top-buy")}" rel="nofollow" '
                    f'aria-label="Buy Pro, {PLACE}">Buy Pro</a>')
        if windows_url is not None:
            # The refund promise stands beside every Buy. It also keeps the tier names of BUY_LINES away from a speed
            # figure in the Quick answer below, which figure_provenance_gate would read as that tier's.
            req += f" {BUY_LINES} {REFUND}"
    return (
        '<div class="pbox" data-pbox="top">\n'
        f'<p class="pbox-price">{label}</p>\n'
        f'<p class="pbox-btns">{buttons}</p>\n'
        f'<p class="pbox-req">{req}</p>\n'
        f'<script>{phone_script(rel, windows_url is not None)}</script>\n'
        '</div>\n\n'
    )


def add(text: str, rel: str, windows_url: str | None) -> str:
    """The page with its strip (re)written: before the Quick answer, after the headline block."""
    if not wants_strip(text) and rel not in BOXLESS_PAGES:
        return remove(text)
    text = relabel(remove(text), rel, windows_url is not None)
    at = text.index(QUICK)
    at = text.rfind("\n", 0, at) + 1           # the start of the Quick answer's line
    return text[:at] + strip(rel, mac_installer(text, rel), windows_url) + text[at:]


def html_pages(root: Path) -> list[str]:
    """The tracked pages; a staged copy of the site with no .git is read from the folder."""
    try:
        names = subprocess.check_output(["git", "ls-files", "-z", "--", "*.html"], cwd=root,
                                        stderr=subprocess.DEVNULL).decode().split("\0")
    except (subprocess.CalledProcessError, OSError):
        names = [str(path.relative_to(root)) for path in sorted(root.rglob("*.html"))]
    return [name for name in names if name]


def pages(root: Path = ROOT) -> list[str]:
    found = []
    for name in html_pages(root):
        text = (root / name).read_text(encoding="utf-8")
        if wants_strip(text) or MARK in text or name in BOXLESS_PAGES:
            found.append(name)
    return found


def apply(root: Path = ROOT, *, check: bool = False) -> list[str]:
    from windows_switch import RECORD, live_installer_url

    url = live_installer_url(root / RECORD)
    changed = []
    for rel in pages(root):
        path = root / rel
        before = path.read_text(encoding="utf-8")
        after = add(before, rel, url)
        if after != before:
            changed.append(rel)
            if not check:
                path.write_text(after, encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a page would change")
    args = parser.parse_args()
    try:
        changed = apply(check=args.check)
    except (OSError, ValueError) as error:
        parser.exit(1, f"top_download: {error}\n")
    print(f"top_download: {len(changed)} page(s) " + ("would change" if args.check else "written"))
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
