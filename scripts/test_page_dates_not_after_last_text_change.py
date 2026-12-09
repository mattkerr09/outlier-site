"""Page datelines may be older than the main text, with one day of leeway."""
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
import re

from meta_lastmod_sync import JSONLD_BLOCK
from sitemap_lastmod_from_content import ROOT, compute, page_path, sitemap_entries
from visible_dateline_gate import visible_text_of


ISO_DATE = r"\d{4}-\d{2}-\d{2}"
DISPLAY_DATE = (
    rf"{ISO_DATE}|\d{{1,2}} [A-Za-z]+ \d{{4}}|[A-Za-z]+ \d{{1,2}},? \d{{4}}|[A-Za-z]+ \d{{4}}"
)
LAST_UPDATED = re.compile(rf"\bLast updated\s*:?\s*({DISPLAY_DATE})\b", re.I)
UPDATED_BADGE = re.compile(r'<span\s+class="updated-pill"[^>]*>(.*?)</span>', re.I | re.S)
BARE_UPDATED = re.compile(rf"^Updated\s*:?\s*({DISPLAY_DATE})\b", re.I)
JSONLD_DATE = re.compile(rb'"dateModified"\s*:\s*"([^"]+)"')
META_NAMES = {"last-modified", "article:modified_time"}


class ModifiedMeta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = []

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            attrs = dict(attrs)
            for key in ("name", "property", "http-equiv"):
                name = (attrs.get(key) or "").lower()
                if name in META_NAMES:
                    self.dates.append((f"meta {name}", attrs.get("content") or ""))
                    break


def calendar_date(value):
    if re.match(rf"^{ISO_DATE}(?:[Tt ]|$)", value):
        return date.fromisoformat(value[:10])
    for month in ("%B", "%b"):
        for fmt in (f"%d {month} %Y", f"{month} %d %Y", f"{month} %Y"):
            try:
                return datetime.strptime(value.replace(",", ""), fmt).date()
            except ValueError:
                continue
    raise ValueError(f"unrecognized date {value!r}")


def declared_dates(raw):
    visible = LAST_UPDATED.findall(visible_text_of(raw))
    for badge in UPDATED_BADGE.findall(raw):
        visible.extend(BARE_UPDATED.findall(visible_text_of(badge)))
    meta = ModifiedMeta()
    meta.feed(raw)
    meta.close()
    return ([("visible", value) for value in visible]
            + [("JSON-LD dateModified", value.decode("utf-8"))
               for block in JSONLD_BLOCK.findall(raw.encode("utf-8"))
               for value in JSONLD_DATE.findall(block)]
            + meta.dates)


def test_page_dates_not_after_last_text_change():
    entries = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    claims = {}
    for url in entries:
        dates = declared_dates(page_path(ROOT, url).read_text(encoding="utf-8"))
        if dates:
            claims[url] = dates
    assert claims, "no page datelines found in the sitemap"

    changes = compute(ROOT, claims)
    failures = []
    for url, dates in claims.items():
        text_date = changes[url].date
        latest = text_date + timedelta(days=1)  # Same upper bound as the sitemap check.
        late = [f"{source} {value}" for source, value in dates if calendar_date(value) > latest]
        if late:
            failures.append(f"{url}: {', '.join(late)}; last text change {text_date}, allowed through {latest}")
    assert not failures, "\n".join([f"{len(failures)} pages claim a later date:", *failures])
