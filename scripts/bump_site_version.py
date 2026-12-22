#!/usr/bin/env python3
"""Move the site to a new app version: pointers AND the app-catalog snapshot.

    python3 scripts/bump_site_version.py 1.11.840 [--check]
    python3 scripts/bump_site_version.py 1.11.840 --size-only   # the download size only

WHY BOTH IN ONE COMMAND. tier_catalog_sync_gate compares models.csv to the app's
tier list, and in CI it can only do that through seo/_data/app_tiers.json, whose
`cut_from_version` must equal the version the site advertises. Those two facts
are set in different files, so doing them as two steps means one can be
forgotten — and the forgetting is silent until CI fails. Done together they
cannot diverge.

⚠️ POINTER SHAPES ONLY, NEVER THE BARE VERSION STRING. The benchmark notes name
the build each figure was measured on ("v1.11.804"); that is history a blind
replace would falsify. Same reason the app's own version bump leaves prose
mentions alone. The counts below are asserted before anything is written, and a
mismatch refuses outright — a shape that has changed shape is exactly where a
blind replace does damage.

⚠️ THE HOMEPAGE DOES NOT NARRATE RELEASES. Until 2026-09-24 this script asked for
"the new history sentence" on every bump, and the benchmark footnote on the
pricing section grew to 57 sentences (~18,000 characters) of changelog. What
changed in a release goes in its GitHub release notes; no_release_narration_gate.py
fails the site if narration comes back.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

from windows_switch import WINDOWS_BUTTON

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: published path -> how many bare "old version" mentions may legitimately remain.
#: Every page must reach zero: the homepage no longer narrates release history.
FILES = {"index.html": 0,
         "thank-you.html": 0,
         "learn/can-you-run-claude-locally/index.html": 0,
         # 2026-11-22 (1.11.1020's bump b9bfb63b failed CI): /download/ says "Current version: vX." and nothing moved it;
         # fixed by hand in 96a727ba4. Its two DMG links are the release-URL shape below.
         "download/index.html": 0}


# Only mask dated measurements and the first-use screenshot caption. A new,
# unrecognised version mention still stops the bump for review.
HISTORY_RE = re.compile(
    r"Captured \d{4}-\d{2}-\d{2} on Outlier 1\.11\.\d+"
    r"|Outlier [\d.]+, measured 22 (?:Nov|Dec) 2026"
    r"|Outlier [\d.]+, 22 December 2026"
    r"|Real screens: Outlier [\d.]+ on a clean macOS 15\.7\.7 virtual machine"
    r"|through the shipped [\d.]+ app on 2026-11-22"
    r"|Nano&rsquo;s speed is from build [\d.]+, measured on 2026-11-22"
)


def _pointer_count(s: str, version: str) -> int:
    """Count Mac version mentions outside history and the Windows installer link."""
    return HISTORY_RE.sub("", WINDOWS_BUTTON.sub("", s)).count(version)


def shapes(old: str, new: str) -> dict[str, str]:
    return {
        f'"softwareVersion": "{old}"': f'"softwareVersion": "{new}"',
        f'<span class="nav-ver">v{old}</span>': f'<span class="nav-ver">v{new}</span>',
        f"releases/download/v{old}/Outlier-{old}-arm64.dmg":
            f"releases/download/v{new}/Outlier-{new}-arm64.dmg",
        f'class="trust">v{old} ·': f'class="trust">v{new} ·',
        f"v{old} · notarized": f"v{new} · notarized",
        f"Current version: v{old}.": f"Current version: v{new}.",
    }


def sweep_download_urls(new: str, skip: set[pathlib.Path], check: bool) -> tuple[int, list]:
    """Re-point EVERY Download button on the site to `new`, using the gate's own
    finder (download_version_gate.DL_RE / scan), so the two can never disagree
    about what a download URL is.

    Why: FILES above names three pages, while the gate reads all of them. On
    2026-09-23 five hand-made /seo/ pages were still linking v1.11.827 — twenty-five
    versions stale — because no bump had ever been told they existed, and the
    /seo/ freeze had been hiding them. Only the DMG pointer (tag + filename) is
    rewritten; prose version mentions are left alone, as everywhere else here.
    -> (pages changed, [(path, new_text)]) — nothing is written here."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import download_version_gate as _gate  # one definition of "a download URL"
    repl = f"releases/download/v{new}/Outlier-{new}-arm64.dmg"
    planned = []
    # Guides can also contain source-only links, which the DMG scan cannot
    # discover. Repair those alongside the normal URL sweep, retaining each tag.
    guides = set((ROOT / "will-it-run").glob("*/index.html"))
    for p in sorted({h[0] for h in _gate.scan(ROOT)} | guides):
        p = p if p.is_absolute() else ROOT / p
        if p in skip:
            continue
        s = p.read_text(encoding="utf-8")
        t = _gate.DL_RE.sub(repl, s)
        if p in guides:
            t = re.sub(r'(href="https://outlier\.host/dl/outlier\?src=will-it-run-[a-z0-9-]+)"',
                       rf'\1&amp;to=https://github.com/Outlier-host/outlier-app-releases/{repl}"', t)
        if t != s:
            n = t.count(repl) - s.count(repl)
            print(f"  {p.relative_to(ROOT)}: {n} download URL(s) -> v{new}")
            planned.append((p, t))
    return len(planned), planned


