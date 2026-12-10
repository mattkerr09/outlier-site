"""Compare the published Mac guide tables with the interactive checker."""
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import unquote, urljoin, urlsplit

from build_chip_bandwidth_pages import COMPARISON, guide_path
from build_mac_checker import rows, verdict
from build_mac_pages import HOST, HUB, INDEX_LINKS, ROOT, catalogs, chip_path, local_path, ram_path
from sitemap_lastmod_from_content import sitemap_entries
from test_page_dates_not_after_last_text_change import declared_dates
from visible_dateline_gate import visible_text_of


def read(route):
    return local_path(route).read_text(encoding="utf-8")


def checker_labels():
    raw = read("/tools/can-my-mac-run-it/")
    return dict(re.findall(r"(\w+): '([^']+)'", re.search(r"var LABEL = \{(.*?)\}", raw)[1]))


def cells(row):
    return [unescape(re.sub(r"<[^>]+>", "", cell.split("<br>", 1)[0])).strip()
            for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S)]


def table_rows(raw, caption):
    table = re.search(rf"<table><caption>{re.escape(caption)}[^<]*</caption>(.*?)</table>", raw, re.S)
    assert table, caption
    headers, *records = [cells(row) for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table[1], re.S)]
    return headers, records


def sizes(text):
    return {int(value) for value in re.findall(r"(\d+) GB", text)}


def memory_cells(raw, caption, capacities):
    headers, records = table_rows(raw, caption)
    columns = {ram: headers.index(f"{ram} GB") for ram in capacities}
    return {(row[0], ram): row[index] for row in records for ram, index in columns.items()}


def test_mac_fit_parity():
    labels = checker_labels()
    macs, tiers = catalogs()
    models = rows("models.csv")
    capacities = sorted({ram for mac in macs for ram in mac.ram})
    expected = {(model["display_name"], ram): labels[verdict(model["tier_id"], model, ram)[0]]
                for model in models for ram in capacities}
    name_by_short = {name.removeprefix("Outlier "): name for name, _ in expected}

    def check(route, shown, names, rams):
        pairs = {(name, ram) for name in names for ram in rams}
        assert shown.keys() == pairs, (route, pairs - shown.keys(), shown.keys() - pairs)
        for pair, actual in shown.items():
            if actual != expected[pair]:
                failures.append(f"{route} {pair[0]} at {pair[1]} GB: {actual!r}, expected {expected[pair]!r}")

    failures = []
    names = [model["display_name"] for model in models]
    # Check the known regression first so the failure shows the 18 GB verdict.
    for mac in sorted(macs, key=lambda mac: 18 not in mac.ram):
        shown = memory_cells(read(mac.path), "Outlier tiers on ", mac.ram)
        check(mac.path, shown, names, mac.ram)
    assert not failures, "\n".join(failures[:12])

    for tier in tiers:
        headers, records = table_rows(read(tier.path), "Qualifying memory options for ")
        columns = {label: headers.index(label) for label in labels.values()}
        assert len(macs) == len(records), tier.path
        for mac, row in zip(macs, records):
            assert row[0] == mac.name
            shown = {(tier.name, ram): label for label, index in columns.items() for ram in sizes(row[index])}
            assert sum(len(sizes(row[index])) for index in columns.values()) == len(shown), (tier.path, row)
            check(tier.path, shown, [tier.name], mac.ram)

    for ram in capacities:
        route = ram_path(ram)
        if not route.startswith("/macs/ram-"):
            continue  # This capacity links to an existing page or to a tested Mac table.
        _, records = table_rows(read(route), "Outlier tiers at ")
        check(route, {(row[0], ram): row[1] for row in records}, names, [ram])

    for chip in sorted({mac.chip for mac in macs}):
        rams = sorted({ram for mac in macs if mac.chip == chip for ram in mac.ram})
        route = guide_path(chip.removeprefix("Apple "))
        check(route, memory_cells(read(route), "Writing speeds by Outlier model", rams), names, rams)
        route = chip_path(chip)
        if local_path(route).exists():
            headers, records = table_rows(read(route), "Outlier model choices on ")
            columns = {label: headers.index(label) for label in labels.values()}
            shown = {}
            for row in records:
                ram, = sizes(row[0])
                for label, index in columns.items():
                    for short in re.split(r", | and ", row[index]):
                        if short == "None":
                            continue
                        pair = (name_by_short[short], ram)
                        assert pair not in shown, (route, pair)
                        shown[pair] = label
            check(route, shown, names, rams)
    assert not failures, "\n".join(failures)

    quick = next(model for model in models if model["tier_id"] == "quick")
    status, reason = verdict("quick", quick, 18)
    for route in (HUB, *INDEX_LINKS):
        raw = read(route)
        if route != HUB:
            raw = raw.split("<!-- mac-pages:start -->", 1)[1].split("<!-- mac-pages:end -->", 1)[0]
        assert f"<q>{labels[status]}</q>" in raw and reason in unescape(raw), route


