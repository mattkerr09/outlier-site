#!/usr/bin/env python3
"""Render /seo/ and then UNDO the pages the render only re-datestamped.

⚠️ WHY THIS EXISTS. `_seo_build/scripts/render.py` used to rewrite every page it owned on
every run, stamping today's date into `dateModified`, the visible byline and the
sitemap's `<lastmod>`. On 2026-09-08 a one-category prose fix that legitimately
changed SIX pages came out as **49 modified files** — 43 of them carrying nothing but
a new date and a new version string.

Publishing that would be a false freshness signal on 43 pages whose text did not
change, which is exactly what `scripts/jsonld_dateline_gate.py` exists to catch and
what the standing "fix-on-edit only, never bulk-run touch_dateline.py" rule forbids.
The trap is that the build looks like it succeeded: nothing errored, and the diff is
all real file content.

⇒ A BUILD THAT REGENERATES EVERYTHING REPORTS EVERY PAGE AS CHANGED. Diff the
CONTENT, not the file list.

The renderer is now retired. This wrapper checks the sitemap when the renderer
reports retirement. If a render runs, it discards date/version-only page edits
and uses the shared content-history rule for the sitemap dates.

Usage:  python3 scripts/render_seo_keep_datelines.py [--dry-run]
Run from the outlier-site repo root. Requires a clean-ish tree: it will refuse if
seo/ or sitemap.xml already has uncommitted changes, because it cannot then tell your
edits from the render's.
"""
import argparse
import pathlib
import re
import subprocess
import sys

from sitemap_lastmod_from_content import run as sitemap_lastmod

ROOT = pathlib.Path(__file__).resolve().parent.parent
JSONLD_DATE = re.compile(r'("dateModified"\s*:\s*")\d{4}-\d{2}-\d{2}')
VERSION_BYLINE = re.compile(r"(Last updated )\d{4}-\d{2}-\d{2}(\s*·\s*Outlier v)\d+\.\d+\.\d+")


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, check=check).stdout


def without_datelines(raw: str) -> str:
    return VERSION_BYLINE.sub(r"\1\2", JSONLD_DATE.sub(r"\1", raw))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be reverted, change nothing")
    args = ap.parse_args()

    dirty = git("status", "--short", "--", "seo/", "sitemap.xml").strip()
    if dirty:
        print("REFUSING: seo/ or sitemap.xml already has uncommitted changes.\n"
              "This script cannot tell your edits from the render's. Commit or stash first:\n"
              + dirty)
        return 2

    r = subprocess.run([sys.executable, "_seo_build/scripts/render.py"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 1 and r.stderr.strip() == "Renderer retired: pages are hand-owned; no files written":
        print(r.stderr.strip())
        return sitemap_lastmod(ROOT, check=True)
    # render.py exits non-zero on its own pre-existing shingle ERRORS; that is a
    # separate standing problem and must not silently abort this wrapper. Report it.
    if r.returncode != 0:
        print(f"note: render.py exited {r.returncode} (it has standing shingle errors); "
              f"continuing, since the pages were still written")

    changed = [f for f in git("diff", "--name-only", "--", "seo/").split() if f]
    real, churn = [], []
    for f in changed:
        if (ROOT / f).is_file() and without_datelines(git("show", f"HEAD:{f}")) == without_datelines(
                (ROOT / f).read_text(encoding="utf-8")):
            churn.append(f)
        else:
            real.append(f)

    print(f"rendered: {len(changed)} page(s) modified")
    print(f"  real content change : {len(real)}")
    print(f"  date/version churn  : {len(churn)}")
    for f in real:
        print("     REAL ", f)
    if args.dry_run:
        print("\n--dry-run: reverting nothing")
        return 0

    if churn:
        git("checkout", "--", *churn)
    git("checkout", "--", "sitemap.xml")

    print(f"\nreverted {len(churn)} churn-only page(s)")
    return sitemap_lastmod(ROOT, write=True)


if __name__ == "__main__":
    sys.exit(main())
