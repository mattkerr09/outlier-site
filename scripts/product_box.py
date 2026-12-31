#!/usr/bin/env python3
"""Put a product box on every page that answers a question but offers no way to act on it.

    python3 scripts/product_box.py [--check]          # the dead-end pages
    python3 scripts/product_box.py --seo [--check]    # /seo/: the box after the Quick answer
    python3 scripts/product_box.py --bare [--check]   # the price + Buy under a bare Download
    python3 scripts/product_box.py --std-cta [--check]  # "See Pro" -> Buy Pro in the standard end block
    python3 scripts/product_box.py --top-buy [--check]  # Buy within a phone's first two screens (TOP_BUY below)

WHY (CEO, 2026-09-28/29 — ops/search/WHAT-WORKS-2026-09-28.md, checklist item 1). A page
that answers the question and then only offers the menu's Download button is a dead end.
The box: Download free + the price with its pay-in-four beside it + the founders line +
Buy + requirements + the refund promise — right after the part that answers the question,
and again at the end.

HOW IT STAYS HONEST
- The founders line is NOT hard-coded as available: it is a hidden mount filled by one small
  script that asks the same /founding endpoint the site's bar uses and shows the line only
  while seats remain (soldOut hides it). After that campaign, boxes carry the current offer.
- class="pbox" is chrome to visible_dateline_gate and seo_lint (like "cta" and "related"),
  so adding it never makes a page claim new content.
- Idempotent: a page that already has a box (data-pbox) is left alone; --check writes nothing.
- The four title-test arms are skipped until 2026-10-13, and so are legal pages, stubs,
  404 and verification files.

/seo/ (--seo): every article under /seo/ already ends in a Download button, but on 28 of them
that button was the first one, sitting after 60% of the page. --seo puts the box right after
the Quick answer on every /seo/ article (not the withdrawn noindex page, not the hubs). The
renderer's template (_seo_build/templates/_base.html) emits the SAME bytes through box(),
STYLE and SCRIPT below, so a later render keeps the box instead of re-dating the pages.

A bare Download (--bare): a page whose in-article button is a Download with no price and no
Buy (the /seo/ articles' last button, the /seo/ hubs, /learn/can-you-run-claude-locally/) gets
the price line, Buy and the refund promise directly under that Download, as a box of its own
(end_box). It is its own <div class="pbox">, not a link inside the Download's paragraph,
because the dateline gates strip that div as chrome, and a bare "Buy Pro" in the article text
would read to them as new content.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

from offer_source import STANDARD, offer_at
from windows_buy_line import BUY_LINES as WINDOWS_LINE, LINE as PLAIN_WINDOWS_LINE

ROOT = pathlib.Path(__file__).resolve().parents[1]
HUB = "https://outlier.host"
REPO = "https://github.com/Outlier-host/outlier-app-releases/releases/download"

#: 2026-12-04: The privacy articles use plain Download and Buy links.
PLAIN_LINK_TARGETS = (
    "learn/ai-chatbots-share-chats-with-trackers/index.html",
    "learn/can-chrome-extensions-read-chatgpt-chats/index.html",
    "learn/check-an-ai-app-is-offline-on-mac/index.html",
    "learn/fireworks-ai-breach-notion-ai-chats/index.html",
    "learn/is-local-ai-safe-from-prompt-injection/index.html",
    "learn/paste-passwords-or-api-keys-into-chatgpt/index.html",
)

#: Pages that answer a question with no in-article Download/Buy (measured 2026-09-29).
TARGETS_BOTH = [
    "data/outlier-tier-benchmarks-2026-08/index.html",
    "learn/397b-model-on-64gb-mac/index.html",
    "learn/4-bit-vs-2-bit-quantization/index.html",
    "learn/chat-coding-vs-agentic-coding/index.html",
    "learn/free-tier-vs-paid-tier-mmlu/index.html",
    "learn/i-was-wrong-about-our-own-ram-requirement/index.html",
    "learn/shrinking-a-mac-app-bundle/index.html",
    "vs/lm-studio-alternative/index.html",
    # 2026-11-20: vs/when-ollama-is-enough 301s to vs/ollama-vs-lm-studio since the 7 Nov Bing clean-up (34cc0392f),
    # and /seo/ moved to /learn/ etc. (ffe50fadd); the stale paths made every default run crash on a missing file.
    "learn/why-ai-agents-narrate-instead-of-acting/index.html",
    *PLAIN_LINK_TARGETS,
]
#: A reference page: one box at the end, not in the middle of the docs.
TARGETS_END_ONLY = ["developers/index.html"]
#: Pages that already end in a priced Download block: the box after the answer only.
#: /vs/mac-mini-vs-mac-studio-local-ai/ is where /run/local-ai-m1-m2-m3-m4-mac-studio/ (17
#: visitors) redirects. The CEO, 09-29, said to keep that redirect and let the target carry the box.
TARGETS_ANSWER_ONLY = ["vs/mac-mini-vs-mac-studio-local-ai/index.html"]
#: The four title-test arms were skipped until the test's read; it was read 2026-10-13 (not falsified, titles kept) and
#: the pages got the standard box (11d6648ea). They are ordinary pages now. Put a NEW registered arm here.
ARMS = ()

STYLE = """<style data-pbox-style>
.pbox{margin:1.6rem 0;padding:1rem 1.15rem;border:1px solid rgba(127,127,127,.35);border-radius:12px}
.pbox p{margin:.3rem 0}
.pbox .pbox-price{font-weight:600}
.pbox .pbox-btns{display:flex;flex-wrap:wrap;gap:.6rem;margin:.7rem 0 .5rem}
.pbox .pbox-btns a{display:inline-block;padding:.55rem 1.05rem;border-radius:9px;text-decoration:none;font-weight:600}
.pbox .pbox-dl{background:#0071e3;color:#fff}
.pbox .pbox-buy{border:1px solid currentColor}
.pbox .pbox-req{font-size:.85rem;opacity:.75}
</style>
"""

#: The founders-price spans are revealed only before the offer's end date (scripts/data/founding_offer.json, the one source) and
#: while the worker reports seats left. founding_offer_gate.py fails a page whose reveal is not dated, or dated otherwise.
FOUNDING_ENDS = json.loads((ROOT / "scripts" / "data" / "founding_offer.json").read_text(encoding="utf-8"))["ends"]
_ENDS = dt.datetime.fromisoformat(FOUNDING_ENDS.replace("Z", "+00:00"))
_clock = os.environ.get("OUTLIER_SITE_NOW")
_now = dt.datetime.now(dt.timezone.utc) if _clock is None else dt.datetime.fromisoformat(_clock.replace("Z", "+00:00"))
if _now.tzinfo is None:
    _now = _now.replace(tzinfo=dt.timezone.utc)
AFTER_SALE = _now >= _ENDS

SCRIPT = f"""<script data-pbox-script>
(function(){{var m=document.querySelectorAll('[data-pbox-founding]');if(!m.length)return;
function clock(){{return typeof window.__kcNow==="number"?window.__kcNow:Date.now();}}
var end=Date.parse("{FOUNDING_ENDS}"),now=clock();if(!(now<end))return;
function show(on){{m.forEach(function(e){{e.hidden=!on;var r=e.previousElementSibling;if(r&&r.hasAttribute&&r.hasAttribute('data-pbox-regular'))r.hidden=on;}});}}
if(end-now<24*24*60*60*1000)setTimeout(function(){{show(false);}},end-now);
fetch('https://kerr-lead-agent.kerrco.workers.dev/founding?site=outlier.host').then(function(r){{return r.json()}})
.then(function(d){{now=clock();if(!(now<end)||!d||d.soldOut||!(d.unlimited===true||d.left>0))return;show(true);}}).catch(function(){{}});}})();
</script>
"""
# Keep the reveal literal available for founding_reveal_test.py's source check.
if AFTER_SALE:
    SCRIPT = ""


#: The refund promise in terms.html's own words. Every box and end block says the same thing.
REFUND = "Refund window: 30 days, no questions asked."
LEAD = ("<p>Outlier is AI without the data center. The AI runs on your Mac's own chip, "
        "and chats work with the Wi-Fi off.</p>")
#: 2026-11-07 (sales audit): tax and currency at the button, true per Dodo's November orders (6 of 8 buyers paid in their own
#: currency, 4 of them with VAT or sales tax added at checkout). Every box says it right after the refund promise.
TAX = "Priced in US dollars. Checkout shows your currency and any local tax."
#: 2026-11-03: the macOS requirement comes from data/binary-requirements.json (measured from the installed bundle),
#: never typed. The floor fell to macOS 15 on 10-21 and this file kept "macOS 26+" until 11-03, re-rendering it onto
#: 133 pages; macos_floor_gate.py is now two-sided and fails a claim above the floor as well as below it.
OS_REQ = "macOS " + json.loads((ROOT / "data" / "binary-requirements.json").read_text(encoding="utf-8"))["min_macos"].split(".")[0] + "+"



def founding_until() -> str:
    """The Pacific calendar day the sale ends, shown inside the hidden sale spans."""
    t = _ENDS.astimezone(ZoneInfo("America/Los_Angeles"))
    return f"{t.strftime('%B')} {t.day}"


def founding_next_day() -> str:
    """The Pacific calendar day after founding_until()."""
    t = _ENDS.astimezone(ZoneInfo("America/Los_Angeles")) + dt.timedelta(days=1)
    return f"{t.strftime('%B')} {t.day}"


def launch_line(now: str = "$16.99", later: str = STANDARD.price) -> str:
    """Return the sale line before the deadline. The caller ends the sentence."""
    if AFTER_SALE:
        return ""
    return f"Black Friday sale: {now} once through {founding_until()}. Then {later}"

def price_spans(regular: str, sale: str) -> str:
    """Keep the regular price visible until the dated script reveals the sale."""
    if AFTER_SALE:
        return regular
    return (f'<span data-pbox-regular>{regular}</span>'
            f'<span data-pbox-founding hidden>{sale}</span>')


def _box_price() -> str:
    if AFTER_SALE:
        price = f'<span data-pbox-regular>: {offer_at(_now).once}</span>'
    else:
        price = price_spans(": " + STANDARD.once, f" &middot; {launch_line()}.")
    return f'<p class="pbox-price">Outlier Pro{price}</p>\n'


def current_version() -> str:
    s = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"releases/download/v(\d+\.\d+\.\d+)/Outlier-\1-arm64\.dmg", s)
    if not m:
        raise SystemExit("could not read the current version from index.html")
    return m.group(1)


def page_tag(rel: str) -> str:
    rel = re.sub(r"/index\.html$", "", rel)
    rel = re.sub(r"\.html$", "", rel)
    return re.sub(r"[^a-z0-9-]+", "-", rel.lower()).strip("-")[:80] or "page"


#: The hub keeps 60 characters of a tag: checkout_link_gate reads it back from the 303's
#: metadata_src, and a 61-character /seo/ tag came back cut, so the sale would not name its
#: page and spot. The page part is shortened, never the "-box-<spot>" that says which box sold.
SRC_MAX = 60


#: Where a box sits, for the accessible name of its buttons (label_same_place_links wrote the same words on the live pages).
PLACE = {"top": "at the top of the page", "answer": "in the answer box", "end": "in the closing box"}


def box(tag: str, spot: str, version: str, src: str | None = None, *, plain_links: bool = False, needs: bool = True) -> str:
    """The product box. `src` overrides the counting tag (typed_url_pages.py: "pricing-page"). `needs=False`: a page about one
    Mac already says which models fit it, so its box does not repeat the memory line."""
    buy = f"{HUB}/buy/outlier"
    # /download/ is a real page of ours that should pass its weight on; the /dl and /buy links are redirects.
    dl_rel = "" if plain_links else ' rel="nofollow"'
    # RULES 112 (Check Engine onpage.identical_links_purpose): the same words lead to links that differ only by their ?src= tag,
    # so each button's accessible name says where on the page it sits. The visible words come first (WCAG 2.5.3 label in name).
    where = "" if plain_links else PLACE.get(spot, "")
    dl_name = f' aria-label="Download free, {where}"' if where else ""
    buy_name = f' aria-label="Buy Pro, {where}"' if where else ""
    if plain_links:
        download = "/download/"
    else:
        suffix = f"-box-{spot}"
        src = src or (tag[:SRC_MAX - len(suffix)].rstrip("-") + suffix)
        dmg = f"{REPO}/v{version}/Outlier-{version}-arm64.dmg"
        download = f"{HUB}/dl/outlier?src={src}&amp;to={dmg}"
        buy = f"{buy}?src={src}"
    return (
        f'<div class="pbox" data-pbox="{spot}">\n'
        f'{LEAD}\n'
        f'{_box_price()}'
        f'<p class="pbox-btns"><a class="pbox-dl" href="{download}"{dl_rel}{dl_name}>Download free</a> '
        f'<a class="pbox-buy" href="{buy}" rel="nofollow"{buy_name}>Buy Pro</a></p>\n'
        f'<p class="pbox-req">Free to start (Nano and Lite). {OS_REQ}, Apple silicon. '
        f'{WINDOWS_LINE if needs else PLAIN_WINDOWS_LINE} {REFUND} {TAX}</p>\n'
        f'</div>\n'
    )


def end_box(tag: str, version: str, requirements: bool = True) -> str:
    """The price line, Buy and the refund promise, for under a Download that is already there.

    `requirements=False` where the Download's own small print already says free / M1 or newer /
    the macOS floor (the /seo/ articles), so the box does not say it twice."""
    suffix = "-box-end"
    src = tag[:SRC_MAX - len(suffix)].rstrip("-") + suffix
    req = (f"Free to start (Nano and Lite). {OS_REQ}, Apple silicon. " if requirements else "")
    return (
        f'<div class="pbox" data-pbox="end">\n'
        f'{_box_price()}'
        f'<p class="pbox-btns"><a class="pbox-buy" href="{HUB}/buy/outlier?src={src}" rel="nofollow" aria-label="Buy Pro, {PLACE["end"]}">Buy Pro</a></p>\n'
        f'<p class="pbox-req">{req}{WINDOWS_LINE} {REFUND} {TAX}</p>\n'
        f'</div>\n'
    )


#: The bare Downloads outside /seo/'s articles (measured 2026-09-29: an in-article Download
#: with no price and no Buy or pricing link beside it). The /seo/ articles are found by bare_targets().
BARE_OTHER = [
    # The five /seo/ hubs left with /seo/ on 7 Nov (ffe50fadd).
    "learn/can-you-run-claude-locally/index.html",
]
_SMALL_PRINT = re.compile(r'\s*<p style="font-size:0\.8rem;[^"]*">.*?</p>', re.S)


def insert_end(s: str, rel: str, version: str) -> str:
    """The end box directly under the page's bare Download (and under its small print)."""
    tag = page_tag(rel)
    m = re.search(r'<a class="cta"[^>]*href="[^"]*/dl/outlier[^"]*"[^>]*>.*?</a>', s, re.S)
    if m:
        at, requirements = m.end(), True
        sp = _SMALL_PRINT.match(s, at)
        if sp:
            at, requirements = sp.end(), False
    else:
        d = None
        for c in re.finditer(r'<div class="cta">', s):
            e = _div_end(s, c.start())
            if e > 0 and "/dl/outlier" in s[c.start():e]:
                d = e
                break
        if d is None:
            raise ValueError(f"{rel}: no bare Download found")
        at, requirements = d, True
    out = s[:at] + "\n" + end_box(tag, version, requirements) + s[at:]
    return _style_and_script(out)


def _present(rel: str) -> bool:
    """A listed page that no longer exists (merged, redirected or moved) is named and skipped, never a crash:
    one stale entry used to stop the whole run before any page was written. Nothing is written for it."""
    if (ROOT / rel).is_file():
        return True
    print(f"  GONE (no such page; drop it from the list) {rel}")
    return False


def bare_targets() -> list[str]:
    """The /seo/ articles (their last button is the bare Download) plus BARE_OTHER, less any
    page that already has an end box."""
    out = []
    for p in sorted((ROOT / "seo").glob("*/*/index.html")):
        s = p.read_text(encoding="utf-8")
        if 'data-pbox="answer"' in s and 'data-pbox="end"' not in s:
            out.append(str(p.relative_to(ROOT)))
    for rel in BARE_OTHER:
        if not _present(rel):
            continue
        if 'data-pbox="end"' not in (ROOT / rel).read_text(encoding="utf-8"):
            out.append(rel)
    return out


#: The standard end block ("Try Outlier free" + this price line + Download free + "See Pro"),
#: on 166 articles (div.cta) and 7 hubs (div.cta-band). CEO, 2026-09-29: "See Pro" (to /#pricing,
#: one click short of checkout) becomes Buy Pro through the hub. The refund goes in, in terms.html's
#: words. The founders half moves into the /founding-driven hidden span, so no page hard-codes
#: $124.50 / 4 x $31.13 once the seats are gone.
STD_PRICE_OLD = ("Free: Nano + Lite. Pro: $249 once &middot;&nbsp;or&nbsp;4&nbsp;&times;&nbsp;$62.25; "
                 "$124.50 for the first 25 &middot;&nbsp;or&nbsp;4&nbsp;&times;&nbsp;$31.13. macOS 26+. "
                 "In the US, Klarna or Afterpay at checkout: four payments, two weeks apart.")
STD_PRICE_NEW = ("Free: Nano + Lite. Pro" + price_spans(": " + STANDARD.once, f" &middot; {launch_line()}")
                 + f". {OS_REQ}. {WINDOWS_LINE} {REFUND} {TAX}")
_STD_SEE_STYLE = ('style="background:transparent;color:var(--text);box-shadow:inset 0 0 0 1px '
                  'var(--border);margin:.5rem 0 0 .5rem"')
STD_SEE_OLD = f'<a class="btn" href="https://outlier.host/#pricing" {_STD_SEE_STYLE}>See Pro</a>'
#: The homepage's no-subscription line shows the same prices.
HOME_OLD = ("Pro: every model, $249 once &middot;&nbsp;or&nbsp;4&nbsp;&times;&nbsp;$62.25 &mdash; or $124.50 "
            "for the first 25 &middot;&nbsp;or&nbsp;4&nbsp;&times;&nbsp;$31.13. No subscription, no per-token cost.")
HOME_NEW = ("Pro: every model" + price_spans(", " + STANDARD.once, f". {launch_line()}")
            + ". No subscription, no per-token cost.")
# 2026-11-13, Matthew's order: the current sale price is $16.99.
_FOUNDERS_SHOWN = re.compile(r"\$16\.99(?![\d])")


def _founders_visible(s: str) -> list[str]:
    """Founders figures left in the page's text outside the hidden /founding span, the founding bar's
    data-now attribute and scripts: what a visitor would read after the seats sell out."""
    t = re.sub(r"<span data-pbox-founding hidden>[^<]*</span>", "", s)
    t = re.sub(r"(?s)<script\b.*?</script>", "", t)
    t = re.sub(r'data-now="[^"]*"', "", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return [t[max(0, m.start() - 60):m.end() + 20].strip() for m in _FOUNDERS_SHOWN.finditer(t)]


def _script_only(out: str) -> str:
    if "data-pbox-script" in out:
        return out
    b = out.rfind("</body>")
    if SCRIPT:
        return out[:b] + SCRIPT + out[b:]
    if b < 0:
        return out
    # Match the stripper's line breaks when the old script would start inline.
    line_start = out.rfind("\n", 0, b) + 1
    if out[line_start:b].strip():
        return out[:b] + "\n" + out[b:]
    return out[:line_start] + out[b:]


def std_cta(s: str, rel: str) -> str:
    """Rewrite the one standard end block on a page. Raises unless it finds exactly that block."""
    blocks = [m for m in re.finditer(r'<div class="(?:cta|cta-band)">', s)]
    hits = []
    for m in blocks:
        e = _div_end(s, m.start())
        blk = s[m.start():e]
        if STD_SEE_OLD in blk and STD_PRICE_OLD in blk and "/dl/outlier?src=" in blk:
            hits.append((m.start(), e, blk))
    if len(hits) != 1:
        raise ValueError(f"{rel}: {len(hits)} standard end blocks (want exactly 1)")
    a, e, blk = hits[0]
    if blk.count(STD_SEE_OLD) != 1 or blk.count(STD_PRICE_OLD) != 1:
        raise ValueError(f"{rel}: the block repeats its price line or button")
    tag = re.search(r"/dl/outlier\?src=([a-z0-9-]+)", blk).group(1)
    suffix = "-end"
    src = tag[:SRC_MAX - len(suffix)].rstrip("-") + suffix
    buy = f'<a class="btn" href="{HUB}/buy/outlier?src={src}" rel="nofollow" {_STD_SEE_STYLE}>Buy Pro</a>'
    new_blk = blk.replace(STD_PRICE_OLD, STD_PRICE_NEW).replace(STD_SEE_OLD, buy)
    return _script_only(s[:a] + new_blk + s[e:])


def std_cta_targets() -> list[str]:
    out = []
    for f in sorted(ROOT.rglob("*.html")):
        if ".git" in f.parts or "_seo_build" in f.parts:
            continue
        if STD_SEE_OLD in f.read_text(encoding="utf-8", errors="ignore"):
            out.append(str(f.relative_to(ROOT)))
    return out


def _div_end(s: str, start: int) -> int:
    """Index just past the </div> that closes the <div ...> opening at `start`."""
    depth, i = 0, start
    for m in re.finditer(r"<div\b|</div>", s[start:]):
        if m.group(0) == "</div>":
            depth -= 1
            if depth == 0:
                return start + m.end()
        else:
            depth += 1
    return -1


def insert(s: str, rel: str, version: str, end_only: bool, answer_only: bool = False) -> str:
    tag = page_tag(rel)
    plain_links = rel in PLAIN_LINK_TARGETS
    out = s
    if not end_only:
        # 1) right after the part that answers the question
        m = re.search(r'<div class="(?:quick-answer|qa)"', out)
        if m:
            at = _div_end(out, m.start())
        else:
            a = out.find("<article")
            h = out.find("<h2", a if a >= 0 else 0)
            at = h
        if at is None or at < 0:
            raise ValueError(f"{rel}: no place after the answer")
        out = out[:at] + "\n" + box(tag, "answer", version, plain_links=plain_links) + out[at:]
    if answer_only:
        return _style_and_script(out)
    # 2) at the end of the content
    e = out.find("</article>")
    if e >= 0:
        wrap_close = out.rfind("</div>", 0, e)
        at = wrap_close if wrap_close > out.rfind("data-pbox=", 0, e) else e
    else:
        for marker in ('<div class="sublist"', '<div class="related"', '<div class="foot"', "</main>", "</body>"):
            at = out.find(marker)
            if at >= 0:
                break
    if at < 0:
        raise ValueError(f"{rel}: no place at the end")
    ending = box(tag, "end", version, plain_links=plain_links)
    if not end_only:
        ending = ending.replace(f"{LEAD}\n", "", 1)
    out = out[:at] + ending + out[at:]
    return _style_and_script(out)


def _style_and_script(out: str) -> str:
    """The style once in <head>, the founders script once before the last </body>."""
    if "data-pbox-style" not in out:
        h = out.find("</head>")
        out = out[:h] + STYLE + out[h:]
    return _script_only(out)


def seo_targets() -> list[str]:
    """Every /seo/ article with a Quick answer and no answer box yet — not a hub, not withdrawn."""
    out = []
    for p in sorted((ROOT / "seo").glob("*/*/index.html")):
        s = p.read_text(encoding="utf-8")
        if 'name="robots" content="noindex' in s or 'http-equiv="refresh"' in s.lower():
            continue
        if not re.search(r'<div class="(?:quick-answer|qa)"', s) or 'data-pbox="answer"' in s:
            continue
        out.append(str(p.relative_to(ROOT)))
    return out


#: 2026-12-22 (CEO): a phone must meet a Buy link within about 1,100 px on every live page. Measured at 390 px, 112 pages
#: had their first one lower. Each gets a small box: Buy with the sale words, and the requirements under it. Where it goes:
#:   "answer"  right after the Quick answer (no other box there, and the answer ends high enough);
#:   "join"    on phones only, as the first row of the box that already follows the Quick answer: that box had its Buy at the
#:             bottom. The two read as one box with one Buy, and the answer stays where it was. A computer sees no change;
#:   "h2"      before the first section heading (hub pages, after their introduction);
#:   "lead"    after the page's lead paragraph;
#:   "#id"     before the section heading with that id (/help/: after its first answer).
#: The pages whose short answer stands above their Download strip take their Buy in the strip instead (top_download.BUY_PAGES).
TOP_BUY_MARK = 'data-pbox="topbuy"'
_TOP_BUY = {
    "answer": """docs data/mac-ram-to-model-size for/accountants for/finance for/lawyers for/students for/writers
        run/claude-code-style-agents-offline run/local-ai-agent-computer-use-offline run/offline-ai-coding-apple-silicon
        run/qwen35-397b-on-mac-without-512gb-ram run/run-397b-on-64gb-mac-studio vs/gguf-vs-ggml
        vs/gguf-vs-mlx-model-formats will-it-run
        will-it-run/gpt-oss-20b
        will-it-run/mac-16gb will-it-run/mac-24gb will-it-run/mac-8gb will-it-run/qwen3-14b will-it-run/qwen3-8-27b
        will-it-run/qwen3-8b
        learn/claude-code-codex-outlier learn/ai-coding-agent-works-offline learn/chatgpt-is-down-keep-working
        learn/ggml-vs-gguf learn/does-apple-intelligence-work-offline""",
    "h2": "about best data developers for how-to learn run vs",
    "lead": "tools/can-my-mac-run-it",
    "#activate": "help",
    "join": """ai-assistants best/best-ai-assistant-mac-2026 how-to/run-ai-on-8gb-mac
        learn/does-chatgpt-use-a-data-center vs/4-bit-vs-8-bit-quantization vs/mac-vs-nvidia-gpu-local-ai
        best/local-llm-for-coding data/can-a-local-27b-model-code-like-claude
        data/local-ai-benchmarks-mac-2026 data/local-ai-math-word-problems-mac data/local-ai-same-answer-every-time-mac
        data/local-ai-time-to-first-token-mac data/outlier-vs-claude-54-prompt-benchmark
        data/v11-streaming-engine-benchmarks how-to/cancel-ai-subscriptions how-to/chat-with-a-pdf-or-csv-offline-on-mac
        how-to/fix-local-ai-wont-load-mac how-to/install-local-ai-on-mac how-to/run-gemma-4-on-mac
        how-to/run-qwen-3-6-27b-on-mac learn/ai-rationing learn/ai-subscription-stacking
        learn/can-cursor-use-a-local-model-on-a-mac learn/cloud-ai-vs-local-ai-cost
        learn/how-an-ai-agent-checks-its-own-work learn/what-a-local-ai-coding-agent-can-actually-build
        learn/what-is-a-system-prompt learn/what-is-ai-reasoning learn/what-is-prefix-caching
        learn/why-ai-agents-repeat-the-same-command vs/apple-intelligence-vs-local-ai
        vs/best-chatgpt-alternative-mac-offline vs/gemma-4-vs-qwen-3-6 vs/gemma-vs-llama
        vs/grammarly-vs-local-ai vs/jan-vs-ollama vs/lm-studio-vs-jan vs/local-ai-vs-api-for-developers
        vs/local-ai-vs-claude-code vs/m1-vs-m4-for-local-ai vs/mac-mini-vs-mac-studio-local-ai 
        vs/mistral-vs-qwen vs/msty-alternatives vs/notion-ai-vs-local-ai vs/ollama-vs-lm-studio
        vs/otter-ai-alternative-local vs/outlier-vs-aider vs/outlier-vs-anythingllm vs/outlier-vs-claude-code
        vs/outlier-vs-continue-dev vs/outlier-vs-deepseek-app vs/outlier-vs-enchanted vs/outlier-vs-gemini
        vs/outlier-vs-github-copilot vs/outlier-vs-gpt4all vs/outlier-vs-grok vs/outlier-vs-jan vs/outlier-vs-meta-ai
        vs/outlier-vs-microsoft-copilot vs/outlier-vs-mistral-le-chat vs/outlier-vs-msty vs/outlier-vs-notebooklm
        vs/outlier-vs-perplexity vs/outlier-vs-privategpt vs/outlier-vs-sourcegraph-cody vs/outlier-vs-tabnine
        vs/outlier-vs-text-generation-webui vs/outlier-vs-windsurf vs/outlier-vs-zed-ai vs/qwen-vs-llama
        vs/self-hosted-vs-on-device-ai""",
}
TOP_BUY = {f"{page}/index.html": where for where, pages in _TOP_BUY.items() for page in pages.split()}
# These two hand-written answer boxes also have a Buy offer. Docs has both boxes.
ANSWER_BUY = {"docs/index.html", "learn/what-is-127-0-0-1-8766/index.html"}
_TOP_BUY_BLOCK = re.compile(r'<div class="pbox" data-pbox="topbuy">\n.*?\n</div>\n', re.S)
TOP_BUY_STYLE = (
    '<style>.pbox-offer .pbox-next,.kc-sale .pbox-next{white-space:nowrap}'
    '@media (max-width:560.98px){.pbox[data-pbox="topbuy"]{display:flex;flex-direction:column}'
    # mac-only.js inserts its Send link right after the button row. Keep it below the offer and requirements.
    '.pbox[data-pbox="topbuy"] .mac-buy-note{order:1}'
    '.pbox[data-pbox="topbuy"] .pbox-btns a{box-sizing:border-box;width:100%;min-height:48px}}</style>\n')
PHONE_ONLY = (
    '<style>@media (min-width:561px){.pbox[data-pbox="topbuy"]{display:none}}'
    '@media (max-width:560.98px){.pbox[data-pbox="topbuy"]{margin-bottom:0;padding-bottom:1px;border-bottom:0;border-radius:12px 12px 0 0}'
    # The box it joins offers the Mac link by email, so mac-only.js's note under this Buy would be the same offer twice.
    '.pbox[data-pbox="topbuy"] .mac-only-note{display:none}'
    '.pbox[data-pbox="topbuy"]+.pbox{margin-top:0;border-top:0;border-radius:0 0 12px 12px}'
    '.pbox[data-pbox="topbuy"]+.pbox .pbox-buy,.pbox[data-pbox="topbuy"]+.pbox .pbox-req{display:none}}</style>\n')

# offer-price.js replaces the paragraph's text on a price change. sale-bar.js
# inserts a fresh banner on each layout change. Restore only the nonbreaking
# span, without editing the text either script uses to recognise its own offer.
NEXT_PRICE = r"""<script>
(() => {
  const line = document.currentScript.parentNode.querySelector('[data-hero-sale]');
  function keepTogether(el) {
    if (!el || el.firstElementChild) return;
    const match = /\bThen \$\d+(?:\.\d+)?\./.exec(el.textContent);
    if (!match) return;
    const span = document.createElement('span');
    span.className = 'pbox-next';
    span.textContent = match[0];
    el.replaceChildren(match.input.slice(0, match.index), span, match.input.slice(match.index + match[0].length));
  }
  const watch = new MutationObserver(records => {
    for (const record of records) {
      if (record.target === line) keepTogether(line);
      else for (const node of record.addedNodes) {
        if (node.classList?.contains('kc-sale')) keepTogether(node.firstElementChild);
      }
    }
  });
  watch.observe(line, {childList:true});
  watch.observe(document.body, {childList:true});
})();
</script>
"""


def top_buy_src(rel: str) -> str:
    suffix = "-top-buy"
    return page_tag(rel)[:SRC_MAX - len(suffix)].rstrip("-") + suffix


def buy_offer(*, top=False) -> str:
    from apply_offer import sale_line

    attrs = ' class="pbox-offer"' if top else ''
    return f'<p{attrs} data-hero-sale{sale_line(offer_at(_now), top=top)}'


def answer_buy(s: str, rel: str) -> str:
    """Move the legacy inline offer out of Buy, or refresh the adjacent paragraph."""
    from apply_offer import HERO, LINE

    button = r'(<a class="pbox-buy pbox-buy-main" [^>]+>Buy Outlier Pro)'
    pattern = rf'{button}(?:{HERO.pattern})?</a></p>(?:\n{LINE.pattern})?'
    out, count = re.subn(pattern, lambda m: m[1] + '</a></p>\n' + buy_offer(), s)
    if count != 1:
        raise ValueError(f"{rel}: expected one answer box Buy button")
    return out


def top_buy_box(rel: str, twin: bool = False, req: str = "") -> str:
    """`req`: the requirements line of the box this row joins. A phone reads it here, under Buy, and not again below.
    `twin`: the page already has a Buy link with these words, so this one's name also says where it sits (RULES 112)."""
    where = f'<span style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)">, {PLACE["top"]}</span>' if twin else ""
    joined = TOP_BUY[rel] == "join"
    return (
        '<div class="pbox" data-pbox="topbuy">\n'
        + TOP_BUY_STYLE
        + (PHONE_ONLY if joined else "")
        + f'<p class="pbox-btns"><a class="pbox-buy" href="{HUB}/buy/outlier?src={top_buy_src(rel)}" rel="nofollow">'
          f'Buy Outlier Pro{where}</a></p>\n'
          f'{buy_offer(top=True)}\n'
        + (req if joined else f'<p class="pbox-req">{WINDOWS_LINE} {REFUND} {TAX}</p>') + '\n'
        + NEXT_PRICE
        + '</div>\n'
    )


def top_buy_follows_answer(s: str) -> bool:
    m = re.search(r'<div class="(?:quick-answer|qa)"', s)
    return bool(m) and s[_div_end(s, m.start()):].lstrip().startswith(f'<div class="pbox" {TOP_BUY_MARK}>')


def join_row(s: str, rel: str, *, existing: str = "") -> str:
    """The phone's Buy row, on the box after the Quick answer, with that box's requirements under Buy."""
    out = _TOP_BUY_BLOCK.sub("", s)
    m = re.search(r'<div class="pbox" data-pbox="answer">.*?(<p class="pbox-req">.*?</p>)\n?</div>', out, re.S)
    if not m:
        raise ValueError(f"{rel}: no box after the answer for the phone's Buy row")
    if existing:
        # A platform change only updates requirements. The page may preview a different sale.
        row, count = re.subn(r'<p class="pbox-req">.*?</p>', lambda _: m[1], existing)
        if count != 1:
            raise ValueError(f"{rel}: expected one requirements line in the phone row")
    else:
        row = top_buy_box(rel, "Buy Outlier Pro</a>" in out, m[1])
    return out[:m.start()] + row + out[m.start():]


def _line_start(s: str, at: int) -> int:
    start = s.rfind("\n", 0, at) + 1
    return start if not s[start:at].strip() else at


def top_buy(s: str, rel: str) -> str:
    """The page with its top Buy box written (again): the same bytes when it is already right."""
    if rel in ANSWER_BUY:
        s = answer_buy(s, rel)
        if rel not in TOP_BUY:
            return s
    out = _TOP_BUY_BLOCK.sub("", s)
    where = TOP_BUY[rel]
    at = -1
    if where == "answer":
        m = re.search(r'<div class="(?:quick-answer|qa)"', out)
        if m:
            at = _div_end(out, m.start())
            at += out[at:at + 1] == "\n"
    elif where == "join":
        return _styled(join_row(out, rel))
    elif where == "lead":
        m = re.search(r'<p class="lead">.*?</p>\n', out, re.S)
        if m:
            at = m.end()
    else:
        m = re.search(r"<h2\b" if where == "h2" else rf'<h2 id="{where[1:]}"', out[out.find("</h1>"):])
        if m:
            at = _line_start(out, out.find("</h1>") + m.start())
    if at < 0:
        raise ValueError(f"{rel}: no place for the top Buy box ({where})")
    out = out[:at] + top_buy_box(rel, "Buy Outlier Pro</a>" in out) + out[at:]
    return _styled(out)


def _styled(out: str) -> str:
    from apply_offer import LOADER, TAG  # lazy: apply_offer is only needed here

    # The style goes above the sale bar's tag, which must stay the last line of <head>.
    bar = out.find('<script src="/sale-bar.js')
    if "data-pbox-style" not in out and 0 <= bar < out.find("</head>"):
        out = out[:bar] + STYLE + out[bar:]
    out = _style_and_script(out)
    # The sale words switch by themselves through /js/offer-price.js, named by its content hash as apply_offer names it.
    return LOADER.sub(lambda m: TAG, out, count=1) if LOADER.search(out) else out.replace("<head>", "<head>\n" + TAG.rstrip(), 1)


def live_arms() -> set[str]:
    """outlier.host paths inside a registered experiment (the operator's ARMS registry) — never changed before their read."""
    f = pathlib.Path(os.environ.get("ARMS_REGISTRY", "")) if os.environ.get("ARMS_REGISTRY") else None
    if f is None:
        return set()
    if not f.exists():
        return set()
    return {l.split("|")[1].strip() for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("outlier.host |")}


def answer_targets(prefix: str = "vs") -> list[str]:
    """2026-11-02 (Matthew's content order, CONTENT-STANDARD 7): every <prefix>/ page with a Quick answer and no answer box
    yet. 51 of 61 /vs/ pages had their only Download/Buy at the end, so a phone reader met no button for screens."""
    out = []
    for p in sorted((ROOT / prefix).glob("*/index.html")):
        s = p.read_text(encoding="utf-8")
        if 'name="robots" content="noindex' in s or 'http-equiv="refresh"' in s.lower():
            continue
        if not re.search(r'<div class="(?:quick-answer|qa)"', s) or 'data-pbox="answer"' in s:
            continue
        out.append(str(p.relative_to(ROOT)))
    return out


def main(argv: list[str]) -> int:
    check = "--check" in argv
    version = current_version()
    changed = 0
    if "--top-buy" in argv:
        for rel in sorted(TOP_BUY.keys() | ANSWER_BUY):
            p = ROOT / rel
            if not _present(rel):
                continue
            old = p.read_text(encoding="utf-8")
            new = top_buy(old, rel)
            if new != old:
                changed += 1
                if not check:
                    p.write_text(new, encoding="utf-8")
        print(f"  {changed} page(s) {'would change' if check else 'written'} with the top Buy box")
        return 1 if check and changed else 0
    if "--std-cta" in argv:
        problems = []
        for rel in std_cta_targets():
            if any(a in rel for a in ARMS):
                print(f"  SKIP (title-test arm) {rel}")
                continue
            p = ROOT / rel
            try:
                new = std_cta(p.read_text(encoding="utf-8"), rel)
            except ValueError as e:
                problems.append(str(e))
                continue
            left = _founders_visible(new)
            if left:
                problems.append(f"{rel}: founders price still shown: {left[:2]}")
                continue
            changed += 1
            if not check:
                p.write_text(new, encoding="utf-8")
        home = ROOT / "index.html"
        h = home.read_text(encoding="utf-8")
        if HOME_OLD in h:
            h = _script_only(h.replace(HOME_OLD, HOME_NEW))
            changed += 1
            if not check:
                home.write_text(h, encoding="utf-8")
        for pr in problems:
            print("  NOT CHANGED", pr)
        print(f"  {changed} page(s) {'would change' if check else 'written'}; {len(problems)} refused")
        return 1 if problems else 0
    if "--bare" in argv:
        for rel in bare_targets():
            if any(a in rel for a in ARMS):
                print(f"  SKIP (title-test arm) {rel}")
                continue
            p = ROOT / rel
            new = insert_end(p.read_text(encoding="utf-8"), rel, version)
            changed += 1
            if not check:
                p.write_text(new, encoding="utf-8")
        print(f"  {changed} page(s) with a bare Download {'would change' if check else 'written'} (v{version})")
        return 0
    if "--answer" in argv:
        if not os.environ.get("ARMS_REGISTRY") or not pathlib.Path(os.environ["ARMS_REGISTRY"]).exists():
            print("  --answer needs ARMS_REGISTRY=<the experiment registry>: a page inside a running test must be skipped")
            return 2
        arms = live_arms()
        skip = set()
        if "--skip" in argv:
            for a in argv[argv.index("--skip") + 1:]:
                if a.startswith("--"):
                    break
                skip.add(a)
        prefixes = argv[argv.index("--prefix") + 1].split(",") if "--prefix" in argv else ["vs"]
        for rel in [r for pre in prefixes for r in answer_targets(pre)]:
            path = "/" + rel[: -len("index.html")]
            if path in arms or rel in skip or path.strip("/") + "/" in {x.strip("/") + "/" for x in skip}:
                print(f"  SKIP ({'arm' if path in arms else 'asked'}) {rel}")
                continue
            p = ROOT / rel
            new = insert(p.read_text(encoding="utf-8"), rel, version, False, answer_only=True)
            changed += 1
            if not check:
                p.write_text(new, encoding="utf-8")
        print(f"  {changed} page(s) {'would change' if check else 'written'} (v{version})")
        return 0
    if "--seo" in argv:
        for rel in seo_targets():
            if any(a in rel for a in ARMS):
                print(f"  SKIP (title-test arm) {rel}")
                continue
            p = ROOT / rel
            new = insert(p.read_text(encoding="utf-8"), rel, version, False, answer_only=True)
            changed += 1
            if not check:
                p.write_text(new, encoding="utf-8")
        print(f"  {changed} /seo/ page(s) {'would change' if check else 'written'} (v{version})")
        return 0
    jobs = ([(r, False, False) for r in TARGETS_BOTH] + [(r, True, False) for r in TARGETS_END_ONLY]
            + [(r, False, True) for r in TARGETS_ANSWER_ONLY])
    for rel, end_only, answer_only in jobs:
        if any(a in rel for a in ARMS):
            print(f"  SKIP (title-test arm) {rel}")
            continue
        p = ROOT / rel
        if not _present(rel):
            continue
        s = p.read_text(encoding="utf-8")
        if "data-pbox=" in s:
            continue
        new = insert(s, rel, version, end_only, answer_only=answer_only)
        changed += 1
        print(f"  {rel}: {new.count('data-pbox=')} box(es)")
        if not check:
            p.write_text(new, encoding="utf-8")
    print(f"  {changed} page(s) {'would change' if check else 'written'} (v{version})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
