#!/usr/bin/env python3
"""Performance figures on the page must match seo/_data/models.csv.

THE DRIFT THAT CAUSED THIS GATE (2026-08, since resolved -- kept because it is the
shape to watch for, not the current state):

    tier     models.csv        index.html
    plus     1.59 tok/s        2.1 tok/s      <- page was 32% FASTER than the data
    quick    14.6 tok/s        "Not measured" <- page was more conservative

Plus was the serious one. benchmarks.csv recorded 1.31/1.55/1.59/1.61 tok/s across
K=4/20/32/48, models.csv carried 1.59, docs/v11_engine_modes.md reported 1.67.
Nothing measured was 2.1. The page was publishing the best of several conflicting
runs -- a figure a reader cannot reproduce, which is the failure this site exists to
argue against. All six tiers agree today.

WHAT THIS GATE GOT WRONG ABOUT ITSELF (found 2026-09-08). It reported

    [known] vision   page=17.2   csv=(blank)   "models.csv is blank..."

and passed. models.csv was NOT blank: it carries 17.2 for vision with its own
provenance line. The lookup missed because the page tier is "vision" and the csv
tier_id is "vision38" -- the same rename that needed three changes in the desktop
app needed one here too, and did not get it. `want or "(blank)"` then printed a
MISSING ROW and an EMPTY FIELD as the same word, so the miss was invisible, and a
CONFLICTS entry excusing a tier the gate could not compare made it look deliberate.

Proved by running the previous version against a copy of the site with the home
page's Vision decode moved 17.2 -> 19.9: it exited 0. This version exits 1 with
"vision38: page says 19.9, models.csv says 17.2". Both other conflict entries were
dead the same way, so CONFLICTS now ships EMPTY.

A RESOLVED CONFLICT IS NOW A FAILURE. If a tier listed in CONFLICTS has page and csv
agreeing, the gate fails and asks for the entry to be deleted. A suppressed check
that would now pass can never fail again -- the same defect as a non-strict xfail
that xpasses, which sat green here for weeks.

    python3 scripts/figure_provenance_gate.py
    python3 scripts/figure_provenance_gate.py <root>
"""
from __future__ import annotations

import csv
import html
import re
import sys
from pathlib import Path


#: WHERE EACH HEADLINE FIGURE COMES FROM — recorded so nobody re-audits these, and
#: so a future edit has to argue with a source rather than a memory.
#:
#:   MMLU (53.0 / 77.5 / 81.5 / 89.5, n=200)
#:       The SHIPPING 4-bit build measured on this hardware. Deliberately NOT the
#:       same evaluation as FINAL_LAUNCH_NUMBERS.md, which reports the BF16 base on
#:       a B200 cluster at n=14042 (Nano 0.7250, Core 0.8467, int4 0.8408). Both are
#:       real; the page publishes the build a customer downloads and names it.
#:
#:   SWE-bench 46.0% (23/50, blind, official Docker, v1.11.757)
#:       docs/analysis/SWE_BLIND_v757_DENOMINATOR_2026-08-09.md. The run's own
#:       artifact said 24/54 = 44.4% and was CONTAMINATED — four rows left over from
#:       an unrelated run were graded. Scoped to the seed-42 N=50 sample it is
#:       23/50 = 46.0%, verified complete with `missing = pick50 - submitted == 0`.
#:       Note the contamination LOWERED the headline, so an unimpressive number is
#:       not evidence of a clean one.
#:       ⚠️ FINAL_SWE_BLIND_RESULTS.md in the parent repo reports 0/50 for compact
#:       on 2026-06-25 and CONTRADICTS this. It is a failed run, not a result: the
#:       same period measured 18/40 = 45.0%. Do not treat that file as authority.
#:
#:   Plus decode 1.59 tok/s
#:       sprints/v18_plus_ship/artifacts/K_SWEEP_RESULTS.md, the pre-ship sweep that
#:       locked the setting ("K=20 stays locked"). 2.1 had no artifact anywhere.
#:
#:   Quick decode — page says "Not measured", and that is RIGHT.
#:       models.csv carries 14.6, which OUTLIER_SESSION_HISTORY_RECON.md records as
#:       "site-only". The data file holds the unsourced figure, not the page.

