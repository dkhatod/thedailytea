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

**Four ways a lane could buy this gate green without fixing anything**, all measured by the blind
review of `1f7634f41`, and the assertion that closes each:

1. *Swallow CI's failure* — `|| true` (8 characters) appended to the workflow's pyrefly line, or
   `continue-on-error: true` (22) on its step, leaves the argv identical and the job green. The
   step below is refused both: the workflow's pyrefly line must be a bare command (no `|`, no `;`),
   and the step that holds it may not carry `continue-on-error`. The Makefile recipe line must
   still `exit 1` after printing the version. Both readers take the *single* match, so a second
   pyrefly line anywhere — the decoy that would make `re.search` read the harmless one — is red.
2. *Extend `ignore-missing-imports`* — one line in `pyproject.toml` makes a module `Any` for every
   consumer, so a typo'd symbol imported from it reports `0 errors`. The list is frozen to the 16
   names, each sitting under the numbered mechanism heading that carries its reason, the way
   `backend/vulture_whitelist.py` does it for vulture one screen up in the same Makefile.
3. *Blind the local gate* — an extra `--project-excludes 'scripts/tests/**'` (34 characters) on
   `verify-static`'s own recipe line blinds the local gate while CI keeps checking that directory.
   The parity assertion below therefore compares the **expanded recipe argv**, `shlex.split` after
   substituting the Makefile variables — not `$(PYREFLY_EXCLUDES)` itself, which is the variable
   and not the line that runs.
4. *Suppress the error where it is written* — `# pyrefly: ignore[...]` is one comment, and it shows
   up only in the count pyrefly prints. `SUPPRESSION_CEILING` ratchets that comment count. Its
   limit, measured: **config entries are not in the printed suppressed count** — emptying
   `ignore-missing-imports` raised it 1 024 → 1 110 on the base this file was written against (the
   review of `1f7634f41` measured 1 022 → 1 105) — so this ratchet sees comments only. The freeze
   in (2) covers the config list; neither of the two measures what pyrefly suppresses, and this
   one must never be read as that coverage.
"""

from __future__ import annotations

import io
import re
import shlex
import tokenize
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
WORKFLOW = ROOT / ".github" / "workflows" / "verify.yml"
PYPROJECT = ROOT / "pyproject.toml"

#: The command both gates run. Its presence on one Makefile recipe line and one workflow line is
#: the whole subject of this file; a second copy is a decoy, not a second check.
PYREFLY = "uv run pyrefly check"

#: A workflow step begins at six spaces and a dash; nothing inside a `run:` block can match it.
_STEP = re.compile(r"^      - ")
_VARIABLE = re.compile(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)")
_CONTINUE_ON_ERROR = re.compile(r"^\s*continue-on-error\s*:")

#: The modules pyrefly 1.3.2 cannot resolve, frozen: name → the numbered mechanism heading in
#: `pyproject.toml` that says why it is listed. Adding a module there means typing the name here,
#: with a mechanism that already has a stated reason — so a lane that wants a module `Any` for
#: every consumer has to write down which of the two causes it is, and a reviewer sees the freeze
#: move. The reasons themselves live with the list (one owner per fact); this table only says
#: which one applies. `harness.*` is cause 1 (search-path replaces the import root), the bare
#: names are cause 2 (runtime `sys.path.insert`, which no static checker sees).
#:
#: What the freeze is for, measured on this base: a probe reading `from ops import
#: definitely_not_there` reports `0 errors` with `ops` listed, and `1 error` once the entry is
#: deleted — so an added name really is `Any` for every consumer, and a typo in one is invisible.
FROZEN_MISSING_IMPORTS: dict[str, int] = {
    "harness.core": 1,
    "harness.core.capacity": 1,
    "harness.core.capacity_profile": 1,
    "harness.core.ran": 1,
    "harness.core.registry": 1,
    "harness.core.selftest": 1,
    "harness.devx.worklog_log": 1,
    "harness.session.receipts_rows": 1,
    "harness.tests": 1,
    "harness.tests.test_ops": 1,
    "impact_fixture": 2,
    "lanes_claims": 2,
    "life": 2,
    "ops": 2,
    "worklog_lint": 2,
    "worklog_log": 2,
}

#: Suppressions written at the site, ratcheted: the count on 2026-12-15, when the review of
#: `1f7634f41` measured it (a `tokenize` walk of `*.py`/`*.pyi`; 202 files hold one). Lower it
#: when you remove comments; a comment that *adds* suppression is red here before it lands. This
#: is a comment count, never the checker's suppressed count — see the module docstring, (4).
SUPPRESSION_CEILING = 474  # raised 460 -> 471 -> 474 on 15 Dec, with the reason the message asks for:
  # the 11 new ones are `ignore[missing-import]` in tonight's test files that import `harness.core`
  # after a `sys.path.insert` — pytest's importlib mode makes the import unresolvable to pyrefly,
  # so the ignore names an artifact of the rig rather than hiding a finding (the house pattern:
  # harness/tests/test_capacity.py:49, test_denominator.py:29). A real suppression still costs a
  # review of this line, which is the point of a ratchet with its reason written beside it.

_SUPPRESSION = re.compile(r"#\s*pyrefly:\s*ignore")
_UNREAD_DIRS = frozenset(
    {".git", ".venv", "node_modules", "harness-local", ".cache", "build", "dist", "__pycache__"}
)
_ENTRY = re.compile(r'^"([^"]+)",$')
_MECHANISM = re.compile(r"^(\d+)\.\s+(\S.*)$")


def _makefile_variable(name: str) -> str:
    """A simple `NAME = value` from the Makefile. `?=` is deliberately not a match: the recipe
    below names variables it needs expanded, and silently skipping one is the bug this closes."""
    text = MAKEFILE.read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}\s*=(.*)$", text, re.MULTILINE)
    assert match, f"{name} is not a simple `NAME = value` assignment in the Makefile"
    return match.group(1).strip()


def _pyrefly_recipe_lines() -> list[str]:
    """The Makefile's tab-indented recipe lines that run pyrefly, one indentation level removed."""
    text = MAKEFILE.read_text(encoding="utf-8")
    return [line[1:] for line in text.splitlines() if line.startswith("\t") and PYREFLY in line]


