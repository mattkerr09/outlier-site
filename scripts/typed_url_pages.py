#!/usr/bin/env python3
"""Build indexable /pricing/ and /download/ plus noindex typed-URL help pages.

    python3 scripts/typed_url_pages.py [--check]

The site chrome comes from /about/ and the shared product box supplies prices
and requirements. The bundle follows the sale bar's schedule. --check writes
nothing and fails on drift.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
from textwrap import indent

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import product_box  # noqa: E402
from tap_space import BLOCK, reserve_only  # noqa: E402
from apply_offer import LOADER, TAG, render, sale_line  # noqa: E402
from offer_source import current, offer_date  # noqa: E402
import windows_buy_line as buy_line  # noqa: E402
import download_size  # noqa: E402
import windows_switch  # noqa: E402
from founding_offer_strip import strip_home, strip_html, strip_llms, swap_text  # noqa: E402
from stamp_sale_bar_version import SALE_BAR_TAG_PATTERN, sale_bar_tag  # noqa: E402

OFFER_BAR = '<div data-founding '
SALE_BAR_SOURCE = ROOT / "sale-bar.js"
WINDOWS_RELEASE = ROOT / windows_switch.RECORD
OFFER = current()
BUNDLE_PRICE = f'<span data-bundle-price>{OFFER.bundle}</span>'
FREE_MEMORY = (f'On Mac, Nano needs {buy_line.MODELS["nano"].memory} GB of memory '
               f'and Lite needs {buy_line.MODELS["lite"].memory} GB')
PRO_MEMORY = buy_line.memory_needs("quick", "compact", "vision38")
# The buy box shows this line only to a visitor whose clock is on Turkey's time zone (CEO, 23 Dec 2026). The FAQ keeps it for everyone.
TURKEY_PAYMENT = "Paying from Turkey? Use a Visa or Mastercard with international online purchases turned on."
TURKEY_LINE = (f'<span data-turkey hidden>{TURKEY_PAYMENT}</span>'
               '<script>if(/Istanbul|Turkey/.test(Intl.DateTimeFormat().resolvedOptions().timeZone))'
               'document.querySelector("[data-turkey]").hidden=false</script>')


# Page-only layout; the shared look is css/outlier-inner.css.
# mac-only.js can insert a phone email prompt after the buttons. Keep it below the table.
PRICING_MEMORY_CSS = '''    .pbox { display: grid; grid-template-columns: minmax(0, 1fr); }
    .pbox > p + p { margin-top: 0; }
    .pbox > .mac-only-note, .pbox > .pbox-req { order: 1; }
    .pro-fit { display: flex; flex-wrap: wrap; gap: .2rem 1rem; font-size: .95rem; line-height: 1.4; }
    h1 + .pbox .pro-fit strong { color: var(--amber); }
    .pro-memory { width: 100%; max-width: 30rem; margin-bottom: .4rem; border-collapse: collapse; font-size: .92rem; line-height: 1.35; }
    .pro-memory th, .pro-memory td { text-align: left; padding: .2rem 0; }
    .pro-memory tr > :last-child { text-align: right; padding-left: .6rem; }
    .pro-memory tbody tr { border-top: 1px solid var(--border); }
    .pro-memory tbody th { font-weight: normal; }
    /* The memory table sits inside the purple box: the table colours for light paper do not apply. */
    body .pbox .pro-memory tr > :is(th, td) { color: var(--text); background: none; min-width: 0; }
    body .pbox .pro-memory tbody tr { background: none; }
    @media (max-width: 600px) {
      [data-pricing-buy-offer] { display: none; }
    }
    @media (min-width: 1000px) {
      #main > article { padding-block-start: 16px; }
      #main .crumb { margin-bottom: 6px; }
      #main h1 + .pbox { margin-block-start: 10px; padding-block-start: 16px; }
      #main h1 + .pbox > .pbox-btns {
        display: grid; grid-auto-flow: column; grid-template-columns: minmax(0, 1fr);
        grid-auto-columns: max-content; margin-block-start: 8px;
      }
      /* Reserve room for a two-line Buy label through the offer change. */
      #main h1 + .pbox > .pbox-btns > a { align-content: center; padding-block: 9px; }
      #main h1 + .pbox > .pbox-btns > .pbox-buy { min-block-size: 68px; }
    }
'''


PRICING_BUY_OFFER_SCRIPT = '''<script>
(() => {
  const box = document.querySelector('[data-pbox="answer"]');
  const label = box.querySelector('[data-pricing-buy-offer]').firstChild;
  const sale = box.querySelector('[data-hero-sale]');
  const price = box.querySelector('.pbox-price [data-pbox-regular]');
  // Mirror the offer loader's updates to the price line, including its hold during a tap.
  const update = () => {
    const offer = sale.hidden ? price.textContent : sale.textContent.split('. Then ', 1)[0].replace(/^Only /, 'only ');
    const text = ', ' + offer;
    if (label.data !== text) label.data = text;
  };
  const observer = new MutationObserver(update);
  observer.observe(sale, {childList: true, attributes: true, attributeFilter: ['hidden']});
  observer.observe(price, {childList: true, characterData: true, subtree: true});
  update();
})();
</script>
'''


def pricing_buy_box(box: str) -> str:
    """Put the decision before Buy and the full table just below it in the initial HTML."""
    paid = [model for tier, model in buy_line.MODELS.items() if tier not in {"nano", "lite"}]
    paid.sort(key=lambda model: model.memory)
    advice = (f'<p class="pro-fit"><strong>Under {paid[0].memory} GB, try the free version first: the bigger Pro models won’t run.</strong> '
              f'<span>{buy_line.LINE}</span></p>\n')
    rows = "".join(f'<tr><th scope="row">{html.escape(model.name)}</th><td>{model.memory} GB</td></tr>\n'
                   for model in paid)
    table = ('<table class="pro-memory" aria-label="Minimum Mac memory for Outlier Pro models">\n'
             '<thead><tr><th scope="col">Pro model on Mac</th><th scope="col">Minimum memory</th></tr></thead>\n'
             '<tbody>\n' + rows + '</tbody>\n</table>\n')
    # Move the existing Windows sentence out of the small print. Keep the download sizes and refund terms.
    box = box.replace(buy_line.BUY_LINES, buy_line.NEEDS, 1)
    return re.sub(r'<p class="pbox-btns">.*?</p>\n', lambda m: advice + m[0] + table, box, count=1)


PAGES = {
    "pricing": {"title": "Outlier pricing", "crumb": "pricing", "src": "pricing-page",
                "updated": max(offer_date(), "2026-12-28"),  # 2026-12-28 (CEO): the page says how to turn memory on
                "description": "Compare Outlier Free and Pro for Mac. Nano and Lite are free. Pay once for Pro, with no subscription and a 30-day refund."},
    "download": {"title": "Download Outlier", "crumb": "download", "src": "download-page",
                 "updated": max(offer_date(), "2026-12-28"),  # 2026-12-28 (CEO): the page says how to turn memory on
                 "description": f"Download Outlier for Mac: free to start, signed and notarized, for Apple silicon on {product_box.OS_REQ}."},
}

# The after-download panel on /download/ (CEO order 2026-12-17: a real click on a download button reveals three steps and
# one Buy link, in place). It starts hidden as a sibling after the product box; the script puts it under the button row.
AFTER_DOWNLOAD_WINDOWS = '''<ol data-after="win" hidden>
<li>Run the installer you downloaded and follow its steps.</li>
<li>Open Outlier. It is free to start, with no account.</li>
<li>Pick a model. Nano and Lite are free, and a model downloads once.</li>
</ol>
'''


def after_download_panel(windows: bool) -> str:
    return (
        '<div class="pbox-after" data-after-download hidden>\n'
        '<p><strong>Your download is starting.</strong> Three steps to your first answer:</p>\n'
        '<ol data-after="mac">\n'
        '<li>Open the file you downloaded and drag Outlier to Applications.</li>\n'
        '<li>Open Outlier. It is free to start, with no account.</li>\n'
        f'<li>Pick a model. Outlier suggests a free one that fits your Mac, and the smallest, Nano, is about {buy_line.MODELS["nano"].disk:.1f} GB. A model downloads once.</li>\n'
        '</ol>\n'
        + (AFTER_DOWNLOAD_WINDOWS if windows else "")
        # After a click this pale panel moves inside the dark Buy box. Keep its own text colour.
        + '<section data-after="mac" style="--amber:var(--text)">\n'
        '<p>Pro adds the bigger models and the coding agent on Mac, as a one-time payment with a 30-day refund.</p>\n'
        f'<p data-hero-sale{sale_line(OFFER)}\n'
        f'<p>{buy_line.BUY_LINES}</p>\n'
        '</section>\n'
        '<p class="pbox-btns" data-after="mac"><a class="pbox-buy" href="https://outlier.host/buy/outlier?src=download-after" '
        'rel="nofollow" aria-label="Buy Outlier Pro, after your download">Buy Outlier Pro</a></p>\n'
        '</div>\n'
    )


AFTER_DOWNLOAD_SCRIPT = '''<script>
(function () {
  var panel = document.querySelector('[data-after-download]');
  var row = document.querySelector('[data-pbox="answer"] .pbox-btns');
  if (!panel || !row) return;
  var ua = navigator.userAgent || '';
  var plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
  var touch = (navigator.maxTouchPoints || 0) > 1;
  var kind = /iPhone|iPod|iPad|Android|CrOS/.test(ua) || (/Macintosh/.test(ua) && touch) ? 'other'
    : /Win/i.test(plat) || /Windows/.test(ua) ? 'win'
    : /Mac/i.test(plat) || /Macintosh/.test(ua) ? 'mac' : 'other';
  var after = document.afterOutlierClick || function (e, fn) {
    if (e.isTrusted) setTimeout(function () { if (!e.defaultPrevented) fn(); }, 0);
  };
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('[data-pbox="answer"] a[href*="/dl/outlier"]') : null;
    if (!a) return;
    var want = /\\.exe(?:$|[?&#])/.test(a.href) ? 'win' : 'mac';
    if (kind !== want) return;
    after(e, function () {
      Array.prototype.forEach.call(panel.querySelectorAll('[data-after]'), function (n) {
        n.hidden = n.getAttribute('data-after') !== want;
      });
      row.parentNode.insertBefore(panel, row.nextSibling);
      panel.hidden = false;
    });
  });
})();
</script>
'''

EMAIL = '<a href="mailto:matt@outlier.host">matt@outlier.host</a>'
HELP_BODY = f'Email {EMAIL}. Setup, refund and lost key steps are on the <a href="/help/">Outlier help page</a>.'
# /docs/ is a hand-written, indexable facts page since 2026-12-22, so it is not a stub here.
HELP_PAGES = {
    "support": {"title": "Outlier support", "anchor": "contact", "body": HELP_BODY,
                "description": "Find the support email on the Outlier help page.", "link": "Report a problem"},
    "faq": {"title": "Outlier FAQ", "anchor": "faq",
            "description": "Read common questions and answers on the Outlier help page.", "link": "Read the FAQ"},
    "contact": {"title": "Contact Outlier", "anchor": "contact", "body": HELP_BODY,
                "description": "Find the contact email on the Outlier help page.", "link": "Report a problem"},
    "refund": {"title": "Outlier refunds", "anchor": "refund",
               "description": "Read the refund terms and how to ask on the Outlier help page.", "link": "Ask for a refund"},
    "changelog": {"title": "Outlier changelog", "anchor": "updates",
                  "description": "Find app update details on the Outlier help page.", "link": "Read about updates"},
}


FAQ = (
    ("Is it a subscription?", "No. Pro is one payment for the Outlier Lifetime Licence. There is no subscription or renewal. Local generation is never metered or charged per token."),
    ("What do Outlier and the bundle cost?", f"Outlier is {OFFER.once} and the bundle is {OFFER.bundle}. Nano and Lite stay free."),
    ("Is there a free version?", "Yes. Free includes Nano and Lite, local chat and sessions, the model picker and downloads, and an 8K context window per conversation. No account is needed."),
    ("Can I pay from Turkey?", TURKEY_PAYMENT),
)


DOWNLOAD_REQUIREMENTS = "Apple Silicon only, M1 or newer, on macOS 15 or later (a free update). Intel Macs are not supported."
DOWNLOAD_FAQ = (
    ("Is Outlier free?", "Yes. Nano and Lite are free, with no account needed. Free includes local chat and saved sessions, the model picker and downloads, and an 8K context window per conversation."),
    ("What Mac do I need?", DOWNLOAD_REQUIREMENTS),
    ("Does it work offline?", "Yes. Download a model tier first, then it can answer with the network off. Pro needs a connection to activate the licence. If a later licence check cannot reach the server, Pro keeps working. Web search and cloud models need a connection when you choose to use them."),
)


def download_content(version: str) -> str:
    size = download_size.load()["dmg_mb"]
    return (f"""    <p class="lead">Download Outlier for local AI chat on your Mac. Start free with Nano and Lite. On Mac, choose Pro for the other four model tiers.</p>
    <p>Current version: v{version}. The installer is about {size} MB. The app is signed and notarized. Model tiers download separately when you first use them.</p>
    <h2>Before you download</h2>
    <p>{DOWNLOAD_REQUIREMENTS}</p>
    <p>{FREE_MEMORY}, so both fit a 16 GB MacBook Air. {PRO_MEMORY}.</p>