#: Known, deliberate divergences. Each needs a reason and, where it exists, the
#: conflicting sources — so an exception cannot be added without stating its case.
CONFLICTS: dict[tuple[str, str], str] = {
    # EMPTY, and the check below keeps it honest.
    #
    # It held two entries until 2026-09-08 and BOTH had gone dead:
    #   ("quick","toks")  said models.csv has 14.6 and the page says "Not measured".
    #                     Both are 43.6 today.
    #   ("vision","toks") said models.csv is blank and the page says 16.31, sourced to
    #                     docs/v11_engine_modes.md. Both halves false: models.csv
    #                     carries 17.2 with its own provenance, the page says 17.2,
    #                     and the 16.31 in that doc is a DIFFERENT MODEL (Vision
    #                     35B-A3B, not Vision 3.8 27B dense).
    #
    # The vision entry was also hiding a lookup failure -- see the tier map above --
    # so the tier it excused was one the gate could not have compared anyway.
}

MIN_TIERS = 5


def page_figures(root: Path):
    s = (root / "index.html").read_text(encoding="utf-8", errors="ignore")
    m = re.search(r'<section id="benchmarks".*?</section>', s, re.S)
    if not m:
        return {}
    out = {}
    for row in re.findall(r"<tr>(.*?)</tr>", m.group(1) if m.lastindex else m.group(0), re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", " ", c)).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
        if len(cells) < 4 or "Outlier" not in cells[0]:
            continue
        name = cells[0].lower()
        tier = next((t for t in ("nano", "lite", "quick", "core", "code", "plus", "vision")
                     if t in name), None)
        if not tier:
            continue
        # models.csv keys the vision row as "vision38", not "vision". Without this
        # the lookup missed, `want` came back empty, and the gate printed
        # "csv=(blank)" for a row that holds 17.2 -- a MISSING ROW and an EMPTY
        # FIELD printed the same word. A retired/renamed tier is never one change.
        tier = {"core": "compact", "vision": "vision38"}.get(tier, tier)
        # Find the decode cell by CONTENT, not position. This read cells[3]
        # until a HumanEval column was inserted at index 2 and shifted Decode
        # to index 4 — the gate then reported four tiers as "page says None",
        # i.e. it failed because the TABLE changed shape, not because a figure
        # diverged. Only the decode column carries "tok/s", so scanning is
        # both safe and immune to future columns.
        tok = next((re.search(r"([\d.]+)\s*tok/s", c) for c in cells[1:]
                    if re.search(r"([\d.]+)\s*tok/s", c)), None)
        out[tier] = tok.group(1) if tok else None
    return out



def check_plus_decode_sitewide(root):
    """Every page stating a Plus decode rate on an M1 Ultra must state models.csv's.

    Shipped defect this exists for: models.csv and the home page said 1.59 while 73
    occurrences across 43 other pages said 2.1 -- a ~32% overstatement of the
    flagship tier, several citing FINAL_LAUNCH_NUMBERS.md, which says 1.59. Twelve
    gates stayed green because this gate compared only the HOME page against
    models.csv. A figure is not sourced because one page agrees with the data file.

    Attribution is by NEAREST TIER NAME, not proximity. A first attempt flagged
    Core's 20.7 and Nano's 71.7 on pages where the word "Plus" merely appeared
    within 190 characters -- on a lineup page every number is near every tier.
    """
    import html as _h
    root = Path(root)
    mp = root / "seo" / "_data" / "models.csv"
    if not mp.is_file():
        return ["models.csv missing -- cannot verify Plus decode"]
    plus = next((r for r in csv.DictReader(mp.open()) if r["tier_id"] == "plus"), None)
    if not plus or not plus.get("m1_ultra_toks"):
        return ["models.csv has no Plus m1_ultra_toks -- cannot verify"]
    want = float(plus["m1_ultra_toks"])

    # The engine-comparison dataset measures V9/V10/V11 against each other on its own
    # per-token RSS protocol; its V9 row must stay on that protocol or the comparison
    # stops being like-for-like. It carries an inline note reconciling the two.
    #
    # 2026-09-29: the exemption used to cover the WHOLE page, so the page's quick answer
    # and FAQ ("It runs Plus 397B at about 2.1 tok/s" -- the current engine's speed, the
    # line a skimmer reads) went unchecked for months while the rest of the site said
    # 1.59. Only the comparison section itself is exempt now, cut out between these two
    # headings. A heading that goes missing is a failure, not a quiet wider exemption.
    PROTOCOL_SECTIONS = {
        "data/v11-streaming-engine-benchmarks/index.html":
            # 2026-10-13: the headings lost their em-dashes in the body-copy pass; same section, same exemption
            ("<h2>Plus 397B-A17B: engine comparison</h2>", "<h2>Vision 35B-A3B: engine comparison</h2>"),
    }
    TIER = re.compile(r"\b(Nano|Lite|Quick|Core|Code|Vision|Plus|397B)\b", re.I)
    # models.csv's column is m1_ultra_toks. A figure explicitly about other silicon
    # is a different measurement, not a contradiction.
    OTHER_SILICON = re.compile(r"\bM[234]\b|\bM1 (Pro|Max)\b", re.I)

    bad, scanned, checked = [], 0, 0
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root).as_posix()
        if "_seo_build" in rel:
            continue
        scanned += 1
        raw = f.read_text(errors="replace")
        if rel in PROTOCOL_SECTIONS:
            start, end = PROTOCOL_SECTIONS[rel]
            a, b = raw.find(start), raw.find(end)
            if a < 0 or b < a:
                bad.append(f"{rel}: protocol-section headings not found -- cannot tell the "
                           f"exempt comparison from the page's own claims")
                continue
            raw = raw[:a] + raw[b:]
        # Meta/og/twitter descriptions live INSIDE a tag, so stripping tags deletes
        # them -- and they are exactly the text search engines and AI crawlers show.
        # A control aimed at one of them found the gate reading clean on a page whose
        # search snippet carried the wrong number.
        metas = " ".join(mm.group(1) for mm in re.finditer(
            r'<meta[^>]+content="([^"]*)"', raw, re.I))
        txt = _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw) + " " + metas))
        # A page whose whole subject is Plus states its speed without re-naming the
        # tier every time; attribution-by-nearest-name alone skips the page's point.
        page_is_plus = bool(re.search(r"397b|plus", rel, re.I) or
                            re.search(r"<title>[^<]*(397B|Plus)", raw, re.I))
        # The site spells the unit at least three ways. A gate that knows one spelling
        # reports clean on the other two: the first version of this check matched only
        # "tok/s" and sailed past a control that reintroduced the bug as
        # "2.1 tokens per second".
        for m in re.finditer(r"(?<![\d.])(\d+\.\d+)\s*(?:tok/s|tokens?[ /](?:per[ ])?sec(?:ond)?s?\b|tok/sec\b)", txt):
            before = txt[max(0, m.start() - 260): m.start()]
            names = TIER.findall(before)
            if names:
                if names[-1].lower() not in ("plus", "397b"):
                    continue                  # nearest tier is not Plus -- not its number
            elif not page_is_plus:
                continue                      # unattributed on a page not about Plus
            # A number carrying its own qualifier ("71.7 tok/s for a 4B model") belongs
            # to that model, however recently Plus was named in the prose before it.
            near = txt[max(0, m.start() - 46): m.start() + 46]
            if re.search(r"\b(4B|9B|26B|27B|35B)\b", near) or re.search(
                    r"\b(Nano|Lite|Quick|Core|Code|Vision)\b", near, re.I):
                continue
            if OTHER_SILICON.search(txt[max(0, m.start() - 160): m.start() + 80]):
                continue                      # a different machine, not a different claim
            if re.search(r"estimate|scaled|projected|approx", txt[max(0, m.start() - 200): m.start() + 120], re.I):
                continue                      # labelled as derived, not measured -- allowed to differ
            if re.search(r"Corrected \d{4}-\d{2}-\d{2}\b[^.]*\bsaid\b[^.]*$", txt[max(0, m.start() - 160): m.start()]):
                continue                      # a dated correction notice quoting the figure it replaced
            checked += 1
            if abs(float(m.group(1)) - want) > 0.005:
                bad.append(f"{rel}: Plus stated at {m.group(1)} tok/s, models.csv says {want}")
        # Bare figures in a table cell carry no unit -- the unit is in the column
        # header. Ten of the shipped 2.1s had this shape ("<td>Plus 397B (V9 paged,
        # K=20)</td><td>2.1</td>"), so a unit-anchored scan alone reports clean on the
        # single most common form of the defect.
        for row in re.finditer(r"<tr[^>]*>(.*?)</tr>", raw, re.S | re.I):
            body = row.group(1)
            if not re.search(r"Plus|397B", body, re.I):
                continue
            if re.search(r"\b(Nano|Lite|Quick|Core|Code|Vision)\b", body, re.I):
                continue          # a lineup row naming several tiers -- not attributable
            if re.search(r"estimate|scaled|projected|V10|V11", body, re.I):
                continue
            for cell in re.finditer(r"<t[dh][^>]*>\s*~?(\d+\.\d+)\s*(?:tok/s)?\s*</t[dh]>", body, re.I):
                got = float(cell.group(1))
                if got > 60 or abs(got - want) <= 0.005:
                    continue      # >60 cannot be a 397B decode rate; equal is fine
                if abs(got - want) > 0.005 and got < 60:
                    bad.append(f"{rel}: Plus table cell says {cell.group(1)}, models.csv says {want}")
                    checked += 1

    if scanned < 120:
        return [f"VACUITY: only {scanned} pages scanned; expected 120+"]
    if checked < 20:
        return [f"VACUITY: only {checked} Plus decode claims matched; the scan is likelier broken than the site"]
    return bad