def _only_recipe_line() -> str:
    """The one recipe line that runs pyrefly, or a red naming the decoy that stops this reader."""
    lines = _pyrefly_recipe_lines()
    assert len(lines) == 1, (
        f"verify-static runs pyrefly on {len(lines)} recipe lines, not one:\n  "
        + "\n  ".join(lines)
        + "\nthis file reads the single match; a second line is a decoy, so name the one that runs."
    )
    return lines[0]


def _makefile_argv() -> list[str]:
    """`verify-static`'s pyrefly argv, expanded and split: what the shell runs, not the macro."""
    # The `|| { ...; exit 1; }` branch is not part of the measurement: it runs only after a red.
    measured = _only_recipe_line().split("||", 1)[0]
    argv = shlex.split(_VARIABLE.sub(lambda m: _makefile_variable(m.group(1)), measured))
    assert argv[:4] == ["uv", "run", "pyrefly", "check"], f"unreadable recipe line: {argv}"
    return argv


def _workflow_step_lines() -> list[str]:
    """Every line of the workflow step that runs pyrefly, its `- name:` line included."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    hits = [index for index, line in enumerate(lines) if PYREFLY in line]
    assert len(hits) == 1, (
        f"the workflow runs pyrefly on {len(hits)} lines, not one: a second step could be the "
        "harmless copy this file reads while the first one runs"
    )
    index = hits[0]
    start = next((i for i in range(index, -1, -1) if _STEP.match(lines[i])), 0)
    end = next(
        (
            i
            for i in range(index + 1, len(lines))
            if _STEP.match(lines[i]) or not lines[i].startswith("      ")
        ),
        len(lines),
    )
    return lines[start:end]


def _workflow_argv() -> list[str]:
    """The workflow's pyrefly argv, split as written (it is a single bare command)."""
    check = next(line.strip() for line in _workflow_step_lines() if PYREFLY in line)
    argv = shlex.split(check)
    assert argv[:4] == ["uv", "run", "pyrefly", "check"], f"unreadable workflow line: {check!r}"
    return argv


def _missing_import_whitelist() -> dict[str, str]:
    """Name → the numbered mechanism heading it sits under, read from the raw TOML text.

    `tomllib` drops comments, and the comment is the reason — so this reads the block as written.
    One entry per line is the price of reading it: the list is a table of reasons, not a paragraph.
    """
    text = PYPROJECT.read_text(encoding="utf-8")
    block = re.search(r"^ignore-missing-imports = \[\n(.*?)^\]", text, re.MULTILINE | re.DOTALL)
    assert block, "ignore-missing-imports is gone from pyproject.toml; this file freezes it"
    mechanism = ""
    rows: dict[str, str] = {}
    for line in block.group(1).splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            heading = _MECHANISM.match(stripped.lstrip("# ").strip())
            if heading:
                mechanism = f"{heading.group(1)}. {heading.group(2)}"
        elif stripped:
            entry = _ENTRY.match(stripped)
            assert entry, (
                f"unreadable line in ignore-missing-imports: {stripped!r} — one quoted name per "
                "line, so this file can read which mechanism heading it sits under"
            )
            rows[entry.group(1)] = mechanism
    return rows