""")


def download_details() -> str:
    return ("""    <h2>What is free, and what does Pro add?</h2>
    <p>Start with free local chat and saved sessions. Nano 4B and Lite 9B come with the model picker, model downloads and an 8K context window per conversation. There is no account to set up.</p>
    <p>Pro adds Quick, Core, Vision and Plus. It also adds the coding agent, local memory, projects, a 128K context window and on-device fine-tuning. Memory is off until you turn it on in Settings, Privacy, Long-term Memory. The Outlier Lifetime Licence is one payment, with no subscription or renewal. It covers up to 3 Macs or PCs at a time and includes future model releases for as long as Outlier exists. Read the <a href="/pricing/">Free and Pro pricing</a> before you buy.</p>
    <h2>How to install Outlier</h2>
    <ol>
      <li>Download the DMG using the Download for Mac button above.</li>
      <li>Open the DMG and drag Outlier to Applications.</li>
      <li>Open Outlier and download a model tier before going offline.</li>
    </ol>
    <p>Or install with Homebrew:</p>
    <p><code>brew install --cask outlier-host/tap/outlier</code></p>
    <p>Local chat runs on your Mac. Chat history and memory stay on your disk. Web search and cloud models are opt-in. The app checks for updates and, on Pro, checks your licence. See the <a href="/privacy.html">privacy policy</a> for what each connection sends.</p>
    <h2>Download FAQ</h2>
