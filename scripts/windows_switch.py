#!/usr/bin/env python3
"""Apply or undo the Windows download copy in the static site."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote

from wrap_counting_links import DL_WORKER


ROOT = Path(__file__).resolve().parents[1]
RECORD = "data/windows_release.json"
WINDOWS_REQ = "Windows 10 22H2 or Windows 11 on a 64-bit x86 processor with AVX2."
MAC_REQ = (
    "Apple Silicon only, M1 or newer, on macOS 15 or later "
    "(a free update). Intel Macs are not supported."
)
MAC_NOTE = '<script src="/js/mac-only.js?v=20261123" defer></script>'
MAC_LINK_HELPER = """<script>
(function () {
  var platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
  if (/Win/i.test(platform) || /Windows/.test(navigator.userAgent || '')) return;
  var script = document.createElement('script');
  script.src = '/js/mac-only.js?v=20261123';
  document.head.appendChild(script);
})();
</script>"""

HOME_WAITLIST_NOTE = """      <!-- Show the waiting list link only on Windows and leave out a release date. -->
      <p class="win-link" hidden>On Windows? A Windows version is in testing. <a href="#windows">Get one email when it&rsquo;s ready</a>.</p>"""
HOME_WAITLIST = """<!-- Windows waiting list. Renders into this div; the script does nothing if it
     is absent, so placement is a decision made here rather than guessed. -->
<!-- 10 Nov (Lighthouse contrast 1.08): the widget's shadow :host{all:initial} reset its text to black on its dark card;
     a colour set on the host element wins over :host, so the text is readable again. -->
