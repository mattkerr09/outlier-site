#!/usr/bin/env python3
"""Put "Send the Mac link to yourself" on the first phone screen.

    python3 scripts/phone_send_top.py [--check]     # write, or only report what would change

WHY (owner's order, 2026-12-22). A phone cannot install a Mac app, so sending the link is the action that matters there.
About 239 pages showed that button far below the first phone screen (median 1,180 px) and 19 had none.

WHAT. On the pages listed in scripts/data/phone_send_top_pages.txt, one marked block right after the byline (right after
the h1 when there is none): a single 44 px button, styled like the phone button js/mac-only.js adds under a Download.
The block is `hidden` and its inline script shows it only on a phone or tablet, while the page is parsed, so nothing jumps
after paint. A computer, or a browser without JavaScript, never sees it. Nothing else on the page changes.

A page whose Download strip already shows a Send button on a phone (data-phone-send, scripts/top_download.py) stays off
the list: two of the same button on one phone screen.

A page that already wires [data-send-mac-link] keeps its own handler. A page that does not gets a second marked block
before </body> with the same handler the article pages carry (scripts/add_phone_link.py), utm_campaign = the page's path.

A generator that renders a listed page whole calls emit() (scripts/build_mac_pages.py, scripts/build_mac_checker.py).
The /will-it-run/ pages also come from a generator outside this repo, which has to emit the same blocks.

Idempotent: both blocks are removed and written again, so a page that is up to date is rewritten to the same bytes.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from add_phone_link import script as handler_script  # noqa: E402
from top_download import page_tag  # noqa: E402

LIST = "scripts/data/phone_send_top_pages.txt"
TEXT = "Send the Mac link to yourself"
OPEN, CLOSE = "<!-- phone-send-top -->", "<!-- /phone-send-top -->"
H_OPEN, H_CLOSE = "<!-- phone-send-top handler -->", "<!-- /phone-send-top handler -->"
#: The same phone test as scripts/top_download.py and js/mac-only.js.
SHOW = (
    "(function(){var u=navigator.userAgent||'';"
    "if(/iPhone|iPod|iPad|Android/.test(u)||(/Macintosh/.test(u)&&(navigator.maxTouchPoints||0)>1)){"
    "document.currentScript.parentNode.hidden=false;}})();"
)
STYLE = (
    "display:block;box-sizing:border-box;width:100%;min-height:44px;margin:0;padding:.65rem 1rem;font:inherit;"
    "font-size:.95rem;font-weight:600;line-height:1.3;text-align:center;color:var(--text,inherit);background:transparent;"
    "border:1.5px solid currentColor;border-color:color-mix(in srgb,currentColor 45%,transparent);border-radius:10px;"
    "cursor:pointer"
)
BLOCK = (
    f"{OPEN}\n"
    '<div class="phone-send-top" hidden>\n'
    "<style>.phone-send-top{margin:.75rem 0 1.25rem}</style>\n"
    f'<button type="button" data-send-mac-link data-kc-cta style="{STYLE}">{TEXT}</button>\n'
    f"<script>{SHOW}</script>\n"
    "</div>\n"
    f"{CLOSE}"
)
BLOCKS = re.compile("|".join(rf"\n{re.escape(a)}\n.*?\n{re.escape(b)}" for a, b in ((OPEN, CLOSE), (H_OPEN, H_CLOSE))), re.S)
HANDLER = re.compile(r"""querySelectorAll\(\s*['"]\[data-send-mac-link\]['"]\s*\)""")


def listed(root: Path = ROOT) -> list[str]:
    lines = (root / LIST).read_text(encoding="utf-8").split("\n")
    return [line for line in lines if line and not line.startswith("#")]


def insert_at(text: str) -> int:
    """The end of the byline that follows the h1, or the end of the h1 when none does."""
    end = text.index("</h1>", text.index("<body")) + len("</h1>")
    gap = re.compile(r"(?:\s|<!--.*?-->)*", re.S)
    at = end
    while True:
        start = gap.match(text, at).end()
        if text.startswith('<div class="byline-row"', start):
            depth = 0
            for tag in re.finditer(r"<(/?)div\b[^>]*>", text[start:]):
                depth += -1 if tag.group(1) else 1
                if not depth:
                    at = start + tag.end()
                    break
            else:
                raise ValueError("the byline row never closes")
        elif re.match(r'<p class="byline[" ]', text[start:start + 20]):
            at = text.index("</p>", start) + len("</p>")
        else:
            return at


def handler(rel: str, text: str) -> str:
    """The article pages' own handler, kept inside a function so it adds no global (js/mac-only.js would pick up kcCarry)."""
    body = handler_script(page_tag(rel))[len("<script>\n"):-len("</script>\n")]
    if "document.onOutlierSend = function" in text:      # the same rewrite scripts/tap_space.py makes
        body = body.replace("b.addEventListener('click', function () {\n    var url = kcCarry(",
                            "document.onOutlierSend(b, function () {\n    var url = kcCarry(")
    return f"{H_OPEN}\n<script>\n(function () {{\n{body}}})();\n</script>\n{H_CLOSE}"


def add(text: str, rel: str) -> str:
    text = BLOCKS.sub("", text)
    at = insert_at(text)
    text = text[:at] + "\n" + BLOCK + text[at:]
    if not HANDLER.search(text):
        end = text.rindex("</body>")
        # The block goes on its own lines before </body>; the newline that was there stays after it.
        head = text[:end].rstrip("\n")
        text = head + "\n" + handler(rel, text) + text[len(head):]
    return text


def emit(page: str, rel: str) -> str:
    """For a generator that renders a whole page: the page with its blocks when it is on the list."""
    return add(page, rel) if rel in listed() else page


def stray(root: Path) -> list[str]:
    """Tracked pages that use the button's class without being on the list. The date checks skip that class, so text in it goes unseen."""
    found = subprocess.run(["git", "grep", "-l", "-F", "phone-send-top", "--", "*.html"], cwd=root, capture_output=True, text=True)
    return sorted(set(found.stdout.split()) - set(listed(root)))


def apply(root: Path = ROOT, *, check: bool = False) -> list[str]:
    changed = []
    for rel in listed(root):
        path = root / rel
        before = path.read_bytes().decode("utf-8")
        after = add(before, rel)
        if after != before:
            changed.append(rel)
            if not check:
                path.write_bytes(after.encode("utf-8"))
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a page would change")
    args = parser.parse_args()
    try:
        changed = apply(check=args.check)
        extra = stray(ROOT)
    except (OSError, ValueError) as error:
        parser.exit(1, f"phone_send_top: {error}\n")
    print(f"phone_send_top: {len(changed)} page(s) " + ("would change" if args.check else "written"))
    for rel in (changed if args.check else []) + extra:
        print(f"  {rel}" + (" carries the block but is not listed" if rel in extra else ""))
    return 1 if extra or (args.check and changed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
