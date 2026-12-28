"""The two Learn guides answer the question before the offer and have real inbound links."""
import re

import pytest

from test_question_pages_1202 import visible
from test_route2_pages_1210 import HOST, QUICK, ROOT, anchor_paths, meta, read_page, schema, sitemap_entries


GUIDES = {
    "learn/ggml-vs-gguf": ("GGUF", "GGML", "llama.cpp", "library"),
    "learn/does-apple-intelligence-work-offline": ("offline", "Mac", "Private Cloud Compute", "ChatGPT"),
}


@pytest.mark.parametrize("slug", GUIDES)
def test_guide(slug):
    raw = read_page(slug)
    url = f"{HOST}/{slug}/"
    assert f'<link rel="canonical" href="{url}">' in raw
    assert meta(raw, "property", "og:url") == schema(raw, "Article")["mainEntityOfPage"]["@id"] == url
    assert sitemap_entries((ROOT / "sitemap.xml").read_text())[url] == meta(raw, "name", "last-modified")
    assert f"/{slug}/" in anchor_paths(read_page("learn"))

    article = raw.split("<article>", 1)[1].split("</article>", 1)[0]
    answer = QUICK.search(article)
    assert answer and article.index("</h1>") < answer.start() < article.index("<h2>")
    assert answer.end() < article.index('class="pbox"')
    text = visible(answer[1]).text
    assert len(re.split(r"(?<=[.!?])\s+", text)) == 2
    for term in GUIDES[slug]:
        assert term in text
    body = article[answer.start():]
    assert visible(body).text.count("Outlier") == 1
    assert body.count("<table") == 1 and 2 <= body.count('scope="row"') <= 5
    assert "/download/" in anchor_paths(body) and "/buy/outlier" in anchor_paths(body)
    assert not re.search(r"[\u2013\u2014]|\bMatt\b|\bwas\s+\$", visible(body).text)


def test_data_center_article_links_in_context():
    raw = read_page("learn/does-chatgpt-use-a-data-center")
    article = raw.split("<article>", 1)[1].split('<div class="related">', 1)[0]
    paths = anchor_paths(" ".join(re.findall(r"<p>.*?</p>", article, re.S)))
    for slug in (*GUIDES, "vs/mac-vs-pc-for-local-ai", "learn/can-ai-run-without-internet",
                 "vs/m1-vs-m4-for-local-ai"):
        assert f"/{slug}/" in paths
        assert (ROOT / slug / "index.html").is_file()
