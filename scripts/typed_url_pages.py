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
import download_size  # noqa: E402
import windows_switch  # noqa: E402
from founding_offer_strip import strip_home, strip_html, strip_llms, swap_text  # noqa: E402
from stamp_sale_bar_version import SALE_BAR_TAG_PATTERN, sale_bar_tag  # noqa: E402

OFFER_BAR = '<div data-founding '
SALE_BAR_SOURCE = ROOT / "sale-bar.js"
WINDOWS_RELEASE = ROOT / windows_switch.RECORD
BUNDLE_PRICE = '<span data-bundle-price>$79 once</span>'
TURKEY_PAYMENT = "Paying from Turkey? Use a Visa or Mastercard with international online purchases turned on."

# Match the home page's first-paint script and CSS on both generated sales pages.
SALE_SPACE_SCRIPT = '''  <script>
  /* Reserve the sale bar's space before first paint, only while the sale bar script will show it: a sale is on
     and the bar was not closed this session. The windows are that script's SALES; the page test checks
     they match. Closing the bar, or no bar by page load, gives the space back. No sale text here. */
  (function () {
    try {
      var root = document.documentElement, now = Date.now();
      var sales = [["HOLIDAY", Date.UTC(2026, 11, 6, 8, 16, 44), Date.UTC(2027, 0, 1, 4, 59, 59)],
                   ["NEWYEAR", Date.UTC(2027, 0, 1, 5, 0, 0), Date.UTC(2027, 1, 1, 4, 59, 59)]];
      for (var i = 0; i < sales.length; i++) {
        if (now >= sales[i][1] && now <= sales[i][2] && !sessionStorage.getItem("kc-sale-hidden-" + sales[i][0])) {
          root.classList.add("kc-sale-space");
        }
      }
      var free = function () { root.classList.remove("kc-sale-space"); };
      document.addEventListener("click", function (e) {
        if (e.target.closest && e.target.closest('.kc-sale [aria-label="Hide the sale bar"]')) { free(); }
      });
      window.addEventListener("load", function () { if (!document.querySelector("body > .kc-sale")) { free(); } });
    } catch (e) {}
  })();
  </script>
'''
SALE_SPACE_CSS = '''    /* Keep the hero in place when the sale bar arrives. The space is reserved only while the inline
       script in <head> says the sale bar script will show the bar (a sale is on and the bar was not closed). */
    html.kc-sale-space body { position: relative; --sale-bar-space: 44px; padding-top: var(--sale-bar-space); }
    html.kc-sale-space body > .kc-sale { position: absolute !important; inset: 0 0 auto; min-height: var(--sale-bar-space); }
    @media (max-width: 1120px) { html.kc-sale-space body { --sale-bar-space: 64px; } }
    @media (max-width: 650px) { html.kc-sale-space body { --sale-bar-space: 86px; } }
    @media (max-width: 480px) { html.kc-sale-space body { --sale-bar-space: 108px; } }
    @media (max-width: 365px) { html.kc-sale-space body { --sale-bar-space: 130px; } }
    @media (max-width: 285px) { html.kc-sale-space body { --sale-bar-space: 152px; } }
'''

OFFER_CSS = '''    .pbox[data-pbox="answer"] { margin-top: 0; }
    .pbox[data-pbox="answer"] .pbox-buy { background: #0071e3; border-color: transparent; color: #fff; }
    .pbox[data-pbox="answer"] .pbox-dl { background: transparent; border: 1px solid currentColor; color: var(--text); }
    .pbox[data-pbox="answer"] .pbox-btns a { padding-inline: .8rem; }
'''

HOLIDAY_LINE_SCRIPT = '''<script data-hero-sale-script>
(function () {
  var line = document.querySelector('[data-hero-sale]');

  function update() {
    var bar = document.querySelector('body > .kc-sale[aria-label="Holiday sale"]');
    var code = bar && bar.querySelector('strong');
    var lead = bar && bar.querySelector(':first-child');
    var tail = bar && bar.querySelector('span:not(:first-child)');
    line.hidden = !(code && lead && tail);
    if (!line.hidden) {
      line.textContent = (lead.textContent + code.textContent + tail.textContent).trim();
    }
  }

  new MutationObserver(update).observe(document.body, { childList: true });
  update();
})();
</script>
'''

