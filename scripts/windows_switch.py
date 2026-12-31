#!/usr/bin/env python3
"""Apply or undo the Windows download copy in the static site."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote

from wrap_counting_links import DL_WORKER
import top_download
import stamp_mac_only_version as mac_only
from windows_buy_line import NEEDS
import product_box


ROOT = Path(__file__).resolve().parents[1]
RECORD = "data/windows_release.json"
WINDOWS_REQ = "Windows 10 22H2 or Windows 11 on a 64-bit x86 processor with AVX2."
MAC_REQ = (
    "Apple Silicon only, M1 or newer, on macOS 15 or later "
    "(a free update). Intel Macs are not supported."
)
MAC_VERSION = mac_only.version(ROOT / mac_only.SOURCE)
MAC_NOTE = f'<script src="/js/mac-only.js?v={MAC_VERSION}" defer></script>'
MAC_LINK_HELPER = """<script>
(function () {
  var script = document.createElement('script');
  script.src = '/js/mac-only.js?v={version}';
  document.head.appendChild(script);
})();
</script>""".replace("{version}", MAC_VERSION)

HERO_FUND = '        <p class="hero-fund">Every purchase funds the next update. Our goal: frontier-level AI on your own computer.</p>\n'
# CEO, 2026-12-22: a Windows visitor reads what Pro adds there right under Buy. Each feature works on Windows in the app's code.
HERO_WINDOWS_PRO = """        <p class="hero-fund" data-win-pro hidden>On Windows, Pro runs Nano and Lite only and adds web search, projects and memory across chats. The bigger models need a Mac.</p>
        <script>if(/Windows/.test(navigator.userAgent))document.querySelector("[data-win-pro]").hidden=false;</script>
