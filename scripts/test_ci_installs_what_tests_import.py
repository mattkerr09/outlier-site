"""Keep the Page tests pip install in sync with the tests' static imports."""

import ast
from pathlib import Path
import re
import shlex
import sys


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIRS = (ROOT / "scripts", ROOT / "_seo_build" / "scripts")
PIP_NAMES = {
    "bs4": "beautifulsoup4",
    "jinja2": "jinja2",
    "markupsafe": "MarkupSafe",
    "pytest": "pytest",
    "yaml": "PyYAML",
}


def third_party_imports():
    """Find imports, including function-local imports, without loading any modules."""
    pending = sorted(SCRIPT_DIRS[0].glob("test_*.py"))
    seen = set()
    imports = {}
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                module = name.split(".", 1)[0]
                if module in sys.stdlib_module_names:
                    continue
                local = [folder / f"{module}.py" for folder in SCRIPT_DIRS]
                sources = [source for source in local if source.is_file()]
                if sources:
                    pending.extend(sources)
                else:
                    imports.setdefault(module, set()).add(path.relative_to(ROOT).as_posix())
    return imports


def page_test_installs():
    workflow = (ROOT / ".github/workflows/gates.yml").read_text(encoding="utf-8")
    step = re.search(r"(?m)^( +)- name: Page tests \(scripts/test_\*\.py\)\s*$", workflow)
    assert step, "Page tests step is missing from gates.yml"
    indent = len(step[1])
    body = []
    for line in workflow[step.end():].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    run = re.search(r"(?m)^( +)run: \|[-+]?\n((?:^\1 +[^\n]+\n?)*)", "\n".join(body))
    assert run, "Page tests step must have a literal run block in gates.yml"

    installed = set()
    for line in run[2].replace("\\\n", " ").splitlines():
        command = re.match(r"\s*(?:python3? -m pip|pip3?) install\s+(.+)", line)
        if not command:
            continue
        for arg in shlex.split(command[1], comments=True):
            if arg in {"-q", "--quiet", "--no-deps", "--upgrade"}:
                continue
            requirement = re.fullmatch(r"([\w.-]+)(?:==[\w.*+!-]+)?", arg)
            assert requirement, f"Unsupported argument in Page tests pip install: {arg!r}"
            installed.add(re.sub(r"[-_.]+", "-", requirement[1]).lower())
    return installed


def test_ci_installs_what_tests_import():
    imports = third_party_imports()
    installed = page_test_installs()
    problems = []
    for module, sources in sorted(imports.items()):
        locations = ", ".join(sorted(sources))
        if module not in PIP_NAMES:
            problems.append(f"Unknown import {module}: add its pip name to PIP_NAMES ({locations})")
        elif PIP_NAMES[module].lower() not in installed:
            problems.append(f"Missing pip install for {PIP_NAMES[module]} ({locations})")
    assert not problems, "Page tests dependencies in .github/workflows/gates.yml:\n" + "\n".join(problems)
