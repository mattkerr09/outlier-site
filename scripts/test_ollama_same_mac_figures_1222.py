"""No page prints an Ollama speed beside an Outlier speed, and the five Outlier speeds carry one source sentence.

2026-12-22, CEO's order: the November comparison (Outlier 1.11.1020 against Ollama 0.40.17) came down because Outlier 1.11.1025
reads lower in the same test (87.9 tokens a second, against 92.6; ops qa/speed/raw_1.11.1025_free_20261222T095519Z.json).
It may return only after both apps run the same test, in Outlier's normal settings, on the same day."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WAS = ("best/local-ai-for-mac", "vs/outlier-vs-ollama", "data/local-ai-benchmarks-mac-2026")
SPEEDS = ("Outlier 1.11.1025, 22 December 2026, on a Mac Studio with an M1 Ultra and 64 GB and a prompt of about 4,000 to 4,300 tokens plus the app's own instructions: "
          "Nano 82.3 tokens per second, Lite 62.2, Quick 57.9, Core 23.7 and Vision 3.8 23.6.")


@pytest.mark.parametrize("page", WAS)
def test_the_november_comparison_is_gone(page):
    text = (ROOT / page / "index.html").read_text()
    for gone in ("85.8", "3.39 s", "5.46 s", "8% faster", "2% faster"):
        assert gone not in text, f"{page} still prints {gone}"


@pytest.mark.parametrize("path", ("index.html", "data/local-ai-benchmarks-mac-2026/index.html", "llms.txt"))
def test_the_five_speeds_name_version_date_mac_and_prompt(path):
    assert SPEEDS in (ROOT / path).read_text()
