"""Check link policy, history-based sitemap dates, and dateline controls."""
from collections import Counter
from datetime import date, datetime, timezone
import os
from pathlib import Path
import subprocess

import pytest

import jsonld_dateline_gate
import meta_lastmod_sync
from sister_link_gate import PARENT, ours, sister_links
from sitemap_lastmod_from_content import (
    ContentChange, cluster_lines, compute, main_text, sitemap_entries, update_dates,
)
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
    mismatches = [f"{url}: {old} != {changes[url].date}" for url, old in entries.items()
                  if old != changes[url].date.isoformat()]
    assert not mismatches, "sitemap lastmod differs from Git:\n" + "\n".join(mismatches)


def test_sitemap_dates_are_not_in_the_future(sitemap):
    entries, _ = sitemap
    today = datetime.now(timezone.utc).date()
    future = [url for url, lastmod in entries.items() if date.fromisoformat(lastmod) > today]
    assert not future, f"sitemap lastmod is in the future: {future}"


def test_sitemap_reports_shared_dates(sitemap, capsys):
    entries, changes = sitemap
    counts = Counter(entries.values())
    lines = cluster_lines(changes)
    assert [line for line in lines if not line.startswith(" ")] == [
        f"{day}  {count} URLs" for day, count in sorted(counts.items()) if count > 5
    ]
    for change in set(changes.values()):
        if counts[change.date.isoformat()] > 5:
            assert any(line.endswith(f"  {change.commit[:12]}  {change.subject}") for line in lines)
    with capsys.disabled():
        print("\nSitemap lastmod clusters from Git\n" + "\n".join(lines))


def test_cluster_report_threshold_and_multiple_commits():
    day = date(2026, 1, 1)
    content = ContentChange(day, "f" * 40, "Add main text")
    other = ContentChange(day, "a" * 40, "Correct the result")
    group = {str(i): content for i in range(5)}
    assert cluster_lines(group) == []
    assert cluster_lines({**group, "six": other}) == [
        "2026-01-01  6 URLs",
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
    assert main_text(page) == main_text(changed_chrome) == "Read this & that. A second article."
    assert main_text(page.replace("A second", "A different")) != main_text(page)
    assert "Old shared copy" in main_text(page.replace('class="pbox"', 'class="pbox" data-pbox="answer"'),
                                         keep_offer=True)


@pytest.fixture
def git_site(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def fixture_commit(root, paths, when, subject):
    # Create commits only in the disposable history used by this test.
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, env={
            **os.environ, "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when,
        }, text=True).strip()

    try:
        parent = ["-p", git("rev-parse", "--verify", "--quiet", "HEAD")]
    except subprocess.CalledProcessError:
        parent = []
    git("add", "--", *paths)
    commit = git("commit-tree", git("write-tree"), *parent, "-m", subject)
    git("update-ref", "HEAD", commit)
    return commit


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
