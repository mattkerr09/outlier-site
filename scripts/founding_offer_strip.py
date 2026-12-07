#!/usr/bin/env python3
"""Take the Black Friday sale off outlier.host once it has ended: one command on 3 December.

    python3 scripts/founding_offer_strip.py [root]            # report what would change, write nothing
    python3 scripts/founding_offer_strip.py [root] --apply    # change the files (refused before the end date)
    python3 scripts/founding_offer_strip.py --self-check

WHY. The sale (scripts/data/founding_offer.json, Matthew's order of 2026-11-13) ends at 2026-12-03T07:59:00Z. The pages carry a
dated switch, so every visitor sees $39 from that second without anyone pushing. What the switch leaves behind is the sale
markup itself: hidden reveal spans, the offer bar and its guard, the reveal scripts, the home card's sale branch, the sale
Offer in the home page's JSON-LD, and the sale lines in llms.txt. scripts/founding_offer_gate.py fails on ANY of it once the
date has passed (its hourly scheduled run goes red within the hour), so this script removes exactly that and nothing else.

WHAT IT CHANGES
  * every element whose start tag carries data-pbox-founding, data-founding or data-lt-offer (the reveal spans and lines,
    the bar's mount, the home card's sale line), with its content;
  * the bar (<script src=".../founding.js">), its dated guard (<script data-founding-ends=...>) and the reveal script
    (<script data-pbox-script>);
  * index.html: the card script's sale branch (the card keeps its regular $39 and the Buy/Download click events), the sale
    Offer in the JSON-LD and the 3 December validFrom on the regular one;
  * llms.txt: the sale sentence and the sale line, leaving the $39 facts;
  * the comments in index.html and README.md that name the sale price or the offer state (the gate reads raw text);
  * TEXT_SWAPS: the few sentences that talk about the sale ending (the home FAQ's offer-bar sentence, the pricing FAQ
    "What happens after December 2?", the benchmark page's sale clause) and the now-unused .pc-sale style.
Left alone on purpose: privacy.html and the pages that say the APP asks the worker whether the sale is on (the app still
does, until an app release changes it), scripts/data/founding_offer.json (the record the gate reads), updates/latest.json.
Idempotent: a second run changes nothing. Before the end date --apply refuses (the sale is real until then).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SALE_END = "2026-12-03T07:59:00Z"
SKIP_DIRS = {".git", ".github", "scripts", "node_modules"}
HTML = {".html", ".htm"}

#: an element to remove whole: its start tag names one of these attributes (data-founding exactly, not data-founding-ends)
MARKED = re.compile(r'<([a-zA-Z][a-zA-Z0-9]*)\b(?=[^>]*\s(?:data-pbox-founding|data-founding|data-lt-offer)(?=[\s=>]))[^>]*>')
#: scripts to remove whole
SCRIPTS = [
    re.compile(r'<script\b[^>]*\bsrc="https://kerr-lead-agent\.kerrco\.workers\.dev/founding\.js"[^>]*>\s*</script>'),
    re.compile(r'<script data-founding-ends="[^"]*">.*?</script>', re.S),
    re.compile(r'<script data-pbox-script>.*?</script>', re.S),
]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

#: the home card script's sale branch, from its clock line to the end of its try block
CARD_BRANCH = re.compile(
    r'\n  var end = Date\.parse\("2026-12-03T07:59:00Z"\), now = clock\(\);\n  try \{\n    if \(card && now < end\) \{'
    r'.*?\n  \} catch \(e\) \{\}\n', re.S)
CARD_COMMENT_OLD = (
    "/* 2026-11-13, Matthew's order: the script below now uses the Black Friday sale\n"
    "   price and 2026-12-03T07:59:00Z deadline; the launch-date note below is historical. */\n")
CARD_COMMENT_NEW = ("/* 2026-12-03: the Black Friday sale ended at 07:59:00Z; the card's sale branch was removed by\n"
                    "   scripts/founding_offer_strip.py. The note below is historical. */\n")
SALE_OFFER = re.compile(
    r'\n {6}\{\n {8}"@type": "Offer",\n {8}"name": "[^"]*",\n {8}"price": "16\.99",\n {8}"priceValidUntil": "2026-12-02",'
    r'\n {8}"priceCurrency": "USD",\n {8}"description": "[^"]*"\n {6}\},')
VALID_FROM = re.compile(r'\n {8}"validFrom": "2026-12-03",')

#: comments in index.html that name the sale price (the gate reads raw text, comments included)
HOME_COMMENTS = [
    (" Prices switch through the sale helper (each\n           data-pbox-founding hides the data-pbox-regular right before"
     " it).", ""),
    ("and the current $39 regular price and $16.99 sale price are under both floors",
     "and the current $39 price is under both floors"),
    ("// 2026-11-19: $39 and $16.99 are under Dodo's $50.01 instalment floor",
     "// 2026-11-19: $39 is under Dodo's $50.01 instalment floor"),
]
CARD_NOTE = re.compile(r"/\* Buy and Download events for Plausible, and the founders price kept honest\.\n.*?"
                       r"thank-you page reads it to report the purchase value\. \*/", re.S)
CARD_NOTE_NEW = ("/* Buy and Download events for Plausible. A Buy click records which price was on offer (since\n"
                 "   2026-12-03 always the regular one) in localStorage on this origin, with no personal data; the\n"
                 "   thank-you page reads it to report the purchase value. */")
README_OLD = ("- **Not on this host:** the founding-offer state (`kerr-lead-agent.kerrco.workers.dev/founding`) and checkout\n"
              "  (`kerr-affiliate-hub`) are Cloudflare Workers.")
README_NEW = ("- **Not on this host:** the lead worker (`kerr-lead-agent.kerrco.workers.dev`) and checkout\n"
              "  (`kerr-affiliate-hub`) are Cloudflare Workers.")

#: sentences that describe the sale in the past or future tense; true until 3 December, stale after it. Exact text, applied
#: to every page and llms.txt, so a FAQ's schema answer and its visible answer change together (faq_schema_visible_gate).
TEXT_SWAPS = [
    (" The offer bar at the top of every page reads the store live, and comes down the moment the sale ends.", ""),
    ("What happens after December 2?", "What do Outlier and the bundle cost?"),
    ("The Black Friday sale ends. From December 3, Outlier is $39 once and the bundle is $79 once.",
     "Outlier is $39 once and the bundle is $79 once."),
    ("<strong>$39 once</strong>; the Black Friday sale lowers it through December 2.", "<strong>$39 once</strong>."),
    ("    /* During the sale the price line gives way to Matthew's exact sale sentence (founding_offer_gate allows no"
     " other). */\n    .pc-sale{margin:.2rem 0 .65rem;font-size:1.02rem;font-weight:650;line-height:1.35;color:var(--v0);}\n",
     ""),
]


def swap_text(s: str) -> str:
    for old, new in TEXT_SWAPS:
        s = s.replace(old, new)
    return s


LLMS_SENTENCE =" Black Friday sale: $16.99 once through December 2. Then $39. (The sale ends 2026-12-03 at 07:59 UTC.)"
LLMS_LINE = re.compile(r"Black Friday sale: \$16\.99 once through December 2\. Then \$39\. The sale lasts until 2026-12-03 "
                       r"07:59 UTC, the end of 2 December US Pacific; from 3 December \$39\. Checkout charges the sale price\. ")


def _element_end(s: str, start: int, tag: str) -> int:
    """Index just past the element that opens at s[start] (the matching close tag of the same name, nesting counted)."""
    tag = tag.lower()
    first = s.index(">", start) + 1
    if tag in VOID or s[first - 2] == "/":
        return first
    opener = re.compile(rf"<{tag}\b[^>]*>|</{tag}\s*>", re.I)
    depth, pos = 1, first
    while True:
        m = opener.search(s, pos)
        if not m:
            raise ValueError(f"<{tag}> at {start} is never closed")
        if m.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                return m.end()
        elif not m.group(0).endswith("/>"):
            depth += 1
        pos = m.end()


def _cut(s: str, a: int, b: int) -> str:
    """Remove s[a:b]; when that leaves its line blank, remove the whole line."""
    ls = s.rfind("\n", 0, a) + 1
    le = s.find("\n", b)
    le = len(s) if le == -1 else le
    if not s[ls:a].strip() and not s[b:le].strip():
        return s[:ls] + s[le + 1:]
    return s[:a] + s[b:]


def strip_html(s: str) -> str:
    for pat in SCRIPTS:
        while (m := pat.search(s)):
            s = _cut(s, m.start(), m.end())
    while (m := MARKED.search(s)):
        s = _cut(s, m.start(), _element_end(s, m.start(), m.group(1)))
    return s


def strip_home(s: str) -> str:
    s, n = CARD_BRANCH.subn("\n", s)
    if n > 1:
        raise ValueError("the home card's sale branch matched more than once")
    s = s.replace(CARD_COMMENT_OLD, CARD_COMMENT_NEW)
    s = CARD_NOTE.sub(lambda _m: CARD_NOTE_NEW, s)
    for old, new in HOME_COMMENTS:
        s = s.replace(old, new)
    s = SALE_OFFER.sub("", s)
    s = VALID_FROM.sub("", s)
    return s


def strip_llms(s: str) -> str:
    return LLMS_LINE.sub("", s.replace(LLMS_SENTENCE, ""))


def changed_files(root: pathlib.Path) -> list[tuple[pathlib.Path, str, str]]:
    out = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if not p.is_file() or set(rel.parts) & SKIP_DIRS:
            continue
        if p.suffix.lower() in HTML:
            old = p.read_text(encoding="utf-8")
            new = strip_html(old)
            if rel.as_posix() == "index.html":
                new = strip_home(new)
            new = swap_text(new)
        elif rel.as_posix() in {"llms.txt", "llms-full.txt"}:
            old = p.read_text(encoding="utf-8")
            new = swap_text(strip_llms(old))
        elif rel.as_posix() == "README.md":
            old = p.read_text(encoding="utf-8")
            new = old.replace(README_OLD, README_NEW)
        else:
            continue
        if new != old:
            out.append((p, old, new))
    return out


def main(argv: list[str]) -> int:
    if "--self-check" in argv:
        return self_check()
    args = [a for a in argv if not a.startswith("--")]
    root = pathlib.Path(args[0]).resolve() if args else ROOT
    now = dt.datetime.now(dt.timezone.utc)
    for a in argv:
        if a.startswith("--now="):
            now = dt.datetime.fromisoformat(a.split("=", 1)[1].replace("Z", "+00:00"))
    ends = json.loads((root / "scripts/data/founding_offer.json").read_text())["ends"]
    if ends != SALE_END:
        print(f"founding_offer_strip: scripts/data/founding_offer.json ends {ends}, not {SALE_END}; refusing (a new offer?)")
        return 1
    over = now >= dt.datetime.fromisoformat(SALE_END.replace("Z", "+00:00"))
    files = changed_files(root)
    print(f"founding_offer_strip: {len(files)} file(s) carry sale markup")
    if "--apply" not in argv:
        for p, _, _ in files[:20]:
            print(f"  would change {p.relative_to(root)}")
        return 0
    if not over:
        print(f"founding_offer_strip: the sale is on until {SALE_END}; --apply refused (it is real until then)")
        return 1
    for p, _, new in files:
        p.write_text(new, encoding="utf-8")
    print(f"founding_offer_strip: changed {len(files)} file(s); now run scripts/founding_offer_gate.py")
    return 0


def self_check() -> int:
    page = ('<p>Pro<span data-pbox-regular>: $39 once</span><span data-pbox-founding hidden> &middot; '
            'Black Friday sale: $16.99 <b>now</b></span>. macOS 15+.</p>\n'
            '  <p class="pc-sale" data-pbox-founding hidden>Black Friday sale: $16.99 once</p>\n'
            '<div data-founding data-was="$39" data-now="$16.99" hidden></div>\n'
            '<script data-founding-ends="2026-12-03T07:59:00Z">(function(){var x=1;})();</script>\n'
            '<script src="https://kerr-lead-agent.kerrco.workers.dev/founding.js" defer></script>\n'
            '<div data-founding-ends-not-a-mount>keep</div>\n'
            '<script data-pbox-script>\n(function(){var m=1;})();\n</script>\n'
            '<div class="x"><div data-lt-offer hidden>sale <div>nested</div> line</div>after</div>\n')
    want = ('<p>Pro<span data-pbox-regular>: $39 once</span>. macOS 15+.</p>\n'
            '<div data-founding-ends-not-a-mount>keep</div>\n'
            '<div class="x">after</div>\n')
    got = strip_html(page)
    ok = got == want and strip_html(got) == got
    llms = "Pro adds every model for $39 once." + LLMS_SENTENCE + "\n"
    ok = ok and strip_llms(llms) == "Pro adds every model for $39 once.\n"
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d)
        (r / "scripts/data").mkdir(parents=True)
        (r / "scripts/data/founding_offer.json").write_text(json.dumps({"ends": SALE_END}))
        (r / "a.html").write_text(page)
        before = main([str(r), "--apply", "--now=2026-12-03T07:58:59Z"])
        unchanged = (r / "a.html").read_text() == page
        after = main([str(r), "--apply", "--now=2026-12-03T07:59:00Z"])
        ok = ok and before == 1 and unchanged and after == 0 and (r / "a.html").read_text() == want
    print("founding_offer_strip self-check: " + ("PASS" if ok else f"FAIL\n--- got\n{got}\n--- want\n{want}"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
