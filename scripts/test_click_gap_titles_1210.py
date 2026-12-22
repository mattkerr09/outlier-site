#!/usr/bin/env python3
"""Check the new search snippet and pin the reviewed pages' base H1 text."""
from html import unescape
from pathlib import Path
import re

from test_due_107_139_151_1207 import Tags, read, schema

ROOT = Path(__file__).resolve().parents[1]
SNIPPETS = {
    "vs/mac-vs-pc-for-local-ai": (
        "Mac vs PC for local AI: Speed and which models fit",
        "Compare Apple silicon Macs and PCs with dedicated GPUs by speed, model size and power use. "
        "See which to pick for fine-tuning or working on battery.",
    ),
}
# H1 text from 9fcde19be75ff3623668a249c08bda2703f15557.
H1S = {
    "learn/does-chatgpt-use-a-data-center": (
        "Does ChatGPT use a data center? Yes. Here's where, and what runs without one."
    ),
    "learn/what-is-127-0-0-1-8766": "127.0.0.1:8766 explained. Why won't it open?",
    "learn/is-local-ai-safe": "Is local AI safe?",
    "learn/can-ai-run-without-internet": "Can AI run without the internet?",
    "vs/mac-vs-pc-for-local-ai": (
        "Mac vs PC for local AI: a PC is usually faster, a Mac usually holds the bigger model"
    ),
    "vs/local-ai-vs-claude-code": "Local AI vs Claude Code: speed, quality, privacy",
    "vs/4-bit-vs-8-bit-quantization": "4-bit vs 8-bit quantization for local LLMs: which should you run?",
    "vs/m1-vs-m4-for-local-ai": "Apple M1 vs M4 for local AI: memory, bandwidth, and what actually fits",
    "vs/apple-intelligence-vs-local-ai": "Apple Intelligence vs local AI: what's the difference?",
    "vs/mac-vs-nvidia-gpu-local-ai": "Apple unified memory vs an NVIDIA RTX GPU, for local LLM inference",
    "vs/gguf-vs-mlx-model-formats": "GGUF vs MLX: how the two local model formats actually differ",
    "best/local-ai-for-mac": "Apps to run AI models locally on a Mac, compared (2026)",  # CEO 2026-12-22: retitled
    "how-to/run-qwen-locally-mac": "How do I run Llama or Qwen locally on my MacBook?",  # 2026-12-18: retitled to the exact question (Brave #19)
    "how-to/run-ai-on-16gb-mac": "Best app to run local AI on a Mac with 16GB of RAM",  # 2026-12-18: retitled to the exact question (Brave #9)
}


def test_click_gap_snippets():
    for path, (expected_title, expected_description) in SNIPPETS.items():
        head = read(ROOT, f"{path}/index.html").split("</head>", 1)[0]
        tags = Tags(head)
        titles = [unescape(value) for value in re.findall(r"<title>(.*?)</title>", head, re.S)]
        assert len(titles) == 1, f"{path}: expected one title"
        title = titles[0]
        meta = {}
        for attrs in tags.get("meta"):
            meta.setdefault(attrs.get("name") or attrs.get("property"), []).append(attrs.get("content"))
        assert meta.get("description") == [expected_description], f"{path}: unexpected meta description"
        description = meta["description"][0]
        assert title == expected_title, f"{path}: unexpected title {title!r}"
        assert 0 < len(title) <= 60, f"{path}: title length {len(title)}"
        assert 0 < len(description) <= 155, f"{path}: description length {len(description)}"
        assert "\u2014" not in title + description, f"{path}: em dash in snippet"
        for field in ("og:title", "twitter:title"):
            assert meta.get(field) == [title], f"{path}: {field} differs from title"
        for field in ("og:description", "twitter:description"):
            assert meta.get(field) == [description], f"{path}: {field} differs from description"
        articles = schema(head, "Article")
        assert len(articles) == 1, f"{path}: expected one Article"
        assert articles[0]["headline"] == title, f"{path}: Article headline differs from title"
        assert articles[0]["description"] == description, f"{path}: Article description differs from meta"
        url = f"https://outlier.host/{path}/"
        canonicals = [attrs.get("href") for attrs in tags.get("link") if attrs.get("rel") == "canonical"]
        assert canonicals == [url], f"{path}: canonical URL changed"
        crumbs = [item["name"] for trail in schema(head, "BreadcrumbList")
                  for item in trail["itemListElement"] if item.get("item") == url]
        assert crumbs == [title], f"{path}: page's breadcrumb name differs from title"


def test_reviewed_h1s_match_base():
    for path, expected in H1S.items():
        raw = read(ROOT, f"{path}/index.html")
        headings = re.findall(r"<h1\b[^>]*>(.*?)</h1>", raw, re.S | re.I)
        assert [unescape(heading) for heading in headings] == [expected], f"{path}: H1 changed"


if __name__ == "__main__":
    test_reviewed_h1s_match_base()
    test_click_gap_snippets()
    print(f"Click gap titles: {len(SNIPPETS)} snippet and {len(H1S)} H1 checks passed")