def write_size(version: str, check: bool = False) -> int:
    """seo/_data/release.json from the GitHub release asset's size, then every size claim swept to it.
    OUTLIER_DMG_BYTES (the staged DMG's size) stands in only when the release API cannot be read."""
    import os
    sys.path.insert(0, str(ROOT / "scripts"))
    import download_size as _ds
    try:
        n = _ds.fetch_release_bytes(version)
        how = "the GitHub release asset"
    except Exception as e:                      # noqa: BLE001 — any failure to read the record
        if not os.environ.get("OUTLIER_DMG_BYTES"):
            print(f"  ⚠️ SIZE NOT WRITTEN: the release record for v{version} could not be read ({e}). "
                  "download_size_gate will refuse until scripts/bump_site_version.py "
                  f"{version} --size-only runs.")
            return 1
        n, how = int(os.environ["OUTLIER_DMG_BYTES"]), "OUTLIER_DMG_BYTES (the staged DMG)"
    planned = _ds.sweep(_ds.mb(n), ROOT)
    print(f"  size: {n:,} bytes = {_ds.mb(n)} MB, from {how}; {len(planned)} page(s) "
          f"{'would change' if check else 'written'}")
    if not check:
        _ds.write(version, n, ROOT)
        for p, t in planned:
            p.write_text(t, encoding="utf-8")
    return 0


def current_version() -> str | None:
    m = re.search(r'"softwareVersion":\s*"([\d.]+)"',
                  (ROOT / "index.html").read_text(encoding="utf-8", errors="replace"))
    return m.group(1) if m else None


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    new = argv[0]
    check = "--check" in argv
    if not re.fullmatch(r"\d+\.\d+\.\d+", new):
        print(f"FAIL: {new!r} is not a version.")
        return 1
    if "--size-only" in argv:
        # Repair the size without a version bump: the record + every claim, for `new` (the advertised version).
        return write_size(new, check)
    if "--sweep-only" in argv:
        # Repair drift without a version bump: every Download button -> `new`.
        n, planned = sweep_download_urls(new, set(), check)
        if not check:
            for p, s in planned:
                p.write_text(s, encoding="utf-8")
        print(f"  --sweep-only: {n} page(s) {'would change' if check else 'written'}.")
        return 0
    old = current_version()
    if not old:
        print("FAIL: cannot read the version the site currently advertises.")
        return 1
    if old == new:
        print(f"FAIL: the site already advertises {new}; nothing to bump.")
        return 1

    rc = 0
    planned: list[tuple[pathlib.Path, str]] = []
    for name, allowed in FILES.items():
        p = ROOT / name
        s = p.read_text(encoding="utf-8")
        before = _pointer_count(s, old)
        for a, b in shapes(old, new).items():
            s = s.replace(a, b)
        left = _pointer_count(s, old)
        ok = left == allowed
        print(f"  {name}: {before} -> {left} (expected {allowed}) {'OK' if ok else 'MISMATCH'}")
        if not ok:
            rc = 1
        planned.append((p, s))
    if rc:
        print("  REFUSING to write: a count did not match, so a pointer shape has "
              "changed shape. Fix the shape list rather than forcing it through.")
        return 1

    # Every OTHER page's Download button, found the way the gate finds them.
    _n, _swept = sweep_download_urls(new, {p for p, _ in planned}, check)
    planned.extend(_swept)

    if check:
        print("  --check: nothing written.")
        return 0

    for p, s in planned:
        p.write_text(s, encoding="utf-8")

    # The snapshot must carry the SAME version, or the gate refuses — which is
    # the whole point of doing these together.
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "refresh_app_tiers.py")],
                       capture_output=True, text=True)
    sys.stdout.write("  " + (r.stdout.strip() or r.stderr.strip()) + "\n")
    if r.returncode != 0:
        print("  ⚠️ POINTERS ARE WRITTEN BUT THE SNAPSHOT IS NOT. The gate will "
              "refuse until it is — that refusal is the guard working. Re-run "
              "scripts/refresh_app_tiers.py with the app reachable.")
        return 1

    # 2026-10-24: the download's size, from the release record — never typed (download_size.py says why).
    rc_size = write_size(new)
    if rc_size:
        return rc_size

    print(f"\n  written. No prose edits: what changed in {new} belongs in its GitHub "
          "release notes, never on the homepage (no_release_narration_gate.py).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
