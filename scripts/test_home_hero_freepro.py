"""Check the home hero's plan summary and link to the measured answer."""

from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from test_home_first_screen_1207 import hero, home, visible_text

ROOT = Path(__file__).resolve().parents[1]
MEASUREMENT = "/data/outlier-tier-benchmarks-2026-08/"


def check(page, pricing, measurement):
    markup = hero(page)
    details = re.search(r'<div class="cta-row hero-top-cta">.*?</div>\s*'
                        r'<div class="hero-details">\s*<p>(.*?)</p>\s*<p>(.*?)</p>\s*</div>',
                        markup, re.S)
    assert details, "expected both lines directly after the hero buttons"
    plans, proof = details.groups()
    for line, destination in ((plans, "/pricing/"), (proof, MEASUREMENT)):
        links = re.findall(r'<a href="([^"]+)">', line)
        assert len(links) == 1, "each hero line needs a tracked link"
        url = urlsplit(links[0])
        assert (url.scheme, url.netloc, url.path) == ("", "", destination)
        assert parse_qs(url.query) == {"src": ["home-hero-freepro"]}
        assert url.fragment == ("home-sample" if destination == MEASUREMENT else "")

    free = re.search(r'<h2>Free: ([^<]+)</h2>(.*?)<h2>Pro:', pricing, re.S)
    pro = re.search(r'<h2>Pro:[^<]+</h2>(.*?)<h2>', pricing, re.S)
    assert free and pro, "missing plan sections on the pricing page"
    free_context = re.search(r"\b(\d+K) context window\b", visible_text(free[2]))
    pro_text = visible_text(pro[1])
    pro_context = re.search(r"\b(\d+K) context window\b", pro_text)
    tiers = re.search(r"Pro adds (.*?) to " + re.escape(free[1]), pro_text)
    assert free_context and pro_context and tiers and "the coding agent" in pro_text
    model_sizes = []
    for tier in ("Core", "Plus"):
        assert re.search(rf"\b{tier}\b", tiers[1]), f"{tier} must be a Pro tier on the pricing page"
        size = re.search(rf'<div class="tname">Outlier {tier}</div><div class="tbase">[^<]*?-(\d+B)\b', page)
        assert size, f"missing {tier} model size on the home page"
        model_sizes.append(size[1])
    assert visible_text(plans) == (
        f"Free: {free[1]}, {free_context[1]} context. Pro: the {model_sizes[0]} and {model_sizes[1]} models, "
        f"the coding agent, {pro_context[1]} context."
    )

    replay = re.search(r'<span class="rm-net">([^<]+)</span>', markup)
    sample = re.search(r'<p id="home-sample">(.*?)</p>', measurement, re.S)
    assert replay and sample and replay[1] in visible_text(sample[1]), "proof must match the recorded home sample"
    assert visible_text(proof) == f"Turn Wi-Fi off and it still answers. In our test, {replay[1]}."


def test_home_hero_freepro():
    check(home(), (ROOT / "pricing/index.html").read_text(encoding="utf-8"),
          (ROOT / MEASUREMENT.lstrip("/") / "index.html").read_text(encoding="utf-8"))