def mac_pages():
    return sorted((ROOT / "macs").rglob("*.html"))


def test_mac_copy_uses_outlier_voice():
    pronoun = re.compile(r"\b(?:I(?:['’](?:d|ll|m|ve))?|my|me)\b", re.I)
    failures = []
    for path in mac_pages():
        raw = path.read_text(encoding="utf-8")
        if matches := pronoun.findall(visible_text_of(raw.split("<body>", 1)[1])):
            failures.append((path.relative_to(ROOT), matches))
    assert not failures, failures


class CopyReferences(HTMLParser):
    boundary = {"article", "div", "h1", "h2", "li", "p", "th", "td", "br", "footer", "header"}
    phrase = re.compile(r"\bthe\s+(?:[\w'’]+(?:[.-][\w'’]+)*\s+)+?guide\b", re.I)

    def __init__(self):
        super().__init__()
        self.copy = ""
        self.links = []
        self.anchor = None
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in self.boundary:
            self.handle_data("\0")
        if tag == "a":
            self.anchor = (len(self.copy), dict(attrs).get("href"))
        if tag in {"script", "style"}:
            self.skip = True

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            start, href = self.anchor
            if href:
                self.links.append((start, len(self.copy), href))
            self.anchor = None
        if tag in {"script", "style"}:
            self.skip = False
        if tag in self.boundary:
            self.handle_data("\0")

    def handle_data(self, data):
        if not self.skip:
            self.copy += data


def test_mac_guide_references_link_to_pages():
    failures = []
    for path in mac_pages():
        parser = CopyReferences()
        parser.feed(path.read_text(encoding="utf-8").split("<body>", 1)[1])
        parser.close()
        route = "/" + path.relative_to(ROOT).as_posix().removesuffix("index.html")
        for match in parser.phrase.finditer(parser.copy):
            href = next((href for start, end, href in parser.links if start <= match.start() and match.end() <= end), "")
            target = urlsplit(urljoin(HOST + route, href))
            if not href or target.netloc != "outlier.host" or not local_path(unquote(target.path)).is_file():
                failures.append((route, match[0], href))
    assert not failures, failures


def test_hub_dates_preserve_existing_visible_dates():
    sitemap = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    for route in (*INDEX_LINKS, COMPARISON):
        raw = read(route)
        assert ("Pages by Mac, chip and RAM" if route in INDEX_LINKS else "Memory bandwidth by chip") in raw
        dates = dict(declared_dates(raw))
        assert ("visible" in dates) == (route != "/run/"), (route, dates)
        assert dates["JSON-LD dateModified"] == dates["meta last-modified"] == sitemap[HOST + route], route
        if route == "/run/":
            assert "last updated" not in visible_text_of(raw).lower()
        else:
            assert dates["visible"] == sitemap[HOST + route], route
