"""Check chip bandwidth guides, including folder URLs and dates."""
from datetime import date
from html import unescape
from itertools import combinations
import re

from build_chip_bandwidth_pages import (
    COMPARISON, HOST, ROOT, index_groups, local_path, plan, update_links,
)
from build_mac_pages import BANDWIDTH_LINKS, BASELINE_CHIP, INDEX_LINKS, bandwidth, catalogs, gb, render
from near_dup_gate import SHINGLE, THRESHOLD, shingles, words
from product_box import box, current_version, page_tag
from seo_lint import MIN_WORDS, visible_text
from sitemap_lastmod_from_content import compute, main_text, sitemap_entries
from test_mac_pages import Links
from test_page_dates_not_after_last_text_change import calendar_date, declared_dates


def test_chip_coverage_links_and_product_box():
    pages = plan()
    macs, _ = catalogs()
    assert set(pages) == {mac.chip.removeprefix("Apple ") for mac in macs}
    assert {local_path(page.path) for page in pages.values()} == set(
        (ROOT / "macs").glob("*-memory-bandwidth/index.html")
    )
    for route, groups in index_groups(pages).items():
        links = Links(local_path(route).read_text(encoding="utf-8"), route)
        assert {page.path for group in groups for page in group} <= links.anchors.keys(), route
    llms = (ROOT / "llms.txt").read_text(encoding="utf-8").split("## Pages by Mac, chip and RAM\n", 1)[1]
    llms = llms.split("\n## ", 1)[0]
    sitemap = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    old_urls = {page.path.rstrip("/") + ".html" for page in pages.values()}
    assert not any(HOST + url in sitemap or url in llms or local_path(url).exists() for url in old_urls)
    for page in pages.values():
        raw = local_path(page.path).read_text(encoding="utf-8")
        assert HOST + page.path in sitemap
        assert llms.count(f"({HOST}{page.path})") == 1
        assert f'<link rel="canonical" href="{HOST}{page.path}">' in raw
        links = Links(raw, page.path)
        assert not links.external, (page.path, links.external)
        assert len(links.anchors.keys() - {"/", "/dl/outlier", "/buy/outlier"}) >= 3
        for target in links.targets - {"/dl/outlier", "/buy/outlier"}:
            path = ROOT / target.lstrip("/")
            assert path.is_file() or (path / "index.html").is_file(), (page.path, target)
        tag = page_tag(page.path.lstrip("/"))
        assert box(tag, "answer", current_version(), src=f"{tag}-box") in raw, page.path


def test_source_figures_and_word_floor():
    macs, tiers = catalogs()
    titles, descriptions = set(), set()
    for chip, page in plan().items():
        raw = local_path(page.path).read_text(encoding="utf-8")
        day = re.search(r'"dateModified": "(\d{4}-\d{2}-\d{2})"', raw)[1]
        published = re.search(r'"datePublished": "(\d{4}-\d{2}-\d{2})"', raw)[1]
        assert raw == render(page, day, current_version()).replace(
            f'"datePublished": "{day}"', f'"datePublished": "{published}"', 1
        ), page.path
        assert len(re.findall(r"<h1\b", raw)) == 1, page.path
        title = unescape(re.search(r"<title>([^<]+)</title>", raw)[1])
        description = unescape(re.search(r'<meta name="description" content="([^"]+)"', raw)[1])
        assert 0 < len(title) <= 60 and 120 <= len(description) <= 155, page.path
        assert title not in titles and description not in descriptions, page.path
        titles.add(title)
        descriptions.add(description)
        prose = main_text(raw)
        assert len(visible_text(raw, body_only=True).split()) >= MIN_WORDS, page.path
        assert "—" not in prose and "–" not in prose, page.path
        models = [mac for mac in macs if mac.chip == f"Apple {chip}"]
        assert bandwidth(models[0].bandwidth) in page.lead, page.path
        for mac in models:
            assert f'href="{mac.path}">{mac.name}</a></th><td>{gb(mac.ram)}</td>' in raw, page.path
        for tier in tiers:
            assert f"{tier.name}</a></th><td>{tier.floor} GB</td>" in raw, page.path
            if models[0].chip == BASELINE_CHIP:
                assert f"Measured on M1 Ultra, {tier.measured_date}: {tier.speed} tokens/s" in raw
        if models[0].chip != BASELINE_CHIP:
            assert "Measured on M1 Ultra," not in raw, page.path
            assert "Bandwidth estimate:" in raw, page.path
    assert "Bandwidth estimate: 34.7 to 46.3 tokens/s" in local_path(plan()["M3 Max"].path).read_text()
    assert "Bandwidth estimate: 92.6 tokens/s" in local_path(plan()["M2 Ultra"].path).read_text()
    m1 = local_path(plan()["M1"].path).read_text()
    assert "Bandwidth estimate: 7.9 tokens/s" in m1
    assert "Outlier Plus</a></th><td>64 GB</td><td>No supported configuration</td>" in m1


