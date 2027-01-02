"""The page lines the owner's order of 2 January 2027 changed, for tests that compare a page with an older copy."""
import json
import pathlib

_CHANGES = json.loads((pathlib.Path(__file__).parent / "fixtures/rivals_0102_changes.json").read_text())


def ordered(raw, path):
    """`raw` (an older copy of `path`) as it reads after the ordered change."""
    for old, new in _CHANGES.get(path, []):
        raw = raw.replace(old, new)
    return raw
