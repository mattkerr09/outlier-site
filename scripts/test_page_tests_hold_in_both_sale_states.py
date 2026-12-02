"""Check the two page states against the strip tool's whole-file rules."""
import pytest

from founding_offer_strip import CARD_COMMENT_NEW, CARD_COMMENT_OLD, LLMS_SENTENCE, changed_files
from typed_url_pages import is_sale, strip_page


@pytest.mark.parametrize("path,sale,after", [
    pytest.param(
        "index.html",
        '<p>Pro is $39 once<span data-pbox-founding hidden>$16.99</span>.</p>\n'
        '<script>\n' + CARD_COMMENT_OLD + '</script>\n',
        '<p>Pro is $39 once.</p>\n<script>\n' + CARD_COMMENT_NEW + '</script>\n',
        id="home",
    ),
    pytest.param(
        "pricing/index.html",
        '<h3>What happens after December 2?</h3>\n'
        '<p>The Black Friday sale ends. From December 3, Outlier is $39 once and the bundle is $79 once.</p>\n',
        '<h3>What do Outlier and the bundle cost?</h3>\n'
        '<p>Outlier is $39 once and the bundle is $79 once.</p>\n',
        id="pricing",
    ),
    pytest.param(
        "llms.txt",
        "Pro adds every model for $39 once." + LLMS_SENTENCE + "\n",
        "Pro adds every model for $39 once.\n",
        id="llms",
    ),
    pytest.param(
        "about/index.html",
        '<footer>About Outlier</footer>\n<div data-founding data-now="$16.99" hidden></div>\n',
        '<footer>About Outlier</footer>\n',
        id="about",
    ),
    pytest.param(
        "download/index.html",
        '<p>Download Outlier</p>\n<script data-pbox-script>\nshowSale();\n</script>\n',
        '<p>Download Outlier</p>\n',
        id="download",
    ),
    pytest.param(
        "best/free-local-ai-mac/index.html",
        '<p><span data-pbox-regular>$39 once</span><span data-pbox-founding hidden>$16.99</span></p>\n',
        '<p><span data-pbox-regular>$39 once</span></p>\n',
        id="free-local-ai",
    ),
])
def test_strip_and_state(tmp_path, path, sale, after):
    page = tmp_path / path
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(sale, encoding="utf-8")
    assert changed_files(tmp_path) == [(page, sale, after)]
    assert is_sale(path, sale)
    assert strip_page(path, sale) == after

    page.write_text(after, encoding="utf-8")
    assert changed_files(tmp_path) == []
    assert not is_sale(path, after)
    assert strip_page(path, after) == after