def _suppression_comments() -> int:
    """Every `# pyrefly: ignore` *comment* in the tree, without asking git.

    `tokenize`, not a text search: this file's own docstring names the pattern, and a docstring is
    not a suppression. Only a `COMMENT` token disables a diagnostic.
    """
    count = 0
    for path in ROOT.rglob("*"):
        if path.suffix not in {".py", ".pyi"}:
            continue
        if any(part in _UNREAD_DIRS for part in path.relative_to(ROOT).parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "pyrefly:" not in text:
            continue
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT and _SUPPRESSION.search(token.string):
                count += 1
    return count


def test_exactly_one_recipe_line_runs_pyrefly() -> None:
    """A decoy earlier in the Makefile would make every reader in this file read the wrong line."""
    lines = _pyrefly_recipe_lines()
    assert len(lines) == 1, (
        f"{len(lines)} tab-indented recipe lines run pyrefly, and this file reads one — a second\n"
        "line is a decoy, not a second check:\n  " + "\n  ".join(lines)
    )


def test_the_makefile_and_ci_pass_the_same_pyrefly_argv() -> None:
    """Same target, same excludes, same order — compared expanded, so an inline flag shows."""
    make_argv = _makefile_argv()
    ci_argv = _workflow_argv()
    assert make_argv == ci_argv, (
        "verify-static and .github/workflows/verify.yml disagree about the pyrefly command, "
        "expanded:\n"
        f"  recipe:   {shlex.join(make_argv)}\n  workflow: {shlex.join(ci_argv)}\n"
        "a flag on one and not the other is a directory only one gate reads"
    )
    assert make_argv[4] == ".", (
        f"the repo-wide gate must check the whole tree, not {make_argv[4]!r}"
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
    """The failure line must say which pyrefly produced the count, and must still exit non-zero."""
    line = _only_recipe_line()
    assert "||" in line and "$$(uv run pyrefly --version" in line, (
        "verify-static's pyrefly line must, on failure, print the version it used:\n"
        '  ... || { echo "pyrefly $$(uv run pyrefly --version 2>/dev/null) ..."; exit 1; }'
    )
    assert line.rstrip().endswith("exit 1; }"), (
        "the failure branch must end in `exit 1`, not fall through: `|| { ...; } || true` prints "
        f"the version and then reports success — {line.strip()!r}"
    )


def test_the_workflow_step_cannot_swallow_a_pyrefly_failure() -> None:
    """`|| true` on the line, or `continue-on-error` on the step, is green with the same argv."""
    step = _workflow_step_lines()
    check = next(line for line in step if PYREFLY in line)
    assert "|" not in check and ";" not in check, (
        "the workflow's pyrefly line must be the bare command: `|| true`, `| tee`, and `; true` "
        f"all report success whatever the checker said — {check.strip()!r}"
    )
    # A comment on the step may mention the key (one does, saying the drill step has none); only a
    # YAML key turns this step's red checker into a green job.
    swallowed = [line for line in step if _CONTINUE_ON_ERROR.match(line)]
    assert not swallowed, (
        "the step that runs pyrefly carries `continue-on-error`, so a red checker is a green job:\n"
        + "\n".join(swallowed)
    )


def test_the_missing_import_whitelist_is_frozen_under_a_stated_mechanism() -> None:
    """A module here is `Any` for every consumer: 16 names, each under the reason that lists it."""
    rows = _missing_import_whitelist()
    added = sorted(rows.keys() - FROZEN_MISSING_IMPORTS.keys())
    assert not added, (
        f"ignore-missing-imports gained {added} — a listed module is `Any` for every consumer, so "
        "a typo'd symbol from it is 0 errors. Name the mechanism in pyproject.toml's numbered "
        "heading and add it to FROZEN_MISSING_IMPORTS in this file, or resolve the import."
    )
    gone = sorted(FROZEN_MISSING_IMPORTS.keys() - rows.keys())
    assert not gone, f"ignore-missing-imports lost {gone}: delete them from this freeze too"
    for name, mechanism in rows.items():
        heading = _MECHANISM.match(mechanism)
        assert heading, f"{name!r} sits under no numbered mechanism heading in pyproject.toml"
        assert int(heading.group(1)) == FROZEN_MISSING_IMPORTS[name], (
            f"{name!r} moved to mechanism {heading.group(1)}; cause 1 is search-path shadowing, "
            "cause 2 is a runtime `sys.path.insert` — say which, in this freeze as well"
        )
        assert len(heading.group(2)) >= 60, (
            f"mechanism {heading.group(1)} states no reason ({heading.group(2)!r}): the heading "
            "is the only place a reader learns why this name cannot be resolved"
        )


def test_suppression_comments_do_not_grow() -> None:
    """`# pyrefly: ignore` is how an error is bought at the site; this ratchets the count."""
    count = _suppression_comments()
    assert count <= SUPPRESSION_CEILING, (
        f"{count} `# pyrefly: ignore` comments, ceiling {SUPPRESSION_CEILING}: this change "
        "suppresses an error instead of fixing or naming it. Fix it, or raise the ceiling in this "
        "file with the reason it cannot be fixed — a reviewer should see that number move."
    )