PAGES = {
    "pricing": {"title": "Outlier pricing", "crumb": "pricing", "src": "pricing-page",
                "updated": "2026-12-16",  # Windows model availability
                "description": "Compare Outlier Free and Pro for Mac. Nano and Lite are free. Pay once for Pro, with no subscription and a 30-day refund."},
    "download": {"title": "Download Outlier", "crumb": "download", "src": "download-page",
                 "updated": "2026-12-16",  # Windows model availability
                 "description": f"Download Outlier for Mac: free to start, signed and notarized, for Apple silicon on {product_box.OS_REQ}."},
}

HELP_PAGES = {
    "support": {"title": "Outlier support", "anchor": "contact",
                "description": "Find the support email on the Outlier help page.", "link": "Contact support"},
    "faq": {"title": "Outlier FAQ", "anchor": "faq",
            "description": "Read common questions and answers on the Outlier help page.", "link": "Read the FAQ"},
    "docs": {"title": "Outlier docs", "anchor": "install",
             "description": "Find install steps and guides on the Outlier help page.", "link": "Install Outlier"},
    "contact": {"title": "Contact Outlier", "anchor": "contact",
                "description": "Find the contact email on the Outlier help page.", "link": "Contact Matthew"},
    "refund": {"title": "Outlier refunds", "anchor": "refund",
               "description": "Read the refund terms and how to ask on the Outlier help page.", "link": "Ask for a refund"},
    "changelog": {"title": "Outlier changelog", "anchor": "updates",
                  "description": "Find app update details on the Outlier help page.", "link": "Read about updates"},
}


FAQ = (
    ("Is it a subscription?", "No. Pro is one payment for the Outlier Lifetime Licence. There is no subscription or renewal. Local generation is never metered or charged per token."),
    ("What do Outlier and the bundle cost?", "Outlier is $39 once and the bundle is $79 once. Nano and Lite stay free."),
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
    <p>On Mac, Nano needs 6 GB of memory and Lite needs 12 GB, so both fit a 16 GB MacBook Air. Quick needs 16 GB to load and wants 24 GB. Core and Vision need 24 GB.</p>
""")


def download_details() -> str:
    return ("""    <h2>What is free, and what does Pro add?</h2>
    <p>Start with free local chat and saved sessions. Nano 4B and Lite 9B come with the model picker, model downloads and an 8K context window per conversation. There is no account to set up.</p>
    <p>Pro adds Quick, Core, Vision and Plus. It also adds the coding agent, local memory, projects, a 128K context window and on-device fine-tuning. The Outlier Lifetime Licence is one payment, with no subscription or renewal. It covers up to 3 Macs at a time and includes future model releases for as long as Outlier exists. Read the <a href="/pricing/">Free and Pro pricing</a> before you buy.</p>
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
        for q, a in DOWNLOAD_FAQ))


def pricing_content() -> str:
    return """    <p class="lead">Start with Free for everyday chat on your Mac. Choose Pro for the other four model tiers and every feature. Both plans run local AI on your own Mac. There is no monthly plan and no token bill.</p>
    <h2>Free: Nano and Lite</h2>
    <p>Free costs $0 and stays free. It is for everyday private chat, with no account needed. It includes:</p>
    <ul>
      <li>Nano 4B and Lite 9B.</li>
      <li>Local chat and saved sessions.</li>
      <li>The model picker and model downloads.</li>
      <li>An 8K context window per conversation.</li>
    </ul>
    <p>On Mac, Nano needs 6 GB of memory and Lite needs 12 GB. Both fit a 16 GB MacBook Air. Start here to see how local chat works before you pay.</p>
    <h2>Pro: the Outlier Lifetime Licence</h2>
    <p>Pro adds Quick, Core, Vision and Plus to Nano and Lite. The Mac app includes all six tiers and every feature, including the coding agent, local memory, projects, a 128K context window and on-device fine-tuning. The coding agent reads your codebase, edits files and runs your tests. Quick needs 16 GB to load and wants 24 GB. Core and Vision need 24 GB.</p>
    <p>The licence activates on up to 3 Macs at a time. Pay once to keep everything Pro has, including future model releases, for as long as Outlier exists. There is no subscription, no renewal and no per-token charge for local generation.</p>
"""