""" + "".join(
        "    <h3>" + html.escape(q) + "</h3>\n    <p>" + html.escape(a) + "</p>\n"
        for q, a in DOWNLOAD_FAQ)
        + f'    <h3>Where do I get help?</h3>\n    <p>Email {EMAIL}, or read the <a href="/help/">help page</a>.</p>\n')


def pricing_content() -> str:
    return f"""    <p class="lead">Start with Free for everyday chat on your Mac. Choose Pro for the other four model tiers and every feature. Both plans run local AI on your own Mac. There is no monthly plan and no token bill.</p>
    <h2>Free: Nano and Lite</h2>
    <p>Free costs $0 and stays free. It is for everyday private chat, with no account needed. It includes:</p>
    <ul>
      <li>Nano 4B and Lite 9B.</li>
      <li>Local chat and saved sessions.</li>
      <li>The model picker and model downloads.</li>
      <li>An 8K context window per conversation.</li>
    </ul>
    <p>{FREE_MEMORY}. Start here to see how local chat works before you pay.</p>
    <h2>Pro: the Outlier Lifetime Licence</h2>
    <p>Pro adds Quick, Core, Vision and Plus to Nano and Lite. The Mac app includes all six tiers and every feature, including the coding agent, local memory, projects, a 128K context window and on-device fine-tuning. Memory is off until you turn it on in Settings, Privacy, Long-term Memory. The coding agent reads your codebase, edits files and runs your tests. {PRO_MEMORY}.</p>
    <p>The licence activates on up to 3 Macs at a time. Pay once to keep everything Pro has, including future model releases, for as long as Outlier exists. There is no subscription, no renewal and no per-token charge for local generation.</p>