#: A figure a later measurement replaced. Any page still stating it next to a speed unit is stale, whichever tier
#: the prose names (a lineup table can put it far from the name). Filled when models.csv takes a new measurement.
# 2026-12-22: taken down. The pages said 256-token runs; the record says 50 tokens or fewer, Quick's file
# names no app version, and Vision's file says 22.4. None may come back without a new measurement.
RETIRED_TOKS: dict[str, list[str]] = {"lite": ["53.4"], "quick": ["43.6"], "compact": ["20.7"], "vision38": ["17.2"]}

_SITE_TIER = {"nano": "nano", "lite": "lite", "quick": "quick", "core": "compact", "code": "compact",
              "compact": "compact", "vision": "vision38",
              # the model pages name the base model, not the tier
              "gemma 4": "quick", "qwen3.6": "compact", "qwen 3.6": "compact", "qwen3.5-4b": "nano",
              "qwen3.5-9b": "lite", "qwen3.8": "vision38", "qwen 3.8": "vision38", "26b-a4b": "quick"}
_RIVAL = re.compile(r"Ollama|LM Studio|llama\.cpp|Claude|ChatGPT|GPT-|Gemini|DeepSeek|Llama \d|Qwen ?2\.5|Mistral|"
                    r"Flash-MoE|Jan\b|Msty|cloud", re.I)


