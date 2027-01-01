#!/usr/bin/env python3
"""Report each sitemap URL's last main-text change from Git history and local edits, in UTC.

Use --write to update the sitemap or --check to check the stored dates.
Writing before midnight UTC and committing after midnight can trigger this error.

sitemap date is one day older than the commit's author date: run `python3 scripts/sitemap_lastmod_from_content.py --write` again and amend the commit
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
from unicodedata import category
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
BLOCK = set("address article aside blockquote br caption dd details div dl dt fieldset figcaption figure "
            "form h1 h2 h3 h4 h5 h6 hr li main ol p pre section summary table td th tr ul".split())
CHROME_TAGS = {"head", "title", "script", "style", "template", "nav", "header", "footer"}
# Shared blocks also occur inside articles and in older layouts without a footer tag.
CHROME_CLASSES = {"byline", "byline-row", "crumb", "crumbs", "cta", "cta-band", "foot", "kc-sale",
                  # "phone-send-top": the phone order of 2026-12-22, a button only a phone sees (scripts/phone_send_top.py).
                  "phone-link", "phone-send-top", "related", "sale-bar", "sublist", "subscribe-strip", "updated-pill"}
SALE_ATTRS = {"data-founding", "data-hero-sale", "data-lt-offer", "data-pbox-founding",
              "data-pbox-sale-button", "data-sale-bar", "data-pricing-buy-offer"}
OFFER_PAGES = {"pricing/index.html", "download/index.html"}
# The retired renderer put this shared note after every Download for Mac button.
LEGACY_DOWNLOAD_NOTE = re.compile(
    r"Free · M1 or newer · macOS 15\+ \(free update\) · \d+ MB\. Intel Macs are not supported\."
)
VISIBLE_DATELINE = re.compile(r"(<(?:p|div|span)\b[^>]*>\s*)Last updated\s*:?\s*"
                              r"(?:<time\b[^>]*>)?\d{4}-\d{2}-\d{2}\b(?:</time>)?", re.I)
NON_PUNCTUATION_DASHES = "\u00ad\u207b\u208b\u2212"


class MainText(HTMLParser):
    def __init__(self, keep_offer: bool):
        super().__init__(convert_charrefs=True)
        self.keep_offer = keep_offer
        self.parts: list[str] = []
        self.omitted: list[str] = []

    def handle_starttag(self, tag, attrs):
        # A void element cannot start or extend an excluded subtree.
        if tag in VOID:
            if not self.omitted and tag in BLOCK:
                self.parts.append(" ")
            return
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        shared_box = "pbox" in classes and not (self.keep_offer and attributes.get("data-pbox") == "answer")
        if (self.omitted or tag in CHROME_TAGS or CHROME_CLASSES & classes or shared_box
                or SALE_ATTRS & attributes.keys() or attributes.get("id") == "sale-bar"):
            if not self.omitted and tag in BLOCK:
                self.parts.append(" ")
            self.omitted.append(tag)
        elif tag in BLOCK:
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.omitted:
            for index in range(len(self.omitted) - 1, -1, -1):
                if self.omitted[index] == tag:
                    del self.omitted[index:]
                    break
        elif tag in BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.omitted:
            self.parts.append(data)


def main_text(raw: str, *, keep_offer: bool = False) -> str:
    parser = MainText(keep_offer)
    parser.feed(VISIBLE_DATELINE.sub(r"\1", raw))
    parser.close()
    text = " ".join("".join(parser.parts).split())
    text = LEGACY_DOWNLOAD_NOTE.sub(" ", text)
    spaced = "".join(" " if category(char).startswith("P") or char in NON_PUNCTUATION_DASHES else char
                     for char in text.casefold())
    return " ".join(spaced.split())


@dataclass(frozen=True)
class ContentChange:
    date: date
    commit: str
    subject: str


def page_path(root: Path, url: str) -> Path:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "outlier.host" or parsed.query or parsed.fragment:
        raise ValueError(f"not a site URL: {url}")
    relative = unquote(parsed.path).lstrip("/")
    target = root / relative
    if not relative or relative.endswith("/"):
        target /= "index.html"
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"URL leaves site root: {url}")
    return target


def sitemap_entries(raw: str) -> dict[str, str | None]:
    entries = {}
    for entry in ET.fromstring(raw).findall("s:url", NS):
        url = entry.findtext("s:loc", namespaces=NS)
        if not url or url in entries:
            raise ValueError(f"missing or repeated sitemap URL: {url}")
        entries[url] = entry.findtext("s:lastmod", namespaces=NS)
    if not entries:
        raise ValueError("sitemap has no URLs")
    return entries


def last_change(root: Path, path: str, blob_text) -> ContentChange:
    # Raw rows hold the parent blob IDs, including the old path across a rename.
    # A merge counts when it introduces text that differs from every parent.
    output = subprocess.check_output([
        "git", "--literal-pathspecs", "log", "--topo-order", "--follow", "--raw",
        "--diff-merges=dense-combined", "--no-abbrev", "-z",
        "--format=%x1e%H%x00%aI%x00%s", "HEAD", "--", path,
    ], cwd=root)
    first = None
    for record in output.split(b"\x1e")[1:]:
        commit, timestamp, subject, diff = record.split(b"\0", 3)
        # Git can emit Z for UTC. Python 3.9 requires the numeric offset.
        author_date = datetime.fromisoformat(timestamp.decode().replace("Z", "+00:00"))
        change = ContentChange(author_date.astimezone(timezone.utc).date(), commit.decode(), subject.decode())
        keep_offer = path in OFFER_PAGES
        for field in diff.split(b"\0"):
            if not field.startswith(b"\n:"):
                continue
            columns = field.split()
            *parents, after = columns[len(columns) // 2:-1]
            if not after.strip(b"0"):
                continue
            first = change
            text = blob_text(after, keep_offer)
            if all(blob_text(parent, keep_offer) != text for parent in parents):
                return change
    if first is not None:
        return first
    raise ValueError(f"{path}: no commit in Git history supplies a date")


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def git_blob(root: Path, revision: str) -> bytes:
    result = subprocess.run(["git", "rev-parse", "--verify", "--quiet", revision],
                            cwd=root, stdout=subprocess.PIPE)
    if result.returncode == 1:  # Path absent in this revision or in the index.
        return b"0"
    result.check_returncode()
    return result.stdout.strip()


def has_local_edit(root: Path, path: str, blob_text) -> bool:
    head = git_blob(root, f"HEAD:{path}")
    staged = git_blob(root, f":{path}")
    page = root / path
    if head == b"0":
        return page.is_file() or staged != b"0"
    keep_offer = path in OFFER_PAGES
    committed = blob_text(head, keep_offer)
    if blob_text(staged, keep_offer) != committed:
        return True
    raw = page.read_text(encoding="utf-8") if page.is_file() else ""
    return main_text(raw, keep_offer=keep_offer) != committed


def compute(root: Path, urls, *, today: date | None = None) -> dict[str, ContentChange]:
    paths = {url: page_path(root, url).relative_to(root).as_posix() for url in urls}
    if not paths:
        return {}
    today = today if today is not None else utc_today()
    status = subprocess.check_output([
        "git", "--no-optional-locks", "--literal-pathspecs", "status", "--porcelain=v1", "-z",
        "--no-renames", "--untracked-files=all", "--", *paths.values(),
    ], cwd=root)
    dirty = {record[3:].decode() for record in status.split(b"\0") if record}
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=root,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        @cache
        def blob_text(oid: bytes, keep_offer: bool) -> str:
            if not oid.strip(b"0"):
                return ""
            git.stdin.write(oid + b"\n")
            git.stdin.flush()
            header = git.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError(f"expected Git blob: {oid.decode()}")
            data = git.stdout.read(int(header[2]))
            if git.stdout.read(1) != b"\n":
                raise ValueError(f"truncated Git blob: {oid.decode()}")
            return main_text(data.decode("utf-8"), keep_offer=keep_offer)

        changes = {
            url: (ContentChange(today, "", "Uncommitted main text")
                  if path in dirty and has_local_edit(root, path, blob_text)
                  else last_change(root, path, blob_text))
            for url, path in paths.items()
        }
        git.stdin.close()
        if git.wait() != 0:
            raise ValueError("git cat-file failed")
    return changes


def lastmod_error(lastmod: str | None, git_date: date, today: date) -> str | None:
    try:
        stored = date.fromisoformat(lastmod or "")
    except ValueError:
        return f"expected a YYYY-MM-DD lastmod, found {lastmod!r}"
    if stored.isoformat() != lastmod:
        return f"expected a YYYY-MM-DD lastmod, found {lastmod!r}"
    if stored > today:
        return f"sitemap lastmod {stored} is in the future"
    days_after_author_date = (stored - git_date).days
    if days_after_author_date == -1:
        return ("sitemap date is one day older than the commit's author date: "
                "run `python3 scripts/sitemap_lastmod_from_content.py --write` again and amend the commit")
    if not 0 <= days_after_author_date <= 1:
        return f"sitemap lastmod {stored} must be {git_date} or one day later"
    return None


def cluster_lines(entries: dict[str, str | None], changes: dict[str, ContentChange]) -> list[str]:
    groups = defaultdict(Counter)
    for url, lastmod in entries.items():
        groups[lastmod][changes[url]] += 1
    lines = []
    for day, commits in sorted(groups.items(), key=lambda item: item[0] or ""):
        if sum(commits.values()) > 5:
            lines.append(f"{day}  {sum(commits.values())} URLs")
            for change, count in sorted(commits.items(), key=lambda item: (-item[1], item[0].commit)):
                lines.append(f"  {count:3}  {change.commit[:12] or 'working tree'}  {change.subject}")
    return lines


def update_dates(raw: str, dates: dict[str, str]) -> str:
    # Keep the sitemap's indentation, URL order, and other fields as they were.
    def replace(match):
        block = match[0]
        loc = re.search(r"<loc>(.*?)</loc>", block, re.S)
        if loc is None:
            return block
        url = ET.fromstring(loc[0]).text
        if url not in dates:
            return block
        lastmod = f"<lastmod>{dates[url]}</lastmod>"
        if "<lastmod>" in block:
            return re.sub(r"<lastmod>.*?</lastmod>", lastmod, block, count=1, flags=re.S)
        return block[:loc.end()] + "\n    " + lastmod + block[loc.end():]

    updated = re.sub(r"<url>.*?</url>", replace, raw, flags=re.S)
    if sitemap_entries(updated) != dates:
        raise ValueError("could not update every sitemap lastmod")
    return updated


def run(root: Path, *, check: bool = False, write: bool = False, brief: bool = False) -> int:
    path = root / "sitemap.xml"
    raw = path.read_bytes().decode("utf-8")
    entries = sitemap_entries(raw)
    today = utc_today()
    changes = compute(root, entries, today=today)
    if check:
        failed = False
        for url, lastmod in entries.items():
            error = lastmod_error(lastmod, changes[url].date, today)
            if error:
                if not brief:
                    print(f"{url}: {error}")
                failed = True
        status = "FAIL" if failed else "PASS"
        print(f"sitemap lastmod: {status}, {len(entries)} URLs checked")
        return int(failed)

    dates = {url: change.date.isoformat() for url, change in changes.items()}
    future = [url for url, change in changes.items() if change.date > today]
    for url in future:
        print(f"{url}: Git date {dates[url]} is in the future")
    if future:
        return 1
    for url, change in changes.items():
        print(f"{change.date}\t{url}\t{change.commit[:12]}\t{change.subject}")
    if write and entries != dates:
        path.write_bytes(update_dates(raw, dates).encode("utf-8"))
    return 0


def main(argv=None, *, default_check: bool = False) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    parser.add_argument("root", nargs="?", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    brief = default_check and not (args.check or args.write)
    return run(args.root, check=args.check or brief, write=args.write, brief=brief)


if __name__ == "__main__":
    raise SystemExit(main())