def test_mac_pages_rate_units_and_catalog_bandwidth():
    for path in (ROOT / "macs").rglob("index.html"):
        raw = path.read_text(encoding="utf-8")
        assert not re.search(r"(?<![\d.])1(?:\.0+)?\s+tokens\b", raw), path
        assert not re.search(r"\babout\s+\d+(?:\.\d+)?(?:\s+to\s+\d+(?:\.\d+)?)?\s+GB/s\b", raw), path
    for chip in ("m1-max", "m2-max"):
        raw = local_path(f"/macs/{chip}-memory-bandwidth/").read_text(encoding="utf-8")
        assert "Bandwidth estimate: about 1 token per second" in raw
    raw = local_path("/macs/m3-max-memory-bandwidth/").read_text(encoding="utf-8")
    assert "Bandwidth estimate: about 0.8 to 1 token per second" in raw
    raw = local_path("/macs/m4-max-memory-bandwidth/").read_text(encoding="utf-8")
    assert "Bandwidth estimate: about 1 to 1.4 tokens per second" in raw


def test_bandwidth_overlap():
    guides = {local_path(page.path) for page in plan().values()}
    pages = []
    for path in sorted(ROOT.rglob("*.html")):
        if {".git", "node_modules", "_seo_build"} & set(path.parts):
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        body = re.search(r"<body\b.*?</body>", raw, re.I | re.S)
        tokens = words(body[0] if body else raw)
        if tokens and len(tokens) >= SHINGLE:
            pages.append((path, shingles(tokens)))
    scores = [
        (len(a & b) / len(a | b), left.relative_to(ROOT).as_posix(), right.relative_to(ROOT).as_posix())
        for (left, a), (right, b) in combinations(pages, 2)
        if left in guides or right in guides
    ]
    closest = sorted(scores, reverse=True)[:3]
    assert len(closest) == 3 and closest[0][0] < THRESHOLD, closest
    for score, left, right in closest:
        print(f"{score:.4f} {left} ~ {right}")


def test_bandwidth_dates_and_link_block():
    pages = plan()
    indexes = index_groups(pages)
    new_routes = {page.path for page in pages.values()}
    sitemap = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    changes = compute(ROOT, [HOST + route for route in (*new_routes, *indexes)])
    for url, change in changes.items():
        route = url.removeprefix(HOST)
        raw = local_path(route).read_text(encoding="utf-8")
        declared = declared_dates(raw)
        if route != COMPARISON and route not in INDEX_LINKS:
            visible = re.search(r'<time datetime="([^"]+)">([^<]+)</time>', raw)
            assert calendar_date(visible[1]) == calendar_date(visible[2]), route
            declared.append(("visible", visible[2]))
        sources = {source for source, _ in declared}
        assert sources >= {"JSON-LD dateModified", "meta last-modified"}, route
        assert ("visible" in sources) == (route != "/run/"), route
        assert {calendar_date(value) for _, value in declared} == {change.date}, route
        assert date.fromisoformat(sitemap[url]) == change.date, url
        if route in indexes:
            assert len(BANDWIDTH_LINKS.findall(raw)) == 1, route
            assert update_links(route, raw, indexes[route], sitemap[url]) == raw, route
        else:
            published = re.search(r'"datePublished": "([^"]+)"', raw)[1]
            assert calendar_date(published) <= change.date, route
