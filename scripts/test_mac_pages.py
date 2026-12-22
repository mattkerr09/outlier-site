"""Check the generated guides and the links that make them discoverable."""
from collections import Counter
from datetime import date
from html import unescape
from html.parser import HTMLParser
from itertools import combinations
import re
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from build_chip_bandwidth_pages import COMPARISON, plan as plan_bandwidth
from build_mac_pages import HOST, HUB, INDEX_LINKS, REFERENCE, ROOT, catalogs, local_path, plan
from near_dup_gate import THRESHOLD, shingles, words
from seo_lint import visible_text
from sitemap_lastmod_from_content import compute, main_text, sitemap_entries
from test_page_dates_not_after_last_text_change import calendar_date, declared_dates


class Links(HTMLParser):
    def __init__(self, raw, path):
        super().__init__()
        self.anchors = {}
        self.targets = set()
        self.external = set()
        self.path = path
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        attribute = {"a": "href", "img": "src", "script": "src", "link": "href"}.get(tag)
        value = attrs.get(attribute)
        if not value:
            return
        url = urlsplit(urljoin(HOST + self.path, value))
        if url.netloc != "outlier.host":
            if tag == "a":
                self.external.add(value)
            return
        path = unquote(url.path)
        if tag == "a":
            self.anchors[path] = (url, attrs)
        self.targets.add(path)


def new_guides():
    return {page.path: local_path(page.path).read_text(encoding="utf-8") for page in plan()}


def test_mac_page_counts_and_direct_links():
    guides = new_guides()
    pages = plan()
    counts = Counter(page.series for page in pages)
    assert counts == {"Mac": 25, "Tier": 6, "Chip": 5, "RAM": 7, "Hub": 1}, counts
    actual = {"/" + path.parent.relative_to(ROOT).as_posix() + "/"
              for path in (ROOT / "macs").rglob("index.html")}
    bandwidth_guides = {page.path for page in plan_bandwidth().values()}
    assert len(actual) == 59
    assert actual == guides.keys() | bandwidth_guides
    assert len(guides) == sum(counts.values())

    indexes = {path: Links(local_path(path).read_text(encoding="utf-8"), path)
               for path in (*INDEX_LINKS, HUB)}
    sitemap = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    llms = (ROOT / "llms.txt").read_text(encoding="utf-8").split("## Pages by Mac, chip and RAM\n", 1)[1]
    llms = llms.split("\n## ", 1)[0]
    for path, raw in guides.items():
        assert HOST + path in sitemap, path
        assert llms.count(f"({HOST}{path})") == 1, path
        assert sum(path in index.anchors for source, index in indexes.items() if source != path) >= 3, path
        links = Links(raw, path)
        assert not links.external, (path, links.external)
        assert len(links.anchors.keys() - {path, "/", "/dl/outlier", "/buy/outlier"}) >= 3, path
        for target in links.targets - {"/dl/outlier", "/buy/outlier"}:
            local = ROOT / target.lstrip("/")
            assert local.is_file() or (local / "index.html").is_file(), (path, target)
        download, dl_attrs = links.anchors["/dl/outlier"]
        buy, buy_attrs = links.anchors["/buy/outlier"]
        assert parse_qs(download.query)["src"] == parse_qs(buy.query)["src"], path
        assert "nofollow" in dl_attrs["rel"].split() and "nofollow" in buy_attrs["rel"].split(), path
    for path in ("/will-it-run/mac-8gb/", "/will-it-run/mac-16gb/", "/will-it-run/mac-24gb/"):
        assert path in indexes[HUB].anchors
    print(f"{len(guides)} guides: {dict(counts)}. Sitemap: {len(sitemap)} URLs.")


