#!/usr/bin/env python3
"""Check the named crawler groups and their rules."""

from pathlib import Path

ROBOTS = Path(__file__).resolve().parents[1] / "robots.txt"
BOTS = {
    "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot",
    "PerplexityBot", "Google-Extended", "Applebot-Extended", "Googlebot",
    "Bingbot", "Applebot", "Claude-User",
}
RULES = {
    ("allow", "/"),
    ("disallow", "/scripts/"),
    ("disallow", "/_seo_build/"),
    ("disallow", "/dl/"),
    ("disallow", "/buy/"),
}
SITEMAP = ("sitemap", "https://outlier.host/sitemap.xml")


def check(text):
    directives = []
    for line in text.splitlines():
        key, separator, value = line.split("#", 1)[0].partition(":")
        if separator:
            directives.append((key.strip().lower(), value.strip()))

    groups = {}
    agent = None
    for key, value in directives:
        if key == "user-agent":
            assert agent is None or groups[agent], f"{agent} shares a group with {value}"
            agent = value.lower()
            assert agent not in groups, f"duplicate group for {value}"
            groups[agent] = set()
        elif key in {"allow", "disallow"}:
            assert agent is not None, f"rule outside a crawler group: {key} {value}"
            groups[agent].add((key, value))

    assert {bot.lower() for bot in BOTS}.issubset(groups), "a named crawler group is missing"
    assert groups and next(reversed(groups)) == "*", "wildcard group must be last"
    for agent, rules in groups.items():
        assert RULES <= rules, f"{agent} is missing rules: {sorted(RULES - rules)}"
    sitemaps = [directive for directive in directives if directive[0] == "sitemap"]
    assert sitemaps == [SITEMAP] and directives[-1] == SITEMAP, "expected one Sitemap line at the end"


if __name__ == "__main__":
    check(ROBOTS.read_text(encoding="utf-8"))
    print("PASS: 12 named crawlers and the wildcard have their own rules")
