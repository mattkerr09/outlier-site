"""Check the published Windows claims, including metadata and FAQ answers."""
from html import unescape
from pathlib import Path
import re
import subprocess

import windows_switch

ROOT = Path(__file__).resolve().parents[1]
DENIAL = re.compile(
    r"\b(?:no (?:support for |build for )?Windows\b|Windows and Linux are out|"
    r"Windows (?:or Linux )?(?:builds?|version|support) (?:is |are )?(?:unavailable|in testing)|"
    r"Windows or Linux (?:builds?|version|support)\b|or Windows build|"
    r"not (?:run |available |supported )?on Windows|doesn.t (?:work|run) on Windows|"
    r"Windows (?:is |version is )?(?:coming|in testing|not available|unsupported|not supported)|"
    r"get one email when it.s ready|"
    r"Outlier (?:runs |works |is )?only (?:runs )?(?:on |for )?(?:a |an )?(?:Mac|Apple Silicon)|"
    r"Outlier (?:runs on Apple Silicon Macs and nowhere else|(?:runs on|covers) one platform)|"
    r"Apple Silicon Macs? only|(?<!Mac: )Apple Silicon only(?!, M1 or newer)|"
    r"it.s Apple-Silicon-only|voice mode, Windows or Linux|(?<!this )Mac[- ]only\b|"
    r"Outlier (?:is |is an? )?Apple[- ]Silicon[- ]only|"
    r"only runs on Apple Silicon|Windows/Linux build)\b", re.I)
LARGER = r"(?:Quick|Core|Vision(?: 3\.8)?|Plus|all six|every (?:tier|model|feature)|larger models)"
PROMISE = re.compile(
    rf"\bWindows(?: PCs?)?[, :]+(?:Outlier |Pro |users |you )*"
    rf"(?:adds?|gets?|includes?|offers?|supports?|can (?:run|download|use)|comes with)\b[^.?!]{{0,65}}?\b{LARGER}\b"
    rf"|\b{LARGER}\b (?:is |are )?(?:runs? |available |included |supported )?(?:on|for) Windows\b"
    rf"|\bWindows (?:Pro )?(?:includes )?{LARGER}\b", re.I)


def copy(raw):
    # Include structured copy, exclude scripts (notably the mac-only.js URL),
    # and preserve all visible text.
    raw = re.sub(r'<!--.*?-->|<style\b.*?</style>|<script(?![^>]*ld\+json).*?</script>', ' ', raw, flags=re.S)
    raw = re.sub(r'<meta [^>]*content="([^"]*)"[^>]*>', r' \1 ', raw)
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', raw)).split())


def test_published_copy():
    names = subprocess.check_output(["git", "ls-files", "-z", "--", "*.html", "llms.txt"], cwd=ROOT)
    errors = []
    for name in filter(None, names.decode().split("\0")):
        text = copy((ROOT / name).read_text(encoding="utf-8"))
        # This describes the chip platform, not the app.
        if name == "learn/apple-silicon-best-local-ai-2026/index.html":
            text = text.replace("something that isn't Mac-only, well, this is Mac-only.", "")
        hits = [m[0] for rule in (DENIAL, PROMISE) for m in rule.finditer(text)]
        if hits:
            errors.append(f"{name}: {', '.join(hits)}")
    print(f"{len(errors)} pages with stale Windows claims")
    assert not errors, "\n".join(errors)


def test_plan_limits():
    for name, phrase in (
        # CEO 2026-12-22, ops launch/ORG/putoff/outlier.md
        ("pricing/index.html", "On Windows, Pro adds web search, projects and memory, with the Nano and Lite models. Memory is off until you turn it on in Settings, Privacy, Long-term Memory. Pro chats there hold more than 8K of context when the PC has the memory for it. The bigger models need a Mac."),
        # CEO 2026-12-22, ops launch/ORG/putoff/outlier.md
        ("download/index.html", "Runs Nano and Lite."),
        ("index.html", "One payment buys Pro. On Mac it includes all six models and every feature; on Windows it offers Nano and Lite."),
        ("llms.txt", "On Windows these are the only models, even with Pro.\nOn Mac, Pro adds every model"),
    ):
        raw = (ROOT / name).read_text(encoding="utf-8")
        assert phrase in raw, name
        assert windows_switch.WINDOWS_REQ in raw, name
        if name in ("pricing/index.html", "download/index.html"):
            assert "On Mac, Pro adds bigger models and the coding agent." in raw
            assert "On Mac, Pro adds Quick, Core, Vision and Plus" in raw
        if name == "index.html":
            # The Mac qualifier covers both columns, including the context and model limits.
            card = re.search(
                r'<div class="nosub price-card" role="group" aria-labelledby="pc-platform" data-price-card>\s*'
                r'<span class="pc-name pc-platform" id="pc-platform">For Mac</span>(.*?)<p class="pc-req">(.*?)</p>',
                raw, re.S,
            )
            assert card and card[2].startswith("An M1 or newer Mac on macOS 15+.")
            # CEO 2026-12-22: the outside audit read "All six models and every feature" as a promise to Windows buyers, who get two.
            assert '<li class="pc-y">Mac: all six models and every feature. Windows: Nano and Lite only</li>' in card[1]
            assert "(Pro on Mac: up to 128K)" in card[1]    # the Windows app opens 8,192 tokens per chat on every plan
            assert "Only Nano and Lite are available, even with Pro." in raw
            assert "On Mac, Pro includes all six models and every feature." in raw
            assert "Pro is one payment for all six models and every feature" not in raw
        if name == "llms.txt":
            assert "On Mac it includes all six tiers" in raw


def test_switch_undo_and_restore():
    url = windows_switch.live_installer_url(ROOT / windows_switch.RECORD)
    assert url
    for name in windows_switch.EDITS:
        raw = (ROOT / name).read_text(encoding="utf-8")
        off = windows_switch.render(raw, name, None)
        assert 'data-windows-download' not in off
        if name == "index.html":
            assert "No: Apple Silicon Macs only" in off
        if name == "thank-you.html":
            assert "An Apple Silicon Mac (M1 or newer) on macOS 15 or later" in off
            assert windows_switch.MAC_NOTE in off
        elif name in windows_switch.BUTTONS and name != "index.html":
            assert "Free to start (Nano and Lite). macOS 15+, Apple silicon." in off
            assert windows_switch.MAC_NOTE in off
        if name in windows_switch.ARTICLE_EDITS:
            assert windows_switch.MAC_NOTE in off
            assert windows_switch.MAC_LINK_HELPER in raw
            if name in windows_switch.BUTTONS:
                assert windows_switch.ARTICLE_REQ[1] in raw
                assert windows_switch.windows_button(name, url) in raw
        assert windows_switch.render(off, name, url) == raw, name


def test_examples():
    for sentence in ("Outlier is Mac-only.", "Windows is not supported.",
                     "Outlier only runs on Apple Silicon.", "No Windows version."):
        assert DENIAL.search(sentence)
    for tier in ("Quick", "Core", "Vision 3.8", "Plus"):
        assert PROMISE.search(f"On Windows, Pro adds {tier}.")
        assert PROMISE.search(f"{tier} is available on Windows.")
        assert not PROMISE.search(f"On Mac, Pro adds {tier}. Windows offers Nano and Lite.")


if __name__ == "__main__":
    test_published_copy()
    test_plan_limits()
    test_switch_undo_and_restore()
    test_examples()