"""


def pricing_privacy_box() -> str:
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    box = re.search(r'^  <div id="home-stays-leaves" class="nosub">\n.*?^  </div>\n', home, re.M | re.S)
    if not box:
        raise ValueError("Missing home privacy box")
    markup = box[0].replace('id="home-stays-leaves"', 'id="pricing-stays-leaves"', 1)
    markup = markup.replace('class="btn btn-ghost btn-sm" href="/privacy.html"', 'href="/privacy.html"', 1)
    return indent(markup, "  ")


def pricing_faq(privacy_box: str) -> str:
    return ("    <h2>Mac requirements and refunds</h2>\n"
            "    <p>Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>\n"
            "    <p>Refund window: 30 days, no questions asked. To get a refund, email "
            '<a href="mailto:support@outlier.host?subject=Refund%20request">support@outlier.host</a>. '
            'Read the <a href="/terms.html">terms</a> for the licence details.</p>\n'
            + privacy_box + "    <h2>Pricing FAQ</h2>\n" + "".join(
                "    <h3>" + html.escape(q) + "</h3>\n    <p>"
                + html.escape(a).replace(OFFER.bundle, BUNDLE_PRICE)
                .replace(OFFER.price, f'<span data-pro>{OFFER.price}</span>') + "</p>\n"
                for q, a in FAQ))


def bundle_sale_script() -> str:
    """The same deferred loader owns the bundle and the single licence. Its address carries the script's content hash."""
    return TAG