def test_mac_page_copy_and_number_sources():
    guides = new_guides()
    expected_macs, tiers = catalogs()
    assert {mac.path for mac in expected_macs} <= guides.keys()
    titles, descriptions = set(), set()
    for path, raw in guides.items():
        assert len(re.findall(r"<h1\b", raw)) == 1, path
        title = unescape(re.search(r"<title>([^<]+)</title>", raw)[1])
        description = unescape(re.search(r'<meta name="description" content="([^"]+)"', raw)[1])
        assert title not in titles and description not in descriptions, path
        titles.add(title)
        descriptions.add(description)
        body = visible_text(raw, body_only=True)
        assert len(main_text(raw).split()) > 300 and len(body.split()) > 300, path
        assert "\u2014" not in body and "\u2013" not in body, path
        for attributes, row in re.findall(r"<tr([^>]*)>(.*?)</tr>", raw, re.S):
            if "<td>" not in row:
                continue
            assert "data-source-row" in attributes, (path, row)
            if re.search(r"\d", row):
                sources = r"catalog|Apple specs|Apple memory options|memory floor|M1 Ultra|Bandwidth estimate"
                assert re.search(sources, row), (path, row)
            if re.search(r"\d tokens?(?:/s| per second)", row):
                assert re.search(r"Bandwidth estimate|Measured on M1 Ultra, \d{4}-\d{2}-\d{2}", row), (path, row)
                if "Bandwidth estimate" in row:
                    assert "scaled by" in body.lower() or "scales the" in body.lower(), path

    for tier in tiers:
        guide = guides[tier.path]
        if tier.speed:
            assert f'measured on m1 ultra, {tier.measured_date}: {tier.speed} tokens/s' in guide.lower()
        else:  # 2026-12-22: no speed on record, so the page states none
            assert 'measured on m1 ultra' not in guide.lower(), tier.path
        assert f"{tier.disk} GB" in guide and f"{tier.minimum} GB" in guide and f"{tier.peak} GB" in guide

    studio = guides["/macs/m1-ultra-mac-studio/"]
    assert "Bandwidth estimate" not in studio
    measured = [tier for tier in tiers if tier.speed]
    for tier in measured:
        assert f"Measured on M1 Ultra, {tier.measured_date}: {tier.speed} tokens/s" in studio
    assert studio.count("Measured on M1 Ultra,") == len(measured)
    # Check both ends of a ranged chip, and a Mac that never meets the Plus floor.
    # 2026-12-22: Nano reads 82.3 on 1.11.1025 in the app's normal settings (models.csv; ops qa/speed/raw_1.11.1025_20261222T093713Z.json)
    assert "Bandwidth estimate: 30.9 to 41.1 tokens/s" in guides["/macs/m3-max-macbook-pro/"]
    air = guides["/macs/m2-macbook-air/"]
    assert "Bandwidth estimate: 10.3 tokens/s" in air
    assert "No supported configuration" in air


def test_mac_page_overlap():
    guides = new_guides()
    all_pages = {}
    for path in sorted(ROOT.rglob("*.html")):
        if {".git", "node_modules", "_seo_build"} & set(path.parts):
            continue
        relative = path.relative_to(ROOT).as_posix()
        page = "/" + relative.removesuffix("index.html")
        tokens = words(path.read_text(encoding="utf-8", errors="replace"))
        if tokens and len(tokens) >= 5:
            all_pages[page] = shingles(tokens)
    scores = []
    for (left, first), (right, second) in combinations(all_pages.items(), 2):
        if left in guides or right in guides:
            scores.append((len(first & second) / len(first | second), left, right))
    closest = sorted(scores, reverse=True)[:3]
    assert len(closest) == 3 and closest[0][0] < THRESHOLD, closest
    for score, left, right in closest:
        print(f"{score:.4f} {left} ~ {right}")


def test_mac_page_dates_follow_text():
    guides = new_guides()
    # These hub indexes showed a dateline at the live base, c47c212e7.
    visible_indexes = {"/will-it-run/", REFERENCE, COMPARISON}
    urls = [HOST + path for path in (*guides, *INDEX_LINKS, COMPARISON)]
    sitemap = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    changes = compute(ROOT, urls)
    for url, change in changes.items():
        path = url.removeprefix(HOST)
        raw = guides[path] if path in guides else local_path(path).read_text(encoding="utf-8")
        dates = declared_dates(raw)
        if path in guides:
            figures = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">([^<]+)</time>', raw)
            assert calendar_date(figures[1]) == calendar_date(figures[2]), path
            assert '"datePublished"' in raw
            published = re.search(r'"datePublished": "(\d{4}-\d{2}-\d{2})"', raw)[1]
            assert date.fromisoformat(published) <= calendar_date(figures[2]), path
            dates.append(("visible", figures[2]))
        sources = {name for name, _ in dates}
        assert sources >= {"JSON-LD dateModified", "meta last-modified"}, path
        assert ("visible" in sources) == (path in guides or path in visible_indexes), (path, dates)
        for source, value in dates:
            assert calendar_date(value) <= change.date, (url, source, value, change.date)
        assert date.fromisoformat(sitemap[url]) == change.date, url
        assert {calendar_date(value) for _, value in dates} == {change.date}, (url, dates)