def _page_text(raw):
    import html as _h
    metas = " ".join(mm.group(1) for mm in re.finditer(r'<meta[^>]+content="([^"]*)"', raw, re.I))
    # JSON-LD stays: its FAQ answers are the text search engines and AI answers quote. Other scripts are code.
    raw = re.sub(r"(?si)<script(?![^>]*ld\+json)[^>]*>.*?</script>|<style.*?</style>", " ", raw)
    return _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw) + " " + metas))


def check_tier_decode_sitewide(root):
    """Every page stating Nano/Lite/Quick/Core/Vision 3.8 decode on an M1 Ultra must state models.csv's figure.

    Why (2026-10-14): the home-page table matched models.csv, so this gate was green, while 130-odd sentences on
    80-plus other pages restated those figures by hand. When a release re-measures a tier, a check of one table
    leaves every hand-copied sentence behind. Same rules as the Plus check: attribution by the NEAREST tier name,
    another Mac or a rival named between the name and the number is a different claim, "estimated"/"scaled" is
    derived, "~"/"about" allows 10%.
    """
    root = Path(root)
    mp = root / "seo" / "_data" / "models.csv"
    want = {r["tier_id"]: float(r["m1_ultra_toks"]) for r in csv.DictReader(mp.open())
            if (r.get("m1_ultra_toks") or "").strip()}
    # 11-04: "Quick(?! answer)": the page's own "Quick answer" label is not the Quick tier. A measured figure in a quick
    # answer (the 4-bit vs 8-bit page: Qwen3-8B at 79.0 tokens a second) was read as a Quick-tier claim.
    TIER = re.compile(r"\b(Nano|Lite|Quick(?! answer)|Core|Code|Compact|Vision|Plus|397B|Gemma 4|Qwen ?3\.6|Qwen3\.5-4B|"
                      r"Qwen3\.5-9B|Qwen ?3\.8|26B-A4B)\b")         # case-sensitive: "fenced-code" is not the Code tier
    OTHER_SILICON = re.compile(r"\bM[234]\b|\bM1 (Pro|Max)\b|\bA1[0-9]\b|iPhone|iPad", re.I)
    # "tokens a second" is the site's fourth spelling (the how-to model pages); a scan that misses it misses them
    UNIT = r"(?<![\d.])(\d+\.\d+)\s*(?:tok/s|tokens?[ /](?:per[ ])?sec(?:ond)?s?\b|tok/sec\b|tokens a second\b)"
    bad, scanned, checked = [], 0, 0
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root).as_posix()
        if "_seo_build" in rel or ".pre" in f.name:
            continue
        scanned += 1
        txt = _page_text(f.read_text(errors="replace"))
        for m in re.finditer(UNIT, txt):
            fig = m.group(1)
            dated = re.search(r"Corrected \d{4}-\d{2}-\d{2}\b[^.]*\bsaid\b[^.]*$", txt[max(0, m.start() - 160): m.start()])
            for tier, olds in RETIRED_TOKS.items():
                if fig in olds and not dated:
                    bad.append(f"{rel}: {fig} tok/s is the retired {tier} figure (models.csv now {want.get(tier)})")
            before = txt[max(0, m.start() - 260): m.start()]
            after = txt[m.end(): m.end() + 48]
            names = list(TIER.finditer(before))
            # the tier named right AFTER the figure ("~20.7 tok/s (Core)", "71.7 tok/s for a 4B model") is its owner
            # (a "Lite 9B: 53.4" that follows in a list is the NEXT item, so only a parenthesis or "for" binds)
            post = (re.match(r"\s*\((Nano|Lite|Quick|Core|Code|Compact|Vision|Plus)\b", after, re.I) or
                    re.match(r"[^.;]{0,6}?\bfor (?:the )?(Nano|Lite|Quick|Core|Code|Compact|Vision|Plus)\b", after, re.I) or
                    re.match(r"\s*(Nano|Lite|Quick|Core|Code|Compact|Vision|Plus)\b(?:\s+\d+B)?\s*[,;)]", after, re.I))
            size = re.match(r"[^.;]{0,16}?\bfor (?:a|the) (4B|9B|26B|27B)\b", after)
            if post:
                name, pre = post.group(1).lower(), before[-60:]
            elif size:
                name, pre = {"4B": "nano", "9B": "lite", "26B": "quick", "27B": "core"}[size.group(1)], before[-60:]
            elif names:
                last = names[-1]
                name, pre = re.sub(r"\\s+", " ", last.group(1).lower()), before[last.end():]
            else:
                continue                                  # unattributed: only RETIRED_TOKS speaks for it
            if name in ("plus", "397b"):
                continue                                  # check_plus_decode_sitewide owns Plus
            if name == "vision" and re.search(r"35B|3\.6", pre + after[:20]):
                continue                                  # the retired Vision 35B-A3B, a different model
            direct = re.match(r"[^.;]{0,6}?\bon (?:an |the |my |our )?(?:own )?M1 Ultra", after)
            if not direct and "M1 Ultra" not in txt[max(0, m.start() - 300): m.end() + 120]:
                continue                                  # not an M1 Ultra claim
            if not direct and OTHER_SILICON.search(pre + after[:24]):
                continue                                  # another machine between the name and the number
            if _RIVAL.search(pre):
                continue                                  # another product named between the name and the number
            if not direct and re.search(r"estimate|scaled|projected", txt[max(0, m.start() - 60): m.start()] + after[:40], re.I):
                continue                                  # a derived per-Mac figure, labelled as one
            if dated:
                continue
            if re.search(r"\b(two|later|other|both|several|three) (?:\w+ )?runs\b", txt[max(0, m.start() - 200): m.start()], re.I):
                continue                                  # a sentence reporting several runs; RETIRED_TOKS still reads it
            tid = _SITE_TIER.get(name)
            if not tid:
                continue
            if tid not in want:
                continue
            checked += 1
            approx = re.search(r"(~|about|roughly|around|≈)\s*$", txt[max(0, m.start() - 12): m.start()], re.I)
            tol = want[tid] * 0.10 if approx else 0.005
            if abs(float(fig) - want[tid]) > tol:
                bad.append(f"{rel}: {name.title()} stated at {fig} tok/s on an M1 Ultra, models.csv says {want[tid]}")
    if scanned < 120:
        return [f"VACUITY: only {scanned} pages scanned; expected 120+"]
    # 2026-12-22: was 50. Lite, Quick, Core and Vision no longer publish a speed, which removed their claims
    # (120 before, 49 after). The retired list above now fails any page that brings one back.
    if checked < 40:
        return [f"VACUITY: only {checked} tier decode claims matched; the scan is likelier broken than the site"]
    print(f"tier decode sitewide: {checked} M1 Ultra claims checked on {scanned} pages")
    return bad