def strip_page(path: str, text: str) -> str:
    """Apply the sale strip's whole-file rules for HTML and llms.txt."""
    if path in {"llms.txt", "llms-full.txt"}:
        return swap_text(strip_llms(text))
    text = strip_html(text)
    if path == "index.html":
        text = strip_home(text)
    return swap_text(text)


def is_sale(path: str, text: str) -> bool:
    return strip_page(path, text) != text


SHEET_LINE = '  <link rel="stylesheet" href="/css/outlier-inner.css">\n'


def _shell() -> tuple[str, str, str, str]:
    """(head, nav, footer, tail) from /about/, so the pages carry the site's own chrome."""
    s = (ROOT / "about" / "index.html").read_text(encoding="utf-8")
    head = s[s.index("<head>") + len("<head>"):s.index("</head>")]
    # /about/ carries the box style and, with sale words, a hashed script name: these pages add their own.
    head = LOADER.sub("", head.replace(product_box.STYLE, "")).replace(BLOCK, "")
    head = re.sub(SALE_BAR_TAG_PATTERN + "\n", "", head)
    nav = s[s.index("<nav>"):s.index("</nav>") + len("</nav>")]
    footer = s[s.index("<footer>"):s.index("</footer>") + len("</footer>")]
    tail_start = s.find(OFFER_BAR)
    tail = s[tail_start:s.index('<script data-pbox-script>', tail_start)] if tail_start != -1 else ""
    return head, nav, footer, tail


TOPBAR_LINES = re.compile(r"<(?:link [^>]*data-topbar>|script [^>]*data-topbar[^>]*></script>)\n")


