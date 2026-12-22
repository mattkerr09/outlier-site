"""The Ollama and Outlier figures of 22 and 23 November 2026 are the same on every page that prints them.
Source: ops research/articles/data-2026-11-22/gpu-bench/FACTS.md and speed-outlier.jsonl. Both first-word times are the client's clock
(Outlier's engine counter says 5.25 s; the client saw 5.46 s, and Ollama's 3.39 s is the client's)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("best/local-ai-for-mac", "vs/outlier-vs-ollama", "data/local-ai-benchmarks-mac-2026")


@pytest.mark.parametrize("page", PAGES)
def test_same_figures_on_every_page(page):
    text = (ROOT / page / "index.html").read_text()
    for figure in ("85.8", "92.6", "3.39", "5.46"):
        assert figure in text, f"{page} does not print {figure}"
    assert "5.25 s" not in text, f"{page} prints the engine counter beside Ollama's client time"
