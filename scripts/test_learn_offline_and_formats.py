"""The two Learn guides answer the question before the offer and have real inbound links."""
import re
import subprocess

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
    first_heading = re.search(r"<h2\b[^>]*>", article)
    assert answer and first_heading and article.index("</h1>") < answer.start() < first_heading.start()
    assert answer.end() < article.index('class="pbox"')
    text = visible(answer[1]).text
    assert len(re.split(r"(?<=[.!?])\s+", text)) == 2
    for term in GUIDES[slug]:
        assert term in text
    body = article[answer.start():]
    # 2026-12-28: the Buy box that product_box.py --top-buy puts on every Learn guide names Outlier too, so it is not counted here
    own = re.sub(r'<div class="pbox" data-pbox="topbuy">.*?</div>', "", body, flags=re.S)
    assert own != body and visible(own).text.count("Outlier") == 1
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


def test_header_check_uses_the_selected_path_as_data(tmp_path):
    raw = read_page("learn/ggml-vs-gguf")
    section = raw.split("Is your file already GGUF?</h2>", 1)[1].split("<table", 1)[0]
    picker = "osascript -e 'POSIX path of (choose file)'"
    command = f'od -An -N 4 -t c < "$({picker})"'
    assert [visible(c).text for c in re.findall(r"<code>(.*?)</code>", section)] == [command, "lmgg"]
    assert "Choose your model file in the window" in visible(section).text
    assert "model.bin" not in section and "Keep the quotes" not in section

    # Supply the picker's output without opening a dialog. Only run the fixed command above.
    test_command = command.replace(picker, 'printf "%s\\n" "$1"')
    path = tmp_path / """-a "quote" $(printf wrong) ' `printf wrong`.bin"""
    for header in ("GGUF", "lmgg", "fmgg", "tjgg"):
        path.write_bytes(header.encode() + b"extra")
        output = subprocess.check_output(["/bin/sh", "-c", test_command, "sh", str(path)], text=True)
        assert "".join(output.split()) == header


def test_comparison_points_to_the_same_safe_header_check():
    comparison = read_page("vs/gguf-vs-ggml")
    assert "head -c 4 yourfile" not in comparison
    assert "/learn/ggml-vs-gguf/#check-header" in visible(comparison).anchors
    assert '<h2 id="check-header">Is your file already GGUF?</h2>' in read_page("learn/ggml-vs-gguf")


@pytest.mark.parametrize("slug", GUIDES)
def test_referral_and_event_scripts_match_data_center_guide(slug):
    def tracking_scripts(raw):
        raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        scripts = re.findall(r"<script\b[^>]*>.*?</script>", raw, re.S)
        return [s for s in scripts if "stats.kerrandcompanyholdings.com/" in s
                or "plausible.init" in s or "kerr-affiliate-hub.kerrco.workers.dev/snippet.js" in s]

    expected = tracking_scripts(read_page("learn/does-chatgpt-use-a-data-center"))
    assert len(expected) == 3
    raw = read_page(slug)
    head = raw.split("</head>", 1)[0]
    assert tracking_scripts(raw) == expected
    assert tracking_scripts(head.split("/js/tap-safety.js", 1)[1].split("/sale-bar.js", 1)[0]) == expected
    assert raw.count("/js/mac-only.js?") == raw.count("window.plausible('Send Mac Link')") == 1


def test_notification_ranking_is_not_promised_offline():
    raw = read_page("learn/does-apple-intelligence-work-offline")
    rows = re.findall(r'<th scope="row">(.*?)</th>\s*<td>(.*?)</td>', raw, re.S)
    answers = [visible(cell).text for task, cell in rows if "notification" in task.lower()]
    assert len(answers) == 1 and answers[0].startswith("Unconfirmed.")
    assert "on-device decision for Priority Notifications" in visible(raw).text
    assert "https://www.apple.com/legal/privacy/data/en/intelligence-engine/" in visible(raw).anchors