def pricing_privacy_box() -> tuple[str, str]:
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    box = re.search(r'^  <div id="home-stays-leaves" class="nosub">\n.*?^  </div>\n', home, re.M | re.S)
    css = re.search(r'^    \.nosub\{.*?^    @media \(max-width:560px\)\{\.nosub\{[^\n]*\n', home, re.M | re.S)
    if not box or not css:
        raise ValueError("Missing home privacy box or its styles")
    markup = box[0].replace('id="home-stays-leaves"', 'id="pricing-stays-leaves"', 1)
    markup = markup.replace('class="btn btn-ghost btn-sm" href="/privacy.html"', 'href="/privacy.html"', 1)
    return indent(markup, "  "), css[0]


def pricing_faq(privacy_box: str) -> str:
    return ("    <h2>Mac requirements and refunds</h2>\n"
            "    <p>Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>\n"
            "    <p>Refund window: 30 days, no questions asked. To get a refund, email "
            '<a href="mailto:matt@outlier.host?subject=Refund%20request">matt@outlier.host</a>. '
            'Read the <a href="/terms.html">terms</a> for the licence details.</p>\n'
            + privacy_box + "    <h2>Pricing FAQ</h2>\n" + "".join(
                "    <h3>" + html.escape(q) + "</h3>\n    <p>"
                + html.escape(a).replace("$79 once", BUNDLE_PRICE) + "</p>\n"
                for q, a in FAQ))


def bundle_sale_script() -> str:
    source = SALE_BAR_SOURCE.read_text(encoding="utf-8")
    sales = re.search(r"\bvar SALES = (\[.*?\]);", source, re.S)
    if not sales:
        raise ValueError(f"No SALES table in {SALE_BAR_SOURCE}")
    return """<script data-bundle-sale>
(function () {
  var SALES = """ + sales[1] + """;
  var now = Date.now();
  var sale = SALES.find(function (s) { return now >= s.starts && now <= s.ends; });
  if (!sale) return;
  // Match affiliate-hub checkout by rounding each app's discount in cents.
  var cents = [2900, 3900, 3900].reduce(function (total, price) {
    return total + (price - Math.round(price * sale.bp / 10000));
  }, 0);
  if (cents >= 7900) return;
  var text = "$" + (cents / 100).toFixed(2) + " once through " + sale.endsText.split(" at ")[0];
  document.querySelectorAll("[data-bundle-price]").forEach(function (price) {
    price.textContent = text;
  });
})();
</script>
"""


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


def _shell() -> tuple[str, str, str, str]:
    """(head, nav, footer, tail) from /about/, so the pages carry the site's own chrome."""
    s = (ROOT / "about" / "index.html").read_text(encoding="utf-8")
    head = s[s.index("<head>") + len("<head>"):s.index("</head>")]
    head = re.sub(SALE_BAR_TAG_PATTERN + "\n", "", head)
    nav = s[s.index("<nav>"):s.index("</nav>") + len("</nav>")]
    footer = s[s.index("<footer>"):s.index("</footer>") + len("</footer>")]
    tail_start = s.find(OFFER_BAR)
    tail = s[tail_start:s.index('<script data-pbox-script>', tail_start)] if tail_start != -1 else ""
    return head, nav, footer, tail


def _page_head(head: str, slug: str, meta: dict, extra_css: str = "") -> str:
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
        h += '  <meta name="robots" content="noindex">\n'
    if slug in {"pricing", "download"}:
        h = h.replace("  <style>", SALE_SPACE_SCRIPT + "  <style>", 1)
        h = h.replace("  </style>", SALE_SPACE_CSS + OFFER_CSS + extra_css + "  </style>", 1)
        faq = FAQ if slug == "pricing" else DOWNLOAD_FAQ
        schema = [
            {"@context": "https://schema.org", "@type": "WebPage", "name": meta["title"],
             "url": url, "dateModified": meta["updated"]},
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faq]},
        ]
        h += "".join('<script type="application/ld+json">' + json.dumps(v) + '</script>\n' for v in schema)
    price_script = '<script src="/js/offer-price.js" defer></script>\n' if slug in {"pricing", "download"} else ""
    return h + product_box.STYLE + price_script + sale_bar_tag(SALE_BAR_SOURCE) + "\n"


