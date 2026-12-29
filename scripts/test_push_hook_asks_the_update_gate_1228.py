"""A push to next asks the update-file gate about updates/latest.json. A no, or no tool, means no push."""
import os
from pathlib import Path
import subprocess

import pytest

HOOK = Path(__file__).resolve().parent / "githooks/pre-push"
PYTHON = "/Library/Developer/CommandLineTools/usr/bin/python3"
pytestmark = pytest.mark.skipif(not os.path.exists(PYTHON), reason="the hook runs on the Mac that pushes")


@pytest.mark.parametrize("answer, words, code", [("yes", 0, 0), ("no", 0, 1), (None, 0, 1), ("yes", 1, 1), ("yes", None, 1)])
def test_a_push_to_next_needs_the_gates_yes(tmp_path, answer, words, code):
    repo, home = tmp_path / "site", tmp_path / "home"
    (repo / "scripts").mkdir(parents=True)
    (repo / "updates").mkdir()
    home.mkdir()
    (repo / "updates/latest.json").write_text("{}")
    for name in ("claim_freshness_gate.py", "faq_schema_visible_gate.py"):
        (repo / "scripts" / name).write_text("")
    if answer:
        (home / "ops/bin").mkdir(parents=True)
        (home / "ops/bin/feed-gate.py").write_text(
            "import pathlib, sys\nassert sys.argv[1:] == ['passed', 'outlier', '--feed', 'updates/latest.json']\n"
            f"assert pathlib.Path(sys.argv[4]).read_text() == '{{}}'\nsys.exit({answer == 'no'})\n")

    if answer and words is not None:     # the selling-words check: red, or missing, means no push
        (home / "ops/bin/ceo").mkdir()
        (home / "ops/bin/ceo/selling-pages.py").write_text(
            f"import sys\nassert sys.argv[1:] == ['--before', 'outlier.host', '.']\nsys.exit({words})\n")

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.test", *args],
                              check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    git("add", "scripts", "updates")
    git("commit", "-q", "-m", "x")
    (repo / "updates/latest.json").write_text("not committed")   # the hook judges the commit, not the folder
    line = f"refs/heads/work {git('rev-parse', 'HEAD')} refs/heads/next {'1' * 40}\n"
    done = subprocess.run(["sh", str(HOOK)], input=line, cwd=repo, env={**os.environ, "HOME": str(home), "TMPDIR": str(tmp_path)},
                          capture_output=True, text=True)
    assert done.returncode == code, done.stderr
    assert (code == 0) or "not pushed" in done.stderr
