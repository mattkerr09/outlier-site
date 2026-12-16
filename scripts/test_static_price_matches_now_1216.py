"""Intentionally wall-clock dependent. A site with stale static HTML cannot ship."""
from pathlib import Path
import subprocess
import sys


def test_static_price_matches_now():
    result = subprocess.run([sys.executable, "scripts/apply_offer.py", "--check"],
                            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr + "\nRun python3 scripts/apply_offer.py --write"