<div id="windows" data-win-notify style="max-width:520px;margin:1.25rem auto 0;color:var(--text);scroll-margin-top:90px"></div>
<script src="https://kerr-subscribe.kerrco.workers.dev/notify.js" defer></script>
<script>(function(){try{var w=/Windows/i.test(navigator.userAgent)||/Win/i.test((navigator.userAgentData&&navigator.userAgentData.platform)||"");if(w){document.querySelectorAll(".win-link").forEach(function(e){e.hidden=false;});}}catch(_){}})();</script>"""
HOME_COMPARE_MAC = '<td class="n us" data-label="Outlier {tier}">No: Apple Silicon Macs only</td>'
HOME_COMPARE_WINDOWS = '<td class="y us" data-label="Outlier {tier}">Windows</td>'

PBOX = (
    (MAC_NOTE, MAC_LINK_HELPER),
    ("Outlier · local AI for Mac ·", "Outlier · local AI for Mac and Windows ·"),
    # 14 Dec (CEO): the line under Download for Mac and Download for Windows named only the Mac, which told a
    # Windows buyer the button beside it was not for them.
    ("Free to start (Nano and Lite). macOS 15+, Apple silicon. ",
     "Free to start (Nano and Lite). Mac: macOS 15+, Apple silicon. Windows: 10 22H2 or 11, 64-bit with AVX2. "),
)
EDITS = {
    "index.html": (
        ("AI without the data center, local on your Mac",
         "AI without the data center for Mac and Windows", 2),
        ('AI without the data center, private on your Mac">', 'Private local AI for Mac and Windows">', 2),
        ("AI without the data center. Chats stay on your Mac unless",
         "Local AI for Mac and Windows. Chats stay on your computer unless", 4),
        ('<span class="dot"></span> Private AI chat and coding assistant · runs on your Mac · notarized by Apple',
         '<span class="dot"></span> Private AI chat and coding assistant · Mac and Windows'),
        ('Private and offline, on your&nbsp;Mac.</span></h1>',
         'Private and offline on Mac and Windows.</span></h1>'),
        ("Outlier runs the model on your own Mac, so your code and chats stay on it unless",
         "Outlier runs the model on your computer, so your code and chats stay there unless"),
        ("Outlier's six model tiers run on your Mac, so your chats stay there unless",
         "Outlier runs models locally, so your chats stay on your computer unless"),
        ("Inference runs on your Mac; chat history and memory stay on your disk.",
         "The model runs on your computer. Chat history and memory stay on your disk.", 2),
        ("The model runs on your Mac and answers with the network off:",
         "The model runs on your computer and answers with the network off:", 2),
        ('"alternateName": "Outlier for Mac"', '"alternateName": "Outlier for Mac and Windows"'),
        ('"operatingSystem": "macOS 15+ (Apple Silicon)"',
         '"operatingSystem": "macOS 15+ (Apple Silicon), Windows 10 22H2 or Windows 11 (64-bit, AVX2)"'),
        ('"processorRequirements": "Apple Silicon (M1 or later)"',
         '"processorRequirements": "Mac: Apple Silicon (M1 or later). Windows: 64-bit x86 with AVX2."'),
        (HOME_WAITLIST_NOTE,
         '      <p class="win-link"><a href="/download/">See downloads for Mac and Windows</a>.</p>'),
        (HOME_WAITLIST, "<!-- Windows downloads are available at /download/. -->"),
        (f'<p class="hw-foot reveal">{MAC_REQ}</p>',
         f'<p class="hw-foot reveal">Mac: {MAC_REQ}</p>\n'
         f'    <p class="hw-foot reveal"><strong>Windows</strong> · {WINDOWS_REQ}</p>'),
        (HOME_COMPARE_MAC.format(tier="Free"), HOME_COMPARE_WINDOWS.format(tier="Free")),
        (HOME_COMPARE_MAC.format(tier="Pro"), HOME_COMPARE_WINDOWS.format(tier="Pro")),
        ("[data-buy], a[href$", "[data-buy], [data-windows-download], a[href$"),
        (MAC_NOTE, MAC_LINK_HELPER),
    ),
    "download/index.html": PBOX + (
        ("<title>Download Outlier | Outlier</title>", "<title>Download Outlier for Mac and Windows</title>"),
        ("Download Outlier for Mac: free to start, signed and notarized, for Apple silicon on macOS 15+.",
         "Download Outlier for Mac and Windows. Start free with Nano and Lite."),
        ("Download Outlier for local AI chat on your Mac.",
         "Download Outlier for local AI chat on Mac and Windows."),
        (f"<h2>Before you download</h2>\n    <p>{MAC_REQ}</p>",
         f"<h2>Before you download</h2>\n    <p>Mac: {MAC_REQ}</p>\n"
         f"    <p><strong>Windows</strong> · {WINDOWS_REQ}</p>"),
        ("<p>Current version:", "<p><strong>Mac.</strong> Current version:"),
        ("<h2>How to install Outlier</h2>", "<h2>How to install Outlier on Mac</h2>"),
        ("Download the DMG using the Download for Mac button above.", "Select Download for Mac above."),
        ("<h2>Download FAQ</h2>",
         "<h2>How to install Outlier on Windows</h2>\n"
         "    <p>Select Download for Windows above and open the installer. Open Outlier and download a model tier.</p>\n"
         "    <h2>Download FAQ</h2>"),
        ("<p>Pro adds Quick, Core, Vision and Plus.",
         "<p>On Mac, Pro adds Quick, Core, Vision and Plus."),
    ),
    "pricing/index.html": PBOX + (
        ("<title>Outlier pricing | Outlier</title>", "<title>Outlier pricing for Mac and Windows</title>"),
        ("Compare Outlier Free and Pro for Mac.", "Compare Outlier Free and Pro for Mac and Windows."),
        ("Start with Free for everyday chat on your Mac. Choose Pro for the other four model tiers and every feature. "
         "Both plans run local AI on your own Mac.",
         "Start with Free for everyday chat. On Mac, choose Pro for the other four model tiers and every feature. "
         "Both plans run local AI on your own device."),
        ("<p>Pro adds Quick, Core, Vision and Plus to Nano and Lite.",
         "<p>On Mac, Pro adds Quick, Core, Vision and Plus to Nano and Lite."),
        # 14 Dec (CEO): what Pro gives a Windows buyer, from the Windows build itself (main.js hides the plus and
        # vision38 tiers and computer use on Windows; docs/plans/WINDOWS_PLAN_2026-11-07.md "Not in the first release").
        ("<p>The licence activates on up to 3 Macs at a time.",
         "<p>On Windows, Pro adds Quick and Core when your PC passes the hardware check, and the coding agent, "
         "which asks before every command it runs. Plus, Vision, voice, computer use and fine-tuning are Mac only for now.</p>\n"
         "    <p>One licence covers Mac and Windows and activates on up to 3 Macs or PCs at a time."),
        ("<h2>Mac requirements and refunds</h2>\n"
         "    <p>Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>",
         "<h2>System requirements and refunds</h2>\n"
         "    <p>Mac: Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>\n"
         f"    <p><strong>Windows</strong> · {WINDOWS_REQ}</p>"),
    ),
    "llms.txt": (
        ("> AI without the data center. Outlier runs AI models on your own Mac, so your chats never need a data center.\n"
         "> Under the hood: a Mac-native local AI runtime with a custom paged Mixture-of-Experts inference engine.",
         "> AI without the data center. Outlier runs AI models on Mac and Windows.\n"
         "> The Mac app has a custom paged Mixture-of-Experts inference engine."),
        ("macOS 15+, Apple silicon. Runs on the Mac, works offline.",
         "Runs offline on Mac and Windows once you download a model."),
        ("- Windows: in testing, no date promised.",
         f"- Windows: {WINDOWS_REQ} Download at https://outlier.host/download/."),
        ("Outlier runs only on Apple Silicon Macs and ships six tested tiers.",
         "Outlier runs on Mac and Windows. The Mac app ships six tested tiers."),
        ("- Run on an Intel Mac, on Windows or Linux, or on a phone. It needs Apple silicon (M1 or newer) and "
         "macOS 15 or later. A Windows version is in testing, with no date promised.",
         "- Run on an Intel Mac, on Linux, or on a phone. See Requirements for supported systems."),
    ),
}
BUTTONS = {
    "index.html": ("home-hardware", "btn btn-primary btn-sm"),
    "download/index.html": ("download-page", "pbox-dl"),
    "pricing/index.html": ("pricing-page", "pbox-dl"),
}
WINDOWS_BUTTON = re.compile(
    r' <a class="[^"]+" data-windows-download href="' + re.escape(DL_WORKER)
    + r'\?src=[a-z0-9-]+-windows&amp;to=[^"]+\.exe" rel="nofollow">Download for Windows</a>'
)
RELEASE_ASSET = re.compile(
    r"https://github\.com/Outlier-host/outlier-app-releases/releases/download/"
    r"((?:[A-Za-z0-9_.~+-]|%2[bB])+)/((?:[A-Za-z0-9_.~+-]|%2[bB])+)"
)
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")


def installer_url(record: dict) -> str:
    version = record.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("version must have three numbers, with an optional release suffix")
    url = record.get("installer_url")
    asset = RELEASE_ASSET.fullmatch(url) if isinstance(url, str) else None
    if not asset:
        raise ValueError("installer_url must name a tagged asset in the Outlier GitHub release repo")
    tag, filename = map(unquote, asset.groups())
    if tag != f"v{version}":
        raise ValueError("installer_url must use the release tag for version")
    if filename not in (f"Outlier-{version}-x64-setup.exe", f"Outlier_{version}_x64-setup.exe"):
        raise ValueError("installer_url must name the x64 setup file for version")
    return url


def live_installer_url(path: Path) -> str | None:
    record = json.loads(path.read_bytes())
    if not isinstance(record, dict) or type(record.get("live")) is not bool:
        raise ValueError(f"{RECORD}: live must be true or false")
    confirmed = record.get("windows_pro_features_confirmed", False)
    if type(confirmed) is not bool:
        raise ValueError(f"{RECORD}: windows_pro_features_confirmed must be true or false")
    if not record["live"]:
        return None
    if not confirmed:
        raise ValueError(f"{RECORD}: confirm Windows Pro features before going live "
                         "(windows_pro_features_confirmed must be true)")
    return installer_url(record)


def windows_button(page: str, url: str) -> str:
    placement, css_class = BUTTONS[page]
    # Protect + and existing percent escapes from the worker's query decoding.
    href = f"{DL_WORKER}?src={placement}-windows&amp;to={quote(url, safe=':/')}"
    return (f'<a class="{css_class}" data-windows-download href="{href}" '
            'rel="nofollow">Download for Windows</a>')


def replace(text: str, before: str, after: str, count: int = 1) -> str:
    if text.count(before) != count:
        raise ValueError(f"expected {count} match(es) for {before.splitlines()[0][:90]!r}")
    return text.replace(before, after)


def render(text: str, page: str, url: str | None) -> str:
    # Normalize a previously generated page so a rerun can update the URL or undo the switch.
    if page in BUTTONS:
        text, applied = WINDOWS_BUTTON.subn("", text)
        if applied > 1:
            raise ValueError("more than one generated Windows download button")
    else:
        applied = "- Windows: " + WINDOWS_REQ in text
    if applied:
        for before, after, *count in reversed(EDITS[page]):
            text = replace(text, after, before, *count)
    if url is None:
        return text

    for edit in EDITS[page]:
        text = replace(text, *edit)
    if page in BUTTONS:
        placement, _ = BUTTONS[page]
        mac = re.compile(r'<a\b[^>]*href="' + re.escape(DL_WORKER)
                         + r'\?src=' + placement + r'&amp;to=[^"]+\.dmg"[^>]*>Download for Mac</a>')
        matches = mac.findall(text)
        if len(matches) != 1:
            raise ValueError(f"expected one Mac download button for {placement}")
        text = replace(text, matches[0], matches[0] + " " + windows_button(page, url))
    return text


def apply(root: Path) -> list[str]:
    url = live_installer_url(root / RECORD)

    # Check every page before writing any, so a stale anchor leaves the site alone.
    changes = {}
    for page in EDITS:
        path = root / page
        before = path.read_bytes()
        try:
            after = render(before.decode("utf-8"), page, url).encode("utf-8")
        except ValueError as error:
            raise ValueError(f"{page}: {error}") from error
        if before != after:
            changes[page] = after
    for page, after in changes.items():
        (root / page).write_bytes(after)
    return list(changes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=ROOT, help="site directory")
    args = parser.parse_args()
    try:
        changed = apply(args.root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"windows_switch: {error}\n")
    print("windows_switch: " + (", ".join(changed) if changed else "no pages changed"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