def build(slug: str) -> str:
    meta = PAGES[slug] if slug in PAGES else HELP_PAGES[slug]
    head, nav, footer, tail = _shell()
    if slug in HELP_PAGES:
        releases = ('    <p><a href="https://github.com/Outlier-host/outlier-app-releases/releases">GitHub releases</a></p>\n'
                    if slug == "changelog" else "")
        return (
            '<!DOCTYPE html>\n<html lang="en">\n<head>' + _page_head(head, slug, meta) + '</head>\n<body>\n'
            + nav + '\n<article>\n  <div class="wrap">\n'
            + f'    <h1>{meta["title"]}</h1>\n'
            + f'    <p>{meta["description"]}</p>\n'
            + f'    <p><a href="/help/#{meta["anchor"]}">{meta["link"]}</a></p>\n'
            + releases + '  </div>\n</article>\n\n' + footer + '\n' + tail
            + '<script src="/js/mac-only.js?v=20261123" defer></script>\n</body>\n</html>\n'
        )
    version = product_box.current_version()
    box = product_box.box(f"{slug}-page", "answer", version, src=meta["src"])
    # The shared box renders the regular price as plain text after the old sale.
    # Give it the same price span in either state before using it in the offer.
    if product_box.AFTER_SALE:
        box = re.sub(r'(<p class="pbox-price">Outlier Pro)(: [^<]+)(</p>)',
                     r'\1<span data-pbox-regular>\2</span>\3', box, count=1)
    price = re.search(r'<span data-pbox-regular>: ([^<]+)</span>', box)[1]
    offer = (f'<p class="pbox-price">Outlier Pro is <span data-pbox-regular>{price}</span> '
             'for a lifetime licence. No subscription.</p>\n'
             '<p data-hero-sale hidden></p>\n'
             '<p>Runs on your own chip. Chat privately with Wi-Fi off. On Mac, Pro adds bigger models and the coding agent.</p>\n')
    box = box.replace(product_box.LEAD, '<p>Outlier is AI without the data center.</p>', 1)
    box = re.sub(r'<p class="pbox-price">.*?</p>\n', lambda _: offer, box, count=1)
    bundle_price = product_box.price_spans("$79 once", "Black Friday sale: $34.99 once through December 2. Then $79")
    if slug == "pricing" and product_box.AFTER_SALE:
        bundle_price = f'<span data-pbox-regular>{bundle_price}</span>'
    if bundle_price == "$79 once":
        bundle_price = BUNDLE_PRICE
    else:
        bundle_price = bundle_price.replace('data-pbox-regular>', 'data-pbox-regular data-bundle-price>', 1)
    bundle = ('<p class="pbox-req">Or all three apps, Outlier, Crisp and Check Engine SEO, '
              + bundle_price
              + f'. <a href="https://kerr-affiliate-hub.kerrco.workers.dev/buy/bundle?src=outlier-{slug}-bundle" rel="nofollow noopener">Get the bundle</a>.</p>\n')
    box = re.sub(r'(<p class="pbox-btns">)(<a class="pbox-dl" [^>]+>)Download free</a> '
                 r'(<a class="pbox-buy" [^>]+>)Buy Pro</a></p>',
                 r'\1\3Buy Outlier Pro</a> \2Download for Mac</a></p>',
                 box, count=1)
    box = box.replace('</div>\n', bundle + '</div>\n', 1)
    extra_css = ""
    if slug == "pricing":
        box = box.replace(f"{product_box.TAX}</p>", f"{product_box.TAX} {TURKEY_PAYMENT}</p>", 1)
        privacy_box, extra_css = pricing_privacy_box()
        content = pricing_content() + pricing_faq(privacy_box) + product_box.end_box("pricing", version, requirements=False)
    else:
        content = download_content(version) + download_details()
    page = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>" + _page_head(head, slug, meta, extra_css) + "</head>\n<body>\n"
        + nav + "\n<article>\n  <div class=\"wrap\">\n"
        + f"    <div class=\"crumb\"><a href=\"https://outlier.host/\">Outlier</a> &nbsp;›&nbsp; {meta['crumb']}</div>\n"
        + f"    <h1>{meta['title']}</h1>\n"
        + box
        + f'    <p class="updated-pill">Last updated {meta["updated"]}</p>\n'
        + '    <p class="byline">By Matthew Kerr &middot; founder, Outlier</p>\n'
        + content
        + "    <p><a href=\"https://outlier.host/\">← Back to outlier.host</a></p>\n"
        + "  </div>\n</article>\n\n" + footer + "\n" + tail + product_box.SCRIPT
        + '<script src="/js/mac-only.js?v=20261123" defer></script>\n' + HOLIDAY_LINE_SCRIPT + bundle_sale_script()
        + "</body>\n</html>\n"
    )
    path = f"{slug}/index.html"
    if not tail:
        page = strip_page(path, page)
    url = windows_switch.live_installer_url(WINDOWS_RELEASE)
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