def _page_head(head: str, slug: str, meta: dict) -> str:
    url = f"https://outlier.host/{slug}/"
    h = re.sub(r"(?s)\s*<script type=\"application/ld\+json\">.*?</script>", "", head)
    h = re.sub(r'\s*<meta (?:property="og:[^"]+"|name="twitter:[^"]+")[^>]*>', "", h)
    h = re.sub(r'\s*<meta name="last-modified"[^>]*>', "", h)
    h = re.sub(r"<title>.*?</title>", f"<title>{meta['title']} | Outlier</title>", h, count=1, flags=re.S)
    h = re.sub(r'<meta name="description" content="[^"]*">',
               f'<meta name="description" content="{meta["description"]}">', h, count=1)
    h = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', h, count=1)
    if slug == "pricing":
        h = h.replace('  <link rel="canonical"',
                      f'  <meta name="last-modified" content="{meta["updated"]}">\n  <link rel="canonical"', 1)
    if slug in HELP_PAGES:
        h = reserve_only(h)
        h += '  <meta name="robots" content="noindex">\n'
    if slug in {"pricing", "download"}:
        if slug == "pricing":
            h = h.replace(SHEET_LINE, SHEET_LINE + "  <style>\n" + PRICING_MEMORY_CSS + "  </style>\n", 1)
        faq = FAQ if slug == "pricing" else DOWNLOAD_FAQ
        schema = [
            {"@context": "https://schema.org", "@type": "WebPage", "name": meta["title"],
             "url": url, "dateModified": meta["updated"]},
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faq]},
        ]
        h += "".join('<script type="application/ld+json">' + json.dumps(v) + '</script>\n' for v in schema)
    if slug in PAGES:
        h = "\n" + bundle_sale_script() + h.lstrip("\n")
    # The top bar's two lines (copied with /about/'s head) sit right before the sale bar, as on every page.
    bar = "".join(TOPBAR_LINES.findall(h))
    return TOPBAR_LINES.sub("", h) + product_box.STYLE + bar + sale_bar_tag(SALE_BAR_SOURCE) + "\n"


# The footer comes from /about/, which carries the partner link. A page may hold one company link (test_sister_links_nofollow), and
# only these pages swap theirs for "Earn with us" (CEO, 2026-12-22); every other page keeps the link to the company site.
PARTNER_FOOTER = 'Made by Kerr &amp; Company · <a href="https://kerrandcompanyholdings.com/affiliates/" rel="nofollow noopener">Earn with us</a>'
COMPANY_FOOTER = 'Made by <a href="https://kerrandcompanyholdings.com/" rel="nofollow noopener">Kerr &amp; Company</a>'
PARTNER_PAGES = {"pricing", "contact", "support"}


# 2026-12-29 (CEO GO): download and pricing link the three pages a buyer choosing an app reads.
CHOOSE_LINE = ('    <p>Choosing an app? See <a href="/best/local-ai-for-mac/">apps to run AI models locally on a Mac</a>, <a href="/vs/lm-studio-alternative/">LM Studio alternatives for Mac</a> and <a href="/best/local-llm-mac-one-time/">local LLM apps for Mac you pay for once</a>.</p>\n')


