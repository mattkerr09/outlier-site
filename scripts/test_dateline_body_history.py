"""Both dateline gates use main-text changes to detect a stale date."""
from datetime import date

import pytest

import jsonld_dateline_gate as jsonld
from sitemap_lastmod_from_content import compute
from sitemap_test_helpers import fixture_commit, fixture_git
import visible_dateline_gate as visible


@pytest.mark.parametrize(("old", "new"), [
    ('<p class="byline">By Outlier</p>',
     '<p class="byline">By Outlier · Checked 2026-11-24</p>'),
    ('</article>', '<p>Last updated <time>2026-11-24</time></p></article>'),
    ('<footer>Old site navigation</footer>', '<footer>New site navigation</footer>'),
], ids=["checked-byline", "last-updated-line", "sitewide-chrome"])
def test_dateline_gates_ignore_furniture_but_flag_prose(tmp_path, monkeypatch, capsys, old, new):
    published = date(2026, 8, 26)
    edited = date(2026, 11, 24)
    url = "https://outlier.host/lesson/"
    path = "lesson/index.html"
    page = tmp_path / path
    page.parent.mkdir()
    raw = ('<head><script type="application/ld+json">{"dateModified":"2026-08-26"}</script></head>'
           '<article><p>Last updated 2026-08-26</p><p>Quick answer</p>'
           '<p class="byline">By Outlier</p><p>Here is the original explanation.</p></article>'
           '<footer>Old site navigation</footer>')
    page.write_text(raw, encoding="utf-8")
    fixture_git(tmp_path, "init", "-q", when=f"{published}T09:00:00Z")
    fixture_commit(tmp_path, [path], f"{published}T09:00:00Z", "Publish the lesson")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(visible, "MIN_PAGES", 1)
    monkeypatch.setattr(jsonld, "MIN_PAGES", 1)
    monkeypatch.setattr(visible.sys, "argv", ["visible_dateline_gate.py"])
    monkeypatch.setattr(visible, "BASELINE", tmp_path / "visible-baseline.json")
    monkeypatch.setattr(jsonld, "BASELINE", tmp_path / "jsonld-baseline.json")

    furniture = raw.replace(old, new, 1)
    assert furniture != raw
    page.write_text(furniture, encoding="utf-8")
    fixture_commit(tmp_path, [path], f"{edited}T09:00:00Z", "Change page furniture")
    assert compute(tmp_path, [url])[url].date == published
    assert visible.last_body_change(path) == published
    assert visible.main() == 0
    assert jsonld.main(["jsonld_dateline_gate.py"]) == 0

    page.write_text(furniture.replace("original explanation", "revised explanation"), encoding="utf-8")
    fixture_commit(tmp_path, [path], f"{edited}T10:00:00Z", "Revise the explanation")
    assert compute(tmp_path, [url])[url].date == edited
    assert visible.last_body_change(path) == edited
    assert visible.main() == 1
    assert jsonld.main(["jsonld_dateline_gate.py"]) == 1
    output = capsys.readouterr()
    assert f"{path}: says 'Updated {published}', body last changed {edited} (90 days)." in output.out
    assert f"{path}: dateModified is 90 days behind the last body change." in output.err


def test_byline_check_reaches_prose_before_a_site_move(tmp_path, monkeypatch):
    old_path = "old/index.html"
    path = "lesson/index.html"
    old_page = tmp_path / old_path
    old_page.parent.mkdir()
    raw = '<main><p class="byline">By Outlier</p><p>Here is the original explanation.</p></main>'
    old_page.write_text(raw, encoding="utf-8")
    fixture_git(tmp_path, "init", "-q", when="2026-09-01T09:00:00Z")
    first = fixture_commit(tmp_path, [old_path], "2026-09-01T09:00:00Z", "Publish the lesson")

    page = tmp_path / path
    page.parent.mkdir()
    old_page.rename(page)
    sweep = [f"chrome-{index}.txt" for index in range(visible.SWEEP_FILES)]
    for name in sweep:
        (tmp_path / name).write_text("Shared navigation", encoding="utf-8")
    fixture_commit(tmp_path, [old_path, path, *sweep], "2026-11-07T09:00:00Z", "Move site pages")

    page.write_text(raw.replace("By Outlier", "By Outlier · Checked 2026-11-24"), encoding="utf-8")
    fixture_commit(tmp_path, [path], "2026-11-24T09:00:00Z", "Check the lesson")
    monkeypatch.chdir(tmp_path)
    change = compute(tmp_path, ["https://outlier.host/lesson/"])["https://outlier.host/lesson/"]
    assert change.commit == first
    assert visible.last_body_change(path) == change.date == date(2026, 9, 1)


def test_the_download_strip_between_the_dateline_and_the_quick_answer_keeps_the_page_surveyed(tmp_path):
    # top_download puts a product strip there. Left as visible text it stopped DATELINE matching ("Updated <date>"
    # must come right before "Quick answer") and 46 dated pages dropped out of the survey on 2026-12-16.
    page = tmp_path / "lesson" / "index.html"
    page.parent.mkdir()
    base = ('<article><p>Last updated 2026-08-26</p>{strip}<div class="quick-answer"><span>Quick answer</span>'
            '<p>The answer.</p></div></article>')
    strip = ('<div class="pbox" data-pbox="top">\n<p class="pbox-price">Free to start on Mac and Windows</p>\n'
             '<p class="pbox-btns"><a class="pbox-dl" href="/dl/outlier">Download for Mac</a></p>\n</div>\n')
    for body in (base.format(strip=""), base.format(strip=strip)):
        page.write_text(body, encoding="utf-8")
        found = visible.DATELINE.search(visible.visible_text(str(page)))
        assert found and found.group(1) == "2026-08-26", body[:120]
    # The strip hides only itself: another product box in the same place is still visible text.
    page.write_text(base.format(strip=strip.replace('data-pbox="top"', 'data-pbox="other"')), encoding="utf-8")
    assert not visible.DATELINE.search(visible.visible_text(str(page)))
