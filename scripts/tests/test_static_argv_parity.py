"""`verify-static` and the CI step that mirrors it are one measurement, and this asserts it.

**Why this file exists.** On 15 Dec the same tree printed `60 errors` on a laptop and `57` in CI,
both from a line reading `uv run pyrefly check .`, and no log carried the checker's version — so
"the tree got worse" and "the checker changed" read identically, and a lane spent its start on the
question. Neither copy of the invocation could answer it: the Makefile holds `PYREFLY_EXCLUDES`
and `.github/workflows/verify.yml` holds a second, hand-kept copy (pyrefly 1.3 ignores
`project-excludes` in `pyproject.toml`, facebook/pyrefly#1389, so the list cannot live in one
config), and the specifier was a range (`>=1.3,<2`), which lets a lock refresh move the checker
with no code diff to read.

Three facts make the question mechanical instead of remembered, and each one is a way this gate
could look right and lie:

1. **The two argvs agree** — same target, same excludes, same order: a divergence means CI is
   checking a different tree than the one `make verify-fast` checks, which is how three files once
   drifted over the size budget while every pull request was green.
2. **The checker is pinned to an exact version** — a range means the count can move without a
   commit; the art is `fonttools`' argument one screen up in `pyproject.toml`.
3. **A red gate prints the version it used** — the failure line must name the measurement, so the
   next reader of a red gate does not have to ask which binary produced it.

The third assertion reads the recipe, not the run: `make -n verify-static` is not a preview of this
gate (the briefs' rule), so the guard is asserted where it is written.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
WORKFLOW = ROOT / ".github" / "workflows" / "verify.yml"
PYPROJECT = ROOT / "pyproject.toml"

_EXCLUDE = re.compile(r"--project-excludes\s+'([^']+)'")


def _makefile_pyrefly_argv() -> tuple[str, list[str]]:
    """The target and excludes `verify-static`'s repo-wide branch passes to pyrefly."""
    text = MAKEFILE.read_text(encoding="utf-8")
    excludes_line = re.search(r"^PYREFLY_EXCLUDES\s*=(.*)$", text, re.MULTILINE)
    assert excludes_line, "PYREFLY_EXCLUDES is gone from the Makefile; this test reads it"
    excludes = _EXCLUDE.findall(excludes_line.group(1))
    check = re.search(r"^\tuv run pyrefly check (\S+)[^\n]*?(?:\|\||$)", text, re.MULTILINE)
    assert check, "verify-static no longer runs `uv run pyrefly check <target>`; update this test"
    return check.group(1), excludes


def _workflow_pyrefly_argv() -> tuple[str, list[str]]:
    """The target and excludes the backend job's step passes to pyrefly."""
    text = WORKFLOW.read_text(encoding="utf-8")
    # The step's argv, as written: `uv run pyrefly check . --project-excludes '...' ...`
    check = re.search(r"^\s*uv run pyrefly check (\S+)([^\n]*)$", text, re.MULTILINE)
    assert check, "the workflow no longer runs `uv run pyrefly check`; update this test"
    return check.group(1), _EXCLUDE.findall(check.group(2))


def test_the_makefile_and_ci_pass_the_same_pyrefly_argv() -> None:
    """Same target, same excludes: otherwise the two gates measure different trees."""
    make_target, make_excludes = _makefile_pyrefly_argv()
    ci_target, ci_excludes = _workflow_pyrefly_argv()
    assert make_target == ci_target == "."
    assert make_excludes == ci_excludes, (
        "the Makefile and .github/workflows/verify.yml disagree about which files pyrefly skips:\n"
        f"  Makefile: {make_excludes}\n  workflow: {ci_excludes}"
    )


def test_the_checker_is_pinned_to_an_exact_version() -> None:
    """A range lets a lock refresh move the checker, and the error count with it, silently."""
    dev = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["dependency-groups"]["dev"]
    specifiers = [dep for dep in dev if dep.startswith("pyrefly")]
    assert len(specifiers) == 1, f"expected one pyrefly requirement, found {specifiers}"
    assert re.fullmatch(r"pyrefly==\d+\.\d+\.\d+", specifiers[0]), (
        f"{specifiers[0]!r} is a range: pin it (`pyrefly==x.y.z`) so a count that moves without a "
        "commit is impossible, then `uv lock` (the lock already holds the resolved version)"
    )


def test_a_red_gate_names_the_version_it_measured_with() -> None:
    """The failure line must say which pyrefly produced the count."""
    text = MAKEFILE.read_text(encoding="utf-8")
    check = re.search(r"^\tuv run pyrefly check [^\n]*$", text, re.MULTILINE)
    assert check, "verify-static no longer runs pyrefly; update this test"
    line = check.group(0)
    assert "||" in line and "pyrefly $$(uv run pyrefly --version" in line, (
        "verify-static's pyrefly line must, on failure, print the version it used:\n"
        "  ... || { echo \"pyrefly $$(uv run pyrefly --version 2>/dev/null) ...\"; exit 1; }"
    )
