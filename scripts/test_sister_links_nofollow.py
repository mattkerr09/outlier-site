"""Check link policy, history-based sitemap dates, and dateline controls."""
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import subprocess
import sys

import pytest

import jsonld_dateline_gate
import meta_lastmod_sync
import render_seo_keep_datelines
import sitemap_lastmod_from_content as lastmod
from sister_link_gate import PARENT, ours, sister_links
from sitemap_lastmod_from_content import (
    ContentChange, cluster_lines, compute, lastmod_error, main_text, sitemap_entries, update_dates,
)
from sitemap_test_helpers import fixture_commit, fixture_git
import visible_dateline_gate

ROOT = Path(__file__).resolve().parents[1]


def html_files(root):
    for path in sorted(root.rglob("*.html")):
        if not {".git", "node_modules"}.intersection(path.relative_to(root).parts):
            yield path


@pytest.fixture(scope="module")
def links():
    return {path.relative_to(ROOT): sister_links(path.read_text(encoding="utf-8"))
            for path in html_files(ROOT)}


@pytest.fixture(scope="module")
def sitemap():
    entries = sitemap_entries((ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    return entries, compute(ROOT, entries)


def test_sister_links_require_nofollow_and_noopener(links):
    assert any(links.values()), "no sister links found"
    missing = [f"{path}: {href}" for path, anchors in links.items()
               for href, _, tokens in anchors if not {"nofollow", "noopener"} <= tokens]
    assert not missing, f"sister links missing nofollow or noopener: {missing}"


def test_at_most_one_company_link_per_page(links):
    duplicates = [str(path) for path, anchors in links.items()
                  if sum(domain == PARENT for _, domain, _ in anchors) > 1]
    assert not duplicates, f"pages with more than one company link: {duplicates}"


def test_hosts_match_by_domain_and_only_anchors_count():
    raw = '''
        <script src="https://stats.kerrandcompanyholdings.com/analytics.js"></script>
        <form action="https://kerr-subscribe.kerrco.workers.dev"></form>
        <link href="https://checkengineseo.com/example.css">
        <a href="https://builtbykerr.com.example/">Other host</a>
        <a href="https://builtbykerr.com@example.net/">Other host</a>
        <a href="/go?url=https://builtbykerr.com/">Own link</a>
        <a href="//WWW.KERRANDCOMPANYHOLDINGS.COM.:443/" rel="external NOFOLLOW noopener">Company</a>
        <A HREF='https://kerr-subscribe.kerrco.workers.dev/unsubscribe' REL='nofollow noopener'>Worker</A>
    '''
    assert [link[1:] for link in sister_links(raw)] == [
        (PARENT, {"external", "nofollow", "noopener"}),
        ("kerrco.workers.dev", {"nofollow", "noopener"}),
    ]
    assert ours("https://info.checkengineseo.com/") == "checkengineseo.com"


def test_sitemap_dates_match_content_history(sitemap):
    entries, changes = sitemap
    today = lastmod.utc_today()
    mismatches = [f"{url}: {error}" for url, stored in entries.items()
                  if (error := lastmod_error(stored, changes[url].date, today))]
    assert not mismatches, "sitemap lastmod falls outside the allowed dates:\n" + "\n".join(mismatches)


def test_sitemap_dates_are_not_in_the_future(sitemap):
    entries, _ = sitemap
    today = lastmod.utc_today()
    future = [url for url, lastmod in entries.items() if date.fromisoformat(lastmod) > today]
    assert not future, f"sitemap lastmod is in the future: {future}"


def test_sitemap_reports_shared_dates(sitemap, capsys):
    entries, changes = sitemap
    counts = Counter(entries.values())
    lines = cluster_lines(entries, changes)
    assert [line for line in lines if not line.startswith(" ")] == [
        f"{day}  {count} URLs" for day, count in sorted(counts.items()) if count > 5
    ]
    for url, change in changes.items():
        if counts[entries[url]] > 5 and change.commit:
            assert any(line.endswith(f"  {change.commit[:12]}  {change.subject}") for line in lines)
    with capsys.disabled():
        print("\nSitemap lastmod clusters from Git\n" + "\n".join(lines))


def test_cluster_report_threshold_and_multiple_commits():
    day = date(2026, 1, 1)
    content = ContentChange(day, "f" * 40, "Add main text")
    other = ContentChange(day, "a" * 40, "Correct the result")
    group = {str(i): content for i in range(5)}
    # All dates are one day after the author date, which the check allows.
    stored = (day + timedelta(days=1)).isoformat()
    entries = dict.fromkeys(group, stored)
    assert cluster_lines(entries, group) == []
    assert cluster_lines({**entries, "six": stored}, {**group, "six": other}) == [
        "2026-01-02  6 URLs",
        "    5  ffffffffffff  Add main text",
        "    1  aaaaaaaaaaaa  Correct the result",
    ]


def test_main_text_filters_shared_chrome_and_keeps_prose():
    page = """<html><head><title>Old title</title></head><body>
    <nav>Old navigation</nav><main><article><header>Old header</header>
    <div class="pbox"><p>Old shared copy</p><div>Nested text</div></div>
    <div class="kc-sale"><div>Old sale</div></div><p data-sale-bar>Old sale bar</p>
    <script>old checkout code</script><style>old styles</style>
    <p>Read <a href="/old" title="2 > 1">this</a> &amp; <em>that</em>.</p></article>
    <article><p>A second article.</p></article></main><footer>Old footer</footer></body></html>"""
    changed_chrome = page.replace("Old", "New").replace("old ", "new ")
    changed_chrome = changed_chrome.replace('href="/old"', 'href="/old" rel="nofollow noopener"')
    assert main_text(page) == main_text(changed_chrome) == "read this that a second article"
    assert main_text(page.replace("A second", "A different")) != main_text(page)
    assert "old shared copy" in main_text(page.replace('class="pbox"', 'class="pbox" data-pbox="answer"'),
                                         keep_offer=True)


@pytest.fixture
def git_site(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def fixture_sitemap(root, dates):
    urls = "".join(f"<url><loc>{url}</loc><lastmod>{day}</lastmod></url>" for url, day in dates.items())
    (root / "sitemap.xml").write_text(
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")


@pytest.mark.parametrize("author_time", ["18:30:00", "23:30:00"])
def test_write_before_commit_and_rebase(git_site, monkeypatch, author_time):
    url = "https://outlier.host/"
    page = git_site / "index.html"
    page.write_text("<p>A quick answer.</p>", encoding="utf-8")
    fixture_sitemap(git_site, {url: "2026-01-01"})
    base = fixture_commit(git_site, ["index.html", "sitemap.xml"], "2026-01-01T09:00:00Z", "Add the answer")
    when = f"2026-02-01T{author_time}-05:00"
    monkeypatch.setattr(lastmod, "utc_today", lambda: date(2026, 2, 2))

    page.write_text("<p>A short answer.</p>", encoding="utf-8")
    assert lastmod.run(git_site, check=True) == 1
    assert lastmod.run(git_site, write=True) == 0
    assert sitemap_entries((git_site / "sitemap.xml").read_text()) == {url: "2026-02-02"}
    edit = fixture_commit(git_site, ["index.html", "sitemap.xml"], when, "Edit the answer")
    assert lastmod.run(git_site, check=True) == 0

    newer = "2026-02-05T09:00:00+00:00"
    fixture_git(git_site, "branch", "edited", when=newer)
    fixture_git(git_site, "checkout", "--detach", base, when=newer)
    (git_site / "notes.txt").write_text("Update the notes.\n", encoding="utf-8")
    new_base = fixture_commit(git_site, ["notes.txt"], newer, "Update the notes")
    fixture_git(git_site, "checkout", "edited", when=newer)
    fixture_git(git_site, "rebase", "--onto", new_base, base, when=newer)
    rebased = compute(git_site, [url])[url]
    assert rebased.commit != edit
    authored, committed = fixture_git(git_site, "show", "-s", "--format=%aI %cI", "HEAD", when=newer).split()
    assert datetime.fromisoformat(authored) == datetime.fromisoformat(when)
    assert datetime.fromisoformat(committed.replace("Z", "+00:00")) == datetime.fromisoformat(newer)
    assert lastmod.run(git_site, check=True) == 0

    monkeypatch.setattr(lastmod, "utc_today", lambda: date(2026, 3, 2))
    for wrong_date in ("2026-01-31", "2026-03-01", "2026-03-03"):
        fixture_sitemap(git_site, {url: wrong_date})
        assert lastmod.run(git_site, check=True) == 1
    # A day after the author date is still invalid when that day is in the future.
    monkeypatch.setattr(lastmod, "utc_today", lambda: rebased.date)
    fixture_sitemap(git_site, {url: (rebased.date + timedelta(days=1)).isoformat()})
    assert lastmod.run(git_site, check=True) == 1


def test_punctuation_does_not_move_lastmod_but_one_word_does(git_site, monkeypatch):
    url = "https://outlier.host/"
    page = git_site / "index.html"
    original = "<p>A quick answer &mdash; try this.</p><p>Last updated 2026-01-01</p>"
    punctuation = "<p>A QUICK answer: try this!</p><p>Last updated <time>2026-02-02</time></p>"
    page.write_text(original, encoding="utf-8")
    first = fixture_commit(git_site, ["index.html"], "2026-01-01T09:00:00Z", "Add the answer")
    today = date(2026, 2, 2)
    monkeypatch.setattr(lastmod, "utc_today", lambda: today)
    page.write_text(punctuation, encoding="utf-8")
    assert compute(git_site, [url])[url].commit == first
    when = "2026-02-01T18:30:00-05:00"
    fixture_commit(git_site, ["index.html"], when, "Change case, punctuation and the dateline")
    assert compute(git_site, [url])[url].commit == first

    page.write_text(punctuation.replace("QUICK", "short"), encoding="utf-8")
    fixture_git(git_site, "add", "--", "index.html", when=when)
    page.write_text(punctuation, encoding="utf-8")
    # Only the staged blob changed. The working copy is identical to HEAD.
    assert compute(git_site, [url])[url] == ContentChange(today, "", "Uncommitted main text")


@pytest.mark.parametrize(("before", "after", "moves_date"), [
    ("It costs $3.99.", "It costs $399.", True),
    ("It needs 3.5 GB.", "It needs 35 GB.", True),
    ("Try this&mdash;it works.", "Try this, it works.", False),
    ("Try this&mdash;it works.", "Try this it works.", False),
    ("This works.", "THIS WORKS.", False),
])
def test_punctuation_boundaries_in_content_history(git_site, before, after, moves_date):
    url = "https://outlier.host/"
    page = git_site / "index.html"
    page.write_text(f"<p>{before}</p>", encoding="utf-8")
    first = fixture_commit(git_site, ["index.html"], "2026-01-01T09:00:00Z", "Add the answer")
    page.write_text(f"<p>{after}</p>", encoding="utf-8")
    edit = fixture_commit(git_site, ["index.html"], "2026-02-02T09:00:00Z", "Edit the answer")

    change = compute(git_site, [url])[url]
    assert (change.date.isoformat(), change.commit) == (
        ("2026-02-02", edit) if moves_date else ("2026-01-01", first)
    )


def test_check_explains_write_before_utc_midnight(git_site, monkeypatch, capsys):
    url = "https://outlier.host/"
    page = git_site / "index.html"
    page.write_text("<p>A quick answer.</p>", encoding="utf-8")
    fixture_sitemap(git_site, {url: "2026-01-01"})
    fixture_commit(git_site, ["index.html", "sitemap.xml"], "2026-01-01T09:00:00Z", "Add the answer")

    page.write_text("<p>A short answer.</p>", encoding="utf-8")
    monkeypatch.setattr(lastmod, "utc_today", lambda: date(2026, 2, 1))
    assert lastmod.run(git_site, write=True) == 0
    fixture_commit(git_site, ["index.html", "sitemap.xml"], "2026-02-02T00:01:00Z", "Edit the answer")
    monkeypatch.setattr(lastmod, "utc_today", lambda: date(2026, 2, 2))
    capsys.readouterr()

    assert lastmod.run(git_site, check=True) == 1
    assert capsys.readouterr().out.splitlines()[0] == (
        f"{url}: sitemap date is one day older than the commit's author date: "
        "run `python3 scripts/sitemap_lastmod_from_content.py --write` again and amend the commit"
    )
    assert lastmod.run(git_site, write=True) == 0
    assert lastmod.run(git_site, check=True) == 0


def test_generator_uses_content_dates(git_site, monkeypatch):
    real_url = "https://outlier.host/seo/lesson/"
    churn_url = "https://outlier.host/seo/churn/"
    pages = ["seo/lesson/index.html", "seo/churn/index.html"]
    byline = '<p class="byline">Last updated 2026-01-01 · Outlier v1.0.0</p>'
    raw = "<p>A quick answer.</p>" + byline
    for relative in pages:
        page = git_site / relative
        page.parent.mkdir(parents=True)
        page.write_text(raw, encoding="utf-8")
    old_dates = {real_url: "2026-01-01", churn_url: "2026-01-01"}
    fixture_sitemap(git_site, old_dates)
    renderer = git_site / "_seo_build/scripts/render.py"
    renderer.parent.mkdir(parents=True)
    renderer.write_text(
        "from pathlib import Path\n"
        "def edit(path, old, new):\n"
        "    target = Path(path)\n"
        "    target.write_text(target.read_text().replace(old, new))\n"
        f"edit({pages[0]!r}, 'quick', 'short')\n"
        f"edit({pages[1]!r}, '2026-01-01', '2026-02-02')\n"
        "edit('sitemap.xml', '2026-01-01', '2099-01-01')\n",
        encoding="utf-8",
    )
    fixture_commit(git_site, [*pages, "sitemap.xml", "_seo_build/scripts/render.py"],
                   "2026-01-01T09:00:00Z", "Add generator and pages")

    monkeypatch.setattr(sys, "argv", ["render_seo_keep_datelines.py"])
    monkeypatch.setattr(render_seo_keep_datelines, "ROOT", git_site)
    monkeypatch.setattr(lastmod, "utc_today", lambda: date(2026, 2, 2))
    assert render_seo_keep_datelines.main() == 0
    assert (git_site / pages[1]).read_text(encoding="utf-8") == raw
    assert (git_site / pages[0]).read_text(encoding="utf-8") == raw.replace("quick", "short")
    assert sitemap_entries((git_site / "sitemap.xml").read_text()) == {**old_dates, real_url: "2026-02-02"}
    assert lastmod.run(git_site, check=True) == 0


def test_content_history_ignores_rel_but_dateline_gates_catch_real_edits(git_site, monkeypatch, capsys):
    url = "https://outlier.host/lesson/"
    path = "lesson/index.html"
    page = git_site / path
    page.parent.mkdir()
    raw = ('<meta name="last-modified" content="2026-01-01">'
           '<script type="application/ld+json">{"dateModified":"2026-01-01"}</script>'
           '<article><p>Last updated 2026-01-01</p><p>Quick answer</p>'
           '<p>This is an explanation with a <a href="/source">source</a>.</p></article>'
           '<footer><a href="https://kerrandcompanyholdings.com/">Kerr &amp; Company</a></footer>')
    page.write_text(raw, encoding="utf-8")
    first = fixture_commit(git_site, [path], "2026-01-01T09:00:00Z", "Add a lesson")
    monkeypatch.chdir(git_site)
    monkeypatch.setattr(visible_dateline_gate, "MIN_PAGES", 1)
    monkeypatch.setattr(visible_dateline_gate.sys, "argv", ["visible_dateline_gate.py"])
    monkeypatch.setattr(jsonld_dateline_gate, "MIN_PAGES", 1)
    linked = raw.replace('">source</a>', '" rel="nofollow noopener">source</a>')
    linked = linked.replace('">Kerr &amp;', '" rel="nofollow noopener">Kerr &amp;')
    assert linked != raw
    page.write_text(linked, encoding="utf-8")
    fixture_commit(git_site, [path], "2026-02-01T23:30:00-05:00", "Add rel tokens")
    assert compute(git_site, [url])[url] == ContentChange(date(2026, 1, 1), first, "Add a lesson")
    assert visible_dateline_gate.main() == 0
    assert jsonld_dateline_gate.main(["jsonld_dateline_gate.py", "."]) == 0
    assert meta_lastmod_sync.sync(git_site, check=True) == 0
    assert page.read_text(encoding="utf-8") == linked

    page.write_text(linked.replace("an explanation", "a different explanation"), encoding="utf-8")
    edit = fixture_commit(git_site, [path], "2026-02-01T23:45:00-05:00", "Edit the explanation")
    assert compute(git_site, [url])[url] == ContentChange(date(2026, 2, 2), edit, "Edit the explanation")
    assert visible_dateline_gate.main() == 1
    assert jsonld_dateline_gate.main(["jsonld_dateline_gate.py", "."]) == 1
    output = capsys.readouterr()
    assert "lesson/index.html: says" in output.out
    assert "lesson/index.html: dateModified is" in output.err


def test_rename_and_empty_page_use_first_commit_date(git_site):
    first = git_site / "old.html"
    first.write_text("<p>Page text.</p>", encoding="utf-8")
    blank = git_site / "blank.html"
    blank.write_text("<header>Title in chrome</header>", encoding="utf-8")
    added = fixture_commit(git_site, ["old.html", "blank.html"], "2026-01-01T09:00:00Z", "Add files")
    first.rename(git_site / "new.html")
    fixture_commit(git_site, ["old.html", "new.html"], "2026-01-02T09:00:00Z", "Move the page")
    blank.write_text("<header>Edited chrome</header>", encoding="utf-8")
    fixture_commit(git_site, ["blank.html"], "2026-01-03T09:00:00Z", "Edit the header")
    urls = ["https://outlier.host/new.html", "https://outlier.host/blank.html"]
    assert set(compute(git_site, urls).values()) == {
        ContentChange(date(2026, 1, 1), added, "Add files")
    }


def test_sitemap_rewrite_preserves_other_fields():
    raw = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           '<url><loc>https://outlier.host/</loc><lastmod>2026-07-24</lastmod>'
           '<priority>1.0</priority></url>\n'
           '<url><loc>https://outlier.host/blank.html</loc><priority>0.5</priority></url>\n'
           '</urlset>\n')
    dates = {"https://outlier.host/": "2026-01-01", "https://outlier.host/blank.html": "2026-01-02"}
    expected = raw.replace("2026-07-24", "2026-01-01").replace(
        "blank.html</loc>", "blank.html</loc>\n    <lastmod>2026-01-02</lastmod>"
    )
    assert update_dates(raw, dates) == expected
    assert update_dates(expected, dates) == expected