def main(root_arg: str = ".") -> int:
    root = Path(root_arg)
    csv_path = root / "seo" / "_data" / "models.csv"
    if not csv_path.is_file():
        print(f"FAIL: {csv_path} not found — cannot compare anything.")
        return 1
    data = {r["tier_id"]: r for r in csv.DictReader(csv_path.open())}
    page = page_figures(root)

    print(f"tiers in models.csv: {len(data)} | tiers found on the page: {len(page)}")
    if len(page) < MIN_TIERS:
        print(f"\nFAIL: only {len(page)} tiers parsed from the page, expected >= {MIN_TIERS}.")
        print("      The scan is likelier broken than the page. Not reporting clean.")
        return 1

    fails, noted = [], []
    for tier, shown in page.items():
        want = (data.get(tier, {}).get("m1_ultra_toks") or "").strip()
        key = (tier, "toks")
        if tier not in data:
            fails.append(f"  {tier}: on the page but NOT A ROW in models.csv. This is a "
                         f"lookup miss, not a blank field — the two used to print the "
                         f"same word. Add the row, or map the page's name to its tier_id.")
            continue
        same = (shown or "") == want
        if same:
            if key in CONFLICTS:
                fails.append(
                    f"  {tier}: page and models.csv now AGREE at {want}, but {key} is "
                    f"still listed in CONFLICTS, which suppresses this comparison. A "
                    f"resolved conflict left in place is a check that can never fail "
                    f"again. Delete the entry.")
            continue
        if key in CONFLICTS:
            noted.append(f"  [known] {tier:<8} page={shown!s:<8} csv={want or '(blank)':<8} {CONFLICTS[key]}")
        else:
            fails.append(f"  {tier}: page says {shown!s}, models.csv says {want or '(blank)'} — "
                         f"undeclared divergence")
    for n in noted:
        print(n)
    if fails:
        print(f"\nFAIL ({len(fails)}):")
        for f in fails:
            print(f)
        print("\n  Either correct one side, or add an entry to CONFLICTS stating which "
              "sources disagree and why the page keeps its value.")
        return 1
    sitewide = check_plus_decode_sitewide(root)
    if sitewide:
        print(f"\nFAIL ({len(sitewide)}) — Plus decode disagrees with models.csv off the home page:")
        for f in sitewide[:25]:
            print(f"  {f}")
        if len(sitewide) > 25:
            print(f"  ... and {len(sitewide) - 25} more")
        return 1

    tiers = check_tier_decode_sitewide(root)
    if tiers:
        print(f"\nFAIL ({len(tiers)}) — a tier's M1 Ultra decode disagrees with models.csv off the home page:")
        for f in tiers[:40]:
            print(f"  {f}")
        if len(tiers) > 40:
            print(f"  ... and {len(tiers) - 40} more")
        return 1
    print("\nPASS — home-page figures match models.csv (or are declared conflicts), "
          "and every other page agrees on every tier's M1 Ultra decode.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
