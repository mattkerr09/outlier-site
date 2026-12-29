"""No site test may start Chromium in single-process mode unless a plain start failed first.

--single-process is Chromium's unsupported mode. On the dev Mac it died with EXC_BREAKPOINT and put a crash box on the
screen (chrome-headless-shell, 2026-12-17). The flag stays only as the fallback for a runner whose restrictions stop a
plain start from producing any output at all.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FLAG = "--single" + "-process"  # built in two parts so this file never matches its own scan
FALLBACK_GUARDS = ("except Exception", "returncode != 0", "except pw.Error")


def plain_first(source):
    """True when the file has no flag, or exactly one use that sits behind a failed plain start."""
    count = source.count(FLAG)
    if count == 0:
        return True
    if count != 1:
        return False
    before = source[:source.index(FLAG)]
    note = before.rfind("A plain start first")
    return note >= 0 and any(guard in before[note:] for guard in FALLBACK_GUARDS)


def test_every_site_test_starts_chromium_plainly():
    bad = [p.name for p in sorted(ROOT.glob("*.py"))
           if p != Path(__file__).resolve() and not plain_first(p.read_text(encoding="utf-8"))]
    assert not bad, bad


def test_the_guard_fails_on_a_first_launch_in_single_process_mode():
    # Controls: the old shape (flag in the first launch) and a second use must both be refused.
    old_playwright = f'b = driver.chromium.launch(executable_path=chrome, args=["{FLAG}", "--disable-gpu"])\n'
    old_subprocess = f"subprocess.run([chrome, '--headless', '{FLAG}', '--dump-dom'])\n"
    assert not plain_first(old_playwright)
    assert not plain_first(old_subprocess)
    # A comment that only names the flag must not count as a plain-first launch either.
    assert not plain_first(f"# A plain start first.\nrun(['{FLAG}'])\n")
    good = (f"# A plain start first.\ntry:\n    b = launch()\nexcept Exception:\n    b = launch(args=['{FLAG}'])\n")
    assert plain_first(good)
    assert not plain_first(good + good)
