#!/usr/bin/env python3
"""Check links to the company, sister sites, and company workers.

WHY. On 2026-09-15 a "From the same builder" block went onto 171 pages and the byline
linked to builtbykerr.com on 116 more; on 09-17 every footer got a six-link list of
the sister sites. Bing impressions for outlier.host went from 45-89 a day to 8 on
09-15 and to 0 (1 on three days) every day after, while Bing kept crawling and
reported no errors. Sitewide links between commonly owned sites are a textbook link
scheme, and Bing feeds ChatGPT search, Copilot and DuckDuckGo, which is where the
first buyers came from. The block even reused class="related" so that seo_lint's
duplicate check would skip it.

THE RULE, as a class rather than this one instance:
  - sister sites may be linked only from about/index.html;
  - kerrandcompanyholdings.com (the footer's "Made by Kerr & Company") at most once
    a page;
  - kerrco.workers.dev links may appear on other pages for checkout and email;
  - every anchor to these hosts needs both nofollow and noopener;
  - text files may name the sister products but may not carry their URLs.
Hosts are matched by HOST (www. and subdomains included), never by substring, so
"crispvideo.app.example" is not ours and "www.crispvideo.app" is.

Refuses (exit 1) on a tree with fewer than MIN_PAGES pages: an empty scan is not a
clean one (meta_gate checks this).

    python3 scripts/sister_link_gate.py .
"""
from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

# From the ops sibling-link gate's --print-hosts plus the company workers.
# outlier.host is the site being checked.
SISTERS = (
    "crispvideo.app", "docketseo.app", "adplaybook.app", "bookbreaker.bet",
    "builtbykerr.com", "matthewkerr.dev", "checkengineseo.com", "counttwice.app",
    "mindtheminutes.com",
)
PARENT = "kerrandcompanyholdings.com"
WORKERS = "kerrco.workers.dev"
SISTER_PAGES = {"about/index.html"}
TEXT_EXT = (".txt", ".md", ".xml", ".json")
MIN_PAGES = 50
URL = re.compile(r"""https?://[^\s"'<>)\]]+""", re.I)


def ours(url: str) -> str | None:
    """The domain of ours this URL points at, or None."""
    try:
        host = (urlparse(url.strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    for d in SISTERS + (PARENT, WORKERS):
        if host == d or host.endswith("." + d):
            return d
    return None


class SisterLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        # HTML uses the first value when an attribute is repeated.
        attributes = dict(reversed(attrs))
        href = attributes.get("href") or ""
        domain = ours(href)
        if domain:
            tokens = (attributes.get("rel") or "").lower().split()
            self.links.append((href, domain, set(tokens)))


def sister_links(raw: str):
    parser = SisterLinks()
    parser.feed(raw)
    parser.close()
    return parser.links


def main(root: str = ".") -> int:
    base = Path(root)
    pages = sorted(p for p in base.rglob("*.html") if ".git" not in p.parts and "node_modules" not in p.parts)
    texts = sorted(p for p in base.rglob("*") if p.suffix in TEXT_EXT and p.is_file()
                   and ".git" not in p.parts and "node_modules" not in p.parts and "scripts" not in p.parts)
    print(f"sister_link_gate: {len(pages)} pages, {len(texts)} text files under {root}")
    if len(pages) < MIN_PAGES:
        print(f"FAIL: only {len(pages)} pages found (expected >= {MIN_PAGES}); not reporting clean.")
        return 1
    bad: list[str] = []
    for p in pages:
        rel = p.relative_to(base).as_posix()
        html = p.read_text(encoding="utf-8", errors="replace")
        links = sister_links(html)
        hits = [domain for _, domain, _ in links]
        sis = sorted({d for d in hits if d in SISTERS})
        if sis and rel not in SISTER_PAGES:
            bad.append(f"{rel}: links {', '.join(sis)}")
        if hits.count(PARENT) > 1:
            bad.append(f"{rel}: links {PARENT} {hits.count(PARENT)} times (at most once)")
        for href, _, tokens in links:
            missing = {"nofollow", "noopener"} - tokens
            if missing:
                bad.append(f"{rel}: {href} missing rel tokens {', '.join(sorted(missing))}")
    for p in texts:
        rel = p.relative_to(base).as_posix()
        if rel == "sitemap.xml" or rel.endswith("baseline.json"):
            continue
        sis = sorted({d for d in (ours(u) for u in URL.findall(p.read_text(encoding="utf-8", errors="replace")))
                      if d in SISTERS})
        if sis:
            bad.append(f"{rel}: carries URLs of {', '.join(sis)} (name the products in text instead)")
    if bad:
        print(f"FAIL: {len(bad)} cross-site link problem(s):")
        for b in bad[:60]:
            print("  " + b)
        return 1
    print("PASS: sister links use nofollow and noopener, with at most one company link per page")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