"""
# CEO, 2026-12-22: what runs on Windows is a plain fact beside the Windows download, and a Mac visitor does not see it. The class
# also hides the longer Windows lines further down the home page. A browser without scripts shows them to everyone.
HERO_WINDOWS_RUNS = '<span data-not-mac>Runs Nano and Lite on Windows.</span>'
MAC_VISITOR = ('<script>if(/Macintosh/.test(navigator.userAgent)'
               '&&!(navigator.maxTouchPoints>1))document.documentElement.classList.add("on-mac");</script>')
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
        ("One payment buys Pro. On Mac it includes all six models and every feature.",
         "One payment buys Pro. On Mac it includes all six models and every feature; on Windows it offers Nano and Lite."),
        # 16 Dec (CEO, Matthew's order): the title and h1 now lead with the data-center angle and name no platform, so they
        # have no entry here.
        # 18 Dec (CEO, Matthew's order): the four descriptions and the line under the h1 carry the approved promise. The
        # web-search, Research and cloud-model caveat moved down to the Private by default lead (the entry below).
        ("AI that runs on your Mac, with no data center. Private, offline, yours. Paid once, no subscription.",
         "AI that runs on your computer, with no data center. Private, offline, yours. Paid once, no subscription."),
        # 23 Dec 2026 (CEO): the four descriptions name the price again, from the sale source.
        ("AI that runs on your Mac, with no data center. Private, offline, yours. Free to start. Pro is ",
         "AI that runs on your computer, with no data center. Private, offline, yours. Free to start. Pro is ", 4),
        ("Outlier is a private AI chat and coding assistant for your Mac. Your words",
         "Outlier is a private AI chat and coding assistant for Mac and Windows. Your words"),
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
        (HERO_FUND, HERO_WINDOWS_PRO + HERO_FUND),
        ("Free on Mac. Pro is one payment.", "Free on Mac and Windows. Pro is one payment."),
        # Switched off, the waiting list below has this id, and the menu's Windows link has to land on it.
        ('<details id="windows-models">', '<details id="windows">'),
        (HOME_WAITLIST_NOTE,
         '      ' + MAC_VISITOR + '\n      <p class="win-link"><a href="/download/">See downloads for Mac and Windows</a>. ' + HERO_WINDOWS_RUNS + '</p>'),
        (HOME_WAITLIST, "<!-- Windows downloads are available at /download/. -->"),
        (f'<p class="hw-foot reveal">{MAC_REQ}</p>',
         f'<p class="hw-foot reveal">Mac: {MAC_REQ}</p>\n'
         f'    <p class="hw-foot reveal"><strong>Windows</strong> · {WINDOWS_REQ} <span data-not-mac>Only Nano and Lite are available, even with Pro.</span></p>'),
        (HOME_COMPARE_MAC.format(tier="Free"), HOME_COMPARE_WINDOWS.format(tier="Free")),
        (HOME_COMPARE_MAC.format(tier="Pro"), HOME_COMPARE_WINDOWS.format(tier="Pro")),
        ("[data-buy], a[href*", "[data-buy], [data-windows-download], a[href*"),
        (MAC_NOTE, MAC_LINK_HELPER),
        # 16 Dec (CEO sales to-do): the who-is-it-for lines name Windows only while the Windows download is live.
        ("For people who want AI chat and a coding assistant on their own Mac, and to keep client files or code on their own disk.",
         "For people who want AI chat on a Mac or Windows PC and a coding assistant on a Mac, and to keep client files or code on their own disk."),
        ("People who want AI chat and a coding assistant on their own Mac: writers, students, developers, and anyone who keeps client files or code on their own disk. It needs Apple Silicon (M1 or newer) and macOS 15 or later.",
         "People who want AI chat on their own Mac or Windows PC, a coding assistant on their Mac, or both: writers, students, developers, and anyone who keeps client files or code on their own disk. On Mac it needs Apple Silicon (M1 or newer) and macOS 15 or later. On Windows it needs Windows 10 22H2 or 11, 64-bit with AVX2, and offers Nano and Lite.", 2),
    ),
    "download/index.html": PBOX + (
        ("<title>Download Outlier | Outlier</title>", "<title>Download Outlier for Mac and Windows</title>"),
        ("Download Outlier for Mac: free to start, signed and notarized, for Apple silicon on macOS 15+.",
         "Download Outlier for Mac and Windows. Start free with Nano and Lite, no account and no API key needed."),
        ("Download Outlier for local AI chat on your Mac.",
         "Download Outlier for local AI chat on Mac and Windows."),
        (f"<h2>Before you download</h2>\n    <p>{MAC_REQ}</p>",
         f"<h2>Before you download</h2>\n    <p>Mac: {MAC_REQ}</p>\n"
         f"    <p><strong>Windows</strong> · {WINDOWS_REQ} Runs Nano and Lite.</p>"),
        ("<p>Current version:", "<p><strong>Mac.</strong> Current version:"),
        ("<h2>How to install Outlier</h2>", "<h2>How to install Outlier on Mac</h2>"),
        ("Download the DMG using the Download for Mac button above.", "Select Download for Mac above."),
        ("<h2>Download FAQ</h2>",
         "<h2>How to install Outlier on Windows</h2>\n"
         "    <p>Select Download for Windows above and open the installer. Open Outlier and download a model tier.</p>\n"
         "    <p>Updating by hand? Leave the delete box unticked, your chats stay.</p>\n"
         "    <h2>Download FAQ</h2>"),
        ("<p>Pro adds Quick, Core, Vision and Plus.",
         "<p>On Mac, Pro adds Quick, Core, Vision and Plus."),
    ),
    "pricing/index.html": PBOX + (
        # CEO 2026-12-22: the title, description and H1 are the CEO's words.
        ("<title>Outlier pricing | Outlier</title>", "<title>Outlier price: local AI app for Mac and Windows, pay once</title>"),
        ("Compare Outlier Free and Pro for Mac. Nano and Lite are free. Pay once for Pro, with no subscription and a 30-day refund.",
         "Run AI models on your own computer. Nano and Lite are free. Pro is a one-time purchase with no subscription and a 30-day refund."),
        ("<h1>Outlier pricing</h1>", "<h1>Outlier pricing: local AI you pay for once</h1>"),
        ('"name": "Outlier pricing"', '"name": "Outlier price: local AI app for Mac and Windows, pay once"'),
        ("Start with Free for everyday chat on your Mac. Choose Pro for the other four model tiers and every feature. "
         "Both plans run local AI on your own Mac.",
         "Start with Free for everyday chat. On Mac, choose Pro for the other four model tiers and every feature. "
         "Both plans run local AI on your own device."),
        ("<p>Pro adds Quick, Core, Vision and Plus to Nano and Lite.",
         "<p>On Mac, Pro adds Quick, Core, Vision and Plus to Nano and Lite."),
        # Only Nano and Lite have tested Windows downloads (gguf_pins.py).
        # A hardware fit alone does not make another tier available.
        ("<p>The licence activates on up to 3 Macs at a time.",
         "<p>On Windows, Pro adds web search, projects and memory, with the Nano and Lite models. Memory is off until you turn it on in Settings, Privacy, Long-term Memory. Pro chats there hold more than 8K of context when the PC has the memory for it. "
         "The bigger models need a Mac.</p>\n"
         "    <p>One licence covers Mac and Windows and activates on up to 3 Macs or PCs at a time."),
        ("<h2>Mac requirements and refunds</h2>\n"
         "    <p>Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>",
         "<h2>System requirements and refunds</h2>\n"
         "    <p>Mac: Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. Intel Macs are not supported.</p>\n"
         f"    <p><strong>Windows</strong> · {WINDOWS_REQ}</p>"),
    ),
    "llms.txt": (
        ("Nano and Lite are free. No account.", "Nano and Lite are free. No account. On Windows these are the only models, even with Pro."),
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
# 21 Dec (CEO, buying-path finding 6): a Windows buyer finished paying and was offered only the Mac file.
EDITS["thank-you.html"] = (
    (MAC_NOTE, MAC_LINK_HELPER),
    ("<p>An Apple Silicon Mac (M1 or newer) on macOS 15 or later, which is a free update. The\n"
     "      build is signed and notarized by Apple.</p>",
     "<p>Mac: Apple Silicon (M1 or newer) on macOS 15 or later, which is a free update. The\n"
     "      build is signed and notarized by Apple.</p>\n"
     f"    <p>Windows: {WINDOWS_REQ} Only Nano and Lite are available, even with Pro.</p>"),
)
BUTTONS = {
    "index.html": ("home-hardware", "btn btn-primary btn-sm"),
    "thank-you.html": ("thank-you", "btn"),
    "download/index.html": ("download-page", "pbox-dl"),
    "pricing/index.html": ("pricing-page", "pbox-dl"),
}

# These articles compare the Mac app or its tiers. Keep the comparison
# intact when disabling Windows, including each rival's own platform list.
PLATFORMS = ("Apple Silicon Macs only", "Apple Silicon Macs and Windows PCs")
ARTICLE_REQ = (
    PBOX[2][0],
    "Nano and Lite are free on Mac and Windows. Windows runs just those two models, even with Pro. "
    "The larger models require a Mac. For Mac, you need Apple silicon and macOS 15 or later. "
    "For Windows, you need " + WINDOWS_REQ + " " + NEEDS + " ",
)
ARTICLE_EDITS = {
    "best/best-ai-assistant-mac-2026/index.html": (),
    "best/local-ai-for-mac/index.html": (),
    "best/local-llm-for-coding/index.html": (),
    "best/private-ai-no-cloud/index.html": (),
    "how-to/run-ai-on-8gb-mac/index.html": (),
    "learn/who-should-not-use-local-ai/index.html": (PLATFORMS,),
    "vs/4-bit-vs-8-bit-quantization/index.html": (),
    "vs/deepseek-vs-qwen/index.html": (),
    "vs/gemma-vs-llama/index.html": (PLATFORMS,),
    "vs/gguf-vs-ggml/index.html": (("The Mac app offers six tiers.",
         "On Windows it uses GGUF for Nano and Lite, the two free models. "
         "The larger tiers require a Mac. The PC app needs " + WINDOWS_REQ),),
    "vs/grammarly-vs-local-ai/index.html": ((*PLATFORMS, 2),),
    "vs/index.html": (("Outlier (Mac, bundled models)", "Outlier (Mac and Windows, bundled models)"),
        ("local AI for Mac) and GPT4All", "local AI for Mac and Windows) and GPT4All"),
        ("Bench numbers and real tradeoffs, no spin.</p>", ARTICLE_REQ[1].strip() + "</p>"),
        PBOX[1],),
    "vs/jan-vs-ollama/index.html": (),
    "vs/lm-studio-alternative/index.html": (PLATFORMS,),
    "vs/local-ai-vs-api-for-developers/index.html": (PLATFORMS,),
    "vs/mac-native-ai-comparison/index.html": (PLATFORMS,
        ("No, Apple silicon required.", "Windows with Nano and Lite. No Linux build."),),
    "vs/mac-vs-nvidia-gpu-local-ai/index.html": (),
    "vs/mac-vs-pc-for-local-ai/index.html": (PLATFORMS,),
    "vs/mlx-vs-llama-cpp/index.html": (),
    "vs/notion-ai-vs-local-ai/index.html": (PLATFORMS,),
    "vs/ollama-vs-lm-studio/index.html": (PLATFORMS,),
    "vs/otter-ai-alternative-local/index.html": (PLATFORMS,),
    "vs/outlier-vs-aider/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-anythingllm/index.html": ((*PLATFORMS, 2),
        ("bundles models on Mac.", "bundles models on Mac and Windows."),
        ("own models on Mac.", "own models on Mac and Windows."),),
    "vs/outlier-vs-chatgpt/index.html": (PLATFORMS,),
    "vs/outlier-vs-cline/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-continue-dev/index.html": (PLATFORMS,),
    "vs/outlier-vs-deepseek-app/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-enchanted/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-gemini/index.html": (PLATFORMS,),
    "vs/outlier-vs-github-copilot/index.html": (),
    "vs/outlier-vs-gpt4all/index.html": ((*PLATFORMS, 3),
        ("Outlier (Mac) vs GPT4All", "Outlier (Mac and Windows) vs GPT4All"),
        ("local AI for Mac) and GPT4All", "local AI for Mac and Windows) and GPT4All"),),
    "vs/outlier-vs-grok/index.html": (PLATFORMS,),
    "vs/outlier-vs-jan/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-koboldcpp/index.html": ((*PLATFORMS, 3),),
    "vs/outlier-vs-lm-studio/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-meta-ai/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-microsoft-copilot/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-mistral-le-chat/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-msty/index.html": ((*PLATFORMS, 3),
        ("Outlier (Mac, bundled models)", "Outlier (Mac and Windows, bundled models)", 2),
        ("own models on Mac.", "own models on Mac and Windows."),),
    "vs/outlier-vs-notebooklm/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-ollama/index.html": (PLATFORMS,),
    "vs/outlier-vs-perplexity/index.html": (PLATFORMS,),
    "vs/outlier-vs-poe/index.html": (PLATFORMS,),
    "vs/outlier-vs-privategpt/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-sourcegraph-cody/index.html": (),
    "vs/outlier-vs-tabnine/index.html": (PLATFORMS,),
    "vs/outlier-vs-text-generation-webui/index.html": ((*PLATFORMS, 3),
        ("bundles models on Mac.", "bundles models on Mac and Windows."),),
    "vs/outlier-vs-windsurf/index.html": ((*PLATFORMS, 2),),
    "vs/outlier-vs-zed-ai/index.html": ((*PLATFORMS, 3),),
    "vs/qwen-vs-llama/index.html": (),
    "vs/self-hosted-vs-on-device-ai/index.html": (),
    "vs/unified-memory-vs-vram/index.html": (),
}
DOUBLE_BOX = "vs/lm-studio-alternative/index.html"
for page, edits in ARTICLE_EDITS.items():
    if page in ("vs/index.html", "vs/gguf-vs-ggml/index.html"):
        EDITS[page] = (*edits, PBOX[0])
    else:
        EDITS[page] = (PBOX[0], (*ARTICLE_REQ, 2 if page == DOUBLE_BOX else 1), *edits)
        BUTTONS[page] = (page.removesuffix("/index.html").replace("/", "-") + "-box-answer", "pbox-dl")

WINDOWS_BUTTON = re.compile(
    r' <a class="[^"]+" data-windows-download href="' + re.escape(DL_WORKER)
    + r'\?src=[a-z0-9-]+-windows&amp;to=[^"]+\.exe" rel="nofollow"(?: aria-label="[^"]*")?>Download for Windows</a>'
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


def windows_button(page: str, url: str, *, end=False) -> str:
    placement, css_class = BUTTONS[page]
    in_box = placement.endswith("-box-answer")        # an article's product box; the home, download and pricing pages have their own
    if end:
        placement = placement.removesuffix("-answer") + "-end"
    # Protect + and existing percent escapes from the worker's query decoding.
    href = f"{DL_WORKER}?src={placement}-windows&amp;to={quote(url, safe=':/')}"
    # RULES 112: the accessible name says where the button sits (product_box.PLACE), the visible words first.
    place = "in the closing box" if end else "in the answer box"
    name = f' aria-label="Download for Windows, {place}"' if in_box else ""   # only a product box has a second one to tell it from
    return (f'<a class="{css_class}" data-windows-download href="{href}" '
            f'rel="nofollow"{name}>Download for Windows</a>')


def replace(text: str, before: str, after: str, count: int = 1) -> str:
    if text.count(before) != count:
        raise ValueError(f"expected {count} match(es) for {before.splitlines()[0][:90]!r}")
    return text.replace(before, after)


# The Windows download inside the Mac vs PC page's "Which one do you own?" section.
FIT_MARK = "<!-- windows fit download -->"
FIT_WINDOWS = re.compile(r'<div class="pbox" data-pbox="fit-windows">.*?</div>', re.S)


def fit_windows_box(url: str) -> str:
    return ('<div class="pbox" data-pbox="fit-windows">\n<p class="pbox-btns"><a class="pbox-dl" '
            f'href="{DL_WORKER}?src=vs-mac-vs-pc-for-local-ai-fit-windows&amp;to={quote(url, safe=":/")}" rel="nofollow" '
            'aria-label="Download free for Windows, in the PC fit check">Download free for Windows</a></p>\n</div>')


def render(text: str, page: str, url: str | None) -> str:
    """The page switched on (a `url`) or off, with the strip above the Quick answer following the switch."""
    # The typed pricing and download templates still supply a dated direct tag.
    if page != "index.html" and (page in BUTTONS or page in ARTICLE_EDITS):
        text = mac_only.stamp(text, MAC_VERSION)
    text = top_download.remove(text)
    text = FIT_WINDOWS.sub(FIT_MARK, text)
    # Set the phone row aside while editing the requirements it repeats. Keep its offer intact.
    row = product_box._TOP_BUY_BLOCK.search(text) if product_box.TOP_BUY.get(page) == "join" else None
    if row:
        text = text[:row.start()] + text[row.end():]
    text = _render(text, page, url)
    if row:
        text = product_box.join_row(text, page, existing=row[0])
    text = top_download.add(text, page, url)
    return text.replace(FIT_MARK, fit_windows_box(url)) if url else text


def _render(text: str, page: str, url: str | None) -> str:
    # Normalize a previously generated page so a rerun can update the URL or undo the switch.
    if page in BUTTONS:
        text, applied = WINDOWS_BUTTON.subn("", text)
        expected = 2 if page == DOUBLE_BOX else 1
        if applied and applied != expected:
            raise ValueError(f"expected {expected} Windows download button(s)")
    elif page in ARTICLE_EDITS:
        applied = EDITS[page][0][1] in text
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
        # Two answer boxes use the same experiment tag. Keep that tag
        # on the original link and use the article slug for Windows.
        if page in ("vs/deepseek-vs-qwen/index.html", "vs/mac-vs-pc-for-local-ai/index.html"):
            placement = "cd-20261206-outlier-first"
        elif page == DOUBLE_BOX:
            placement = placement.removesuffix("-answer") + "-(?:answer|end)"
        mac = re.compile((r'<a class="pbox-dl" ' if page in ARTICLE_EDITS else r'<a\b')
                         + r'[^>]*href="' + re.escape(DL_WORKER)
                         + r'\?src=' + placement + r'&amp;to=[^"]+\.dmg"[^>]*>Download for Mac</a>')
        matches = mac.findall(text)
        if len(matches) != expected:
            raise ValueError(f"expected {expected} Mac download button(s) for {placement}")
        for link in matches:
            end = page == DOUBLE_BOX and "-box-end&amp;" in link
            text = replace(text, link, link + " " + windows_button(page, url, end=end))
    return text


def apply(root: Path, *, off: bool = False) -> list[str]:
    url = None if off else live_installer_url(root / RECORD)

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
    # The strip is on pages that need no other Windows edit: it follows the same switch.
    for page in top_download.pages(root):
        if page in EDITS:
            continue
        path = root / page
        before = path.read_bytes()
        after = top_download.add(before.decode("utf-8"), page, url).encode("utf-8")
        if before != after:
            changes[page] = after
    for page, after in changes.items():
        (root / page).write_bytes(after)
    return list(changes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=ROOT, help="site directory")
    parser.add_argument("--off", action="store_true", help="restore the Mac-only pages")
    args = parser.parse_args()
    try:
        changed = apply(args.root, off=args.off)
    except (OSError, ValueError) as error:
        parser.exit(1, f"windows_switch: {error}\n")
    print("windows_switch: " + (", ".join(changed) if changed else "no pages changed"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
