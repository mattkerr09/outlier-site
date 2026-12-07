"""The expired founding offer stays out of the Pages artifact."""
import json
import os
from pathlib import Path
import re
import shlex


ROOT = Path(__file__).resolve().parent.parent
OLD_CODES = (b"FOUNDINGOUTLIER", b"FOUNDINGBUNDLE")


def test_public_offer_file_is_gone():
    offer = ROOT / "data/founding_offer.json"
    assert not offer.exists() and not offer.is_symlink()


def test_private_offer_keeps_its_end_date():
    offer = ROOT / "scripts/data/founding_offer.json"
    assert offer.is_file(), f"missing {offer.relative_to(ROOT)}"
    assert json.loads(offer.read_text(encoding="utf-8"))["ends"] == "2026-12-03T07:59:00Z"


def test_pages_files_do_not_contain_expired_codes():
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    command, = re.findall(r"^[ \t]*(rsync[ \t]+.*)$", workflow.replace("\\\n", " "), re.M)
    args = shlex.split(command, comments=True)
    excludes = [args[i + 1] for i, arg in enumerate(args) if arg == "--exclude"]
    excludes += [arg.split("=", 1)[1] for arg in args if arg.startswith("--exclude=")]
    assert excludes, "no rsync excludes found in pages.yml"

    def excluded(path, *, directory):
        for pattern in excludes:
            if pattern.endswith("/") and not directory:
                continue
            # A leading slash anchors an rsync pattern at the root.
            candidate = Path("/") / path if pattern.startswith("/") else path
            if candidate.match(pattern.rstrip("/")):
                return True
        return False

    leaks = []
    for directory, subdirs, files in os.walk(ROOT):
        parent = Path(directory).relative_to(ROOT)
        subdirs[:] = [name for name in subdirs if not excluded(parent / name, directory=True)]
        for name in files:
            relative = parent / name
            path = ROOT / relative
            if excluded(relative, directory=False) or path.is_symlink() or not path.is_file():
                continue
            content = path.read_bytes()
            if any(code in content for code in OLD_CODES):
                leaks.append(relative.as_posix())
    assert not leaks, f"expired code in Pages files: {', '.join(sorted(leaks))}"
