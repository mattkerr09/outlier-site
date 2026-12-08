#!/usr/bin/env python3
"""Apply or undo the Windows download copy in the static site."""
from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
RECORD = "data/windows_release.json"
WINDOWS_REQ = (
    "Windows 10 22H2 or Windows 11, 64-bit, with an AVX2 processor. "
    "16 GB RAM recommended. NVIDIA or AMD GPU optional."
)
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
WINDOWS_TRACKING = """<script>
document.addEventListener('click', function (e) {
  var a = e.target && e.target.closest ? e.target.closest('[data-windows-download]') : null;
  if (a && window.plausible) {
    var where = a.closest('[id]');
    try { window.plausible('Download', { props: { placement: where ? where.id : 'page', platform: 'windows' } }); } catch (err) {}
  }
}, true);
</script>"""

HOME_WAITLIST_NOTE = """      <!-- 10 Nov (CEO, Show HN prep): 40+ visitors a week arrive on Windows. Shown only when the browser says Windows; no date
           promised (the waiting list below deliberately names none). -->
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
HOME_EVENT = "try { window.plausible(buy ? 'Buy Click' : 'Download', { props: { placement: where } }); } catch (err) {}"
HOME_EVENT_WINDOWS = """var props = { placement: where };
      if (a.hasAttribute('data-windows-download')) props.platform = 'windows';
      try { window.plausible(buy ? 'Buy Click' : 'Download', { props: props }); } catch (err) {}"""

PBOX = (
    (MAC_NOTE, MAC_LINK_HELPER + "\n" + WINDOWS_TRACKING),
    ("Outlier · local AI for Mac ·", "Outlier · local AI for Mac and Windows ·"),
    (">Download free</a>", ">Download for Mac</a>"),
)
EDITS = {
    "index.html": (
        ("AI without the data center, local on your Mac",
         "AI without the data center for Mac and Windows", 2),
        ('AI without the data center, private on your Mac">', 'Private local AI for Mac and Windows">', 2),
        ("AI without the data center. Chats stay on your Mac unless",
         "Local AI for Mac and Windows. Chats stay on your device unless", 4),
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
        (HOME_EVENT, HOME_EVENT_WINDOWS),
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
        ("Download the DMG using the Download free button above.", "Select Download for Mac above."),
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
WINDOWS_BUTTON = re.compile(r' <a class="[^"]+" data-windows-download href="[^"]+" rel="nofollow">Download for Windows</a>')
HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
HTTPS_ASSET = re.compile(rf"https://(?:{HOST_LABEL}\.)+{HOST_LABEL}/(?:[A-Za-z0-9/_.~+-]|%2[bB])+")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")


def installer_url(record: dict) -> str:
    version = record.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("version must have three numbers, with an optional release suffix")
    url = record.get("installer_url")
    if not isinstance(url, str) or not HTTPS_ASSET.fullmatch(url):
        raise ValueError("installer_url must be an HTTPS download URL")
    parts = urlsplit(url)
    filename = unquote(parts.path.rsplit("/", 1)[-1])
    if filename not in (f"Outlier-{version}-x64-setup.exe", f"Outlier_{version}_x64-setup.exe"):
        raise ValueError("installer_url must name the x64 setup file for version")
    checksum = record.get("sha256")
    if not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum):
        raise ValueError("sha256 must be 64 hexadecimal characters")
    if type(record.get("bytes")) is not int or record["bytes"] <= 0:
        raise ValueError("bytes must be a positive integer")
    return url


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
        placement, css_class = BUTTONS[page]
        mac = re.compile(r'<a\b[^>]*href="[^"]+\?src=' + placement + r'&amp;to=[^"]+\.dmg"[^>]*>Download for Mac</a>')
        matches = mac.findall(text)
        if len(matches) != 1:
            raise ValueError(f"expected one Mac download button for {placement}")
        button = (f'<a class="{css_class}" data-windows-download href="{escape(url, quote=True)}" '
                  'rel="nofollow">Download for Windows</a>')
        text = replace(text, matches[0], matches[0] + " " + button)
    return text


def apply(root: Path) -> list[str]:
    record = json.loads((root / RECORD).read_bytes())
    if not isinstance(record, dict) or type(record.get("live")) is not bool:
        raise ValueError(f"{RECORD}: live must be true or false")
    url = installer_url(record) if record["live"] else None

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