def build(slug: str) -> str:
    meta = PAGES[slug] if slug in PAGES else HELP_PAGES[slug]
    head, nav, footer, tail = _shell()
    if footer.count(PARTNER_FOOTER) != 1:
        raise ValueError("/about/ no longer carries the partner footer")
    if slug not in PARTNER_PAGES:
        footer = footer.replace(PARTNER_FOOTER, COMPANY_FOOTER)
    if slug in HELP_PAGES:
        releases = ('    <p><a href="https://github.com/Outlier-host/outlier-app-releases/releases">GitHub releases</a></p>\n'
                    if slug == "changelog" else "")
        return (
            '<!DOCTYPE html>\n<html lang="en">\n<head>' + _page_head(head, slug, meta) + '</head>\n<body>\n'
            + nav + '\n<main id="main">\n<article>\n  <div class="wrap">\n'
            + f'    <h1>{meta["title"]}</h1>\n'
            + f'    <p>{meta.get("body", meta["description"])}</p>\n'
            + f'    <p><a href="/help/#{meta["anchor"]}">{meta["link"]}</a></p>\n'
            + releases + '  </div>\n</article>\n</main>\n\n' + footer + '\n' + tail
            + windows_switch.MAC_NOTE + '\n</body>\n</html>\n'
        )
    version = product_box.current_version()
    box = product_box.box(f"{slug}-page", "answer", version, src=meta["src"])
    price = OFFER.once
    offer = (f'<p class="pbox-price">Outlier Pro is only <span data-pbox-regular>{price}</span> '
             'for a lifetime licence. No subscription.</p>\n'
             f'<p data-hero-sale{sale_line(OFFER)}\n'
             '<p>Runs on your own chip. Chat privately with Wi-Fi off. On Mac, Pro adds bigger models and the coding agent.</p>\n')
    box = box.replace(product_box.LEAD, '<p>Outlier is AI without the data center.</p>', 1)
    box = re.sub(r'<p class="pbox-price">.*?</p>\n', lambda _: offer, box, count=1)
    bundle_price = BUNDLE_PRICE
    if slug == "pricing":
        bundle_price = bundle_price.replace("data-bundle-price", "data-pbox-regular data-bundle-price")
    bundle = ('<p class="pbox-req">Or all three apps, Outlier, Crisp and Check Engine SEO, '
              + bundle_price
              + f'. <a href="https://kerr-affiliate-hub.kerrco.workers.dev/buy/bundle?src=outlier-{slug}-bundle" rel="nofollow noopener">Get the bundle</a>.</p>\n')
    # The visible words change here, so the box's position labels (RULES 112, they start with the old words) go: the
    # download and pricing pages each have one Buy and one Download, so nothing needs telling apart.
    box = re.sub(r'(<p class="pbox-btns">)(<a class="pbox-dl" [^>]+>)Download free</a> '
                 r'(<a class="pbox-buy" [^>]+>)Buy Pro</a></p>',
                 lambda m: (m.group(1) + re.sub(r' aria-label="[^"]*"', "", m.group(3)) + "Buy Outlier Pro</a> "
                            + re.sub(r' aria-label="[^"]*"', "", m.group(2)) + "Download for Mac</a></p>"),
                 box, count=1)
    box = box.replace('</div>\n', bundle + '</div>\n', 1)
    if slug == "pricing":
        box = box.replace(f"{product_box.TAX}</p>", f"{product_box.TAX} {TURKEY_LINE}</p>", 1)
        box = box.replace('Buy Outlier Pro</a>', 'Buy Outlier Pro<span data-pricing-buy-offer></span></a>', 1)
        box = pricing_buy_box(box)
        privacy_box = pricing_privacy_box()
        end_box = product_box.end_box("pricing", version, requirements=False)
        content = pricing_content() + pricing_faq(privacy_box) + pricing_buy_box(end_box)
    else:
        content = download_content(version) + download_details()
    url = windows_switch.live_installer_url(WINDOWS_RELEASE)
    panel = after_download_panel(windows=url is not None) if slug == "download" else ""
    page = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>" + _page_head(head, slug, meta) + "</head>\n<body>\n"
        + nav + "\n<main id=\"main\">\n<article>\n  <div class=\"wrap\">\n"
        + f"    <div class=\"crumb\"><a href=\"https://outlier.host/\">Outlier</a> &nbsp;›&nbsp; {meta['crumb']}</div>\n"
        + f"    <h1>{meta['title']}</h1>\n"
        + box + panel
        + f'    <p class="updated-pill">Last updated {meta["updated"]}</p>\n'
        + '    <p class="byline">By Matthew Kerr &middot; founder, Outlier</p>\n'
        + content
        + "    <p><a href=\"https://outlier.host/\">← Back to outlier.host</a></p>\n"
        + CHOOSE_LINE
        + "  </div>\n</article>\n</main>\n\n" + footer + "\n" + tail + product_box.SCRIPT
        + windows_switch.MAC_NOTE + '\n'
        + (PRICING_BUY_OFFER_SCRIPT if slug == "pricing" else "")
        + (AFTER_DOWNLOAD_SCRIPT if slug == "download" else "")
        + "</body>\n</html>\n"
    )
    page = render(page, OFFER)
    path = f"{slug}/index.html"
    if not tail:
        page = strip_page(path, page)
    return windows_switch.render(page, path, url) if url is not None else page


def main(argv: list[str]) -> int:
    check = "--check" in argv
    changed = False
    for slug in (*PAGES, *HELP_PAGES):
        path = f"{slug}/index.html"
        out = ROOT / path
        new = build(slug)
        same = out.exists() and out.read_text(encoding="utf-8") == new
        changed |= not same
        print(f"  /{slug}/: {'unchanged' if same else ('would write' if check else 'written')}")
        if not check and not same:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(new, encoding="utf-8")
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
