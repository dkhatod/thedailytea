"""`verify-static` and the CI step that mirrors it are one measurement, and this asserts it.

**Why this file exists.** On 15 Dec the same tree printed `60 errors` on a laptop and `57` in CI,
both from a line reading `uv run pyrefly check .`, and no log carried the checker's version — so
"the tree got worse" and "the checker changed" read identically, and a lane spent its start on the
question. Neither copy could answer it: the Makefile holds `PYREFLY_EXCLUDES`, and the workflow
used to hold a second, hand-kept copy of the command (pyrefly 1.3 ignores `project-excludes` in
`pyproject.toml`, facebook/pyrefly#1389). `.github/workflows/verify.yml` now calls the floor verb
(`make land-check`) instead of spelling the command, so the Makefile is the one owner; the
specifier used to be a range (`>=1.3,<2`), which lets a lock refresh move the checker with no code
diff to read.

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

1. *Swallow CI's failure* — `|| true` (8 characters) appended to the workflow's floor line, or
   `continue-on-error: true` (22) on its step, leaves the verb identical and the job green. The
   step below is refused both: the floor line must be a bare command (no `|`, no `;`), and the
   step that holds it may not carry `continue-on-error`. The Makefile recipe line must still
   `exit 1` after printing the version. Both readers take the *single* match, so a second pyrefly
   line anywhere — the decoy that would make `re.search` read the harmless one — is red.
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
   up only in the count pyrefly prints. This file ratchets those comments **by kind**, because one
   number over all of them measured the wrong thing: a ceiling of 477 fired three times on the
   house pattern in one evening — every new test file that imports `harness.core` after a
   `sys.path.insert` needs `ignore[missing-import]`, and that is a fact about the rig, not a
   finding someone hid. So the rule is: **an import ignore the rig forces is free; silencing a
   real finding is not.** The house pattern is `ignore[missing-import]` under `scripts/` or
   `harness/` (code that runs by path, so pyrefly cannot resolve the import): it is counted,
   and its count is asserted non-zero so a walk that stops seeing the tree is red, but it is
   never refused. Every other kind — a narrowed type, a silenced attribute, a bare
   ignore — needs a row with a reason in `scripts/tests/pyrefly_suppressions.toml`, so adding one
   is a visible edit a reviewer reads, and removing the finding means deleting the row.
   `# type: ignore[...]` is honoured by pyrefly too, so it is classified by the same rules, scoped
   to `scripts/`, `harness/` and `evidence/` (`suppression_ratchet._TYPE_IGNORE_DIRS`): the walk
   also reads 63 of them across 30 files there, and the 380 legacy backend ones are frozen by
   count (`FROZEN_OUT_OF_SCOPE_TYPE_IGNORES`, measured over the complement of `_TYPE_IGNORE_DIRS`:
   `backend/` 380, `frontend/` 0, `plugins/` 0, loose root files `.` 0 today; gitignored
   top-level scratch trees are out of scope by git's own list) rather than demanded as rows — a
   new ignore in an existing tree reds the count, a new top-level tree is a new key and reds too,
   and a removed one lowers the constant in the same commit. The walker lives in
   `scripts/tests/suppression_ratchet.py` since the rule outgrew this file's 700-line budget.
   Its limit, measured: **config entries are not in the printed suppressed count** — emptying
   `ignore-missing-imports` raised it 1 024 → 1 110 on the base this file was written against (the
   review of `1f7634f41` measured 1 022 → 1 105) — so this ratchet sees comments only. The freeze
   in (2) covers the config list; neither of the two measures what pyrefly suppresses, and this
   one must never be read as that coverage.
"""

from __future__ import annotations

import re
import shlex
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the shared walker, not a package

import reader_floor  # pyrefly: ignore[missing-import]
import suppression_ratchet  # pyrefly: ignore[missing-import]

FLOOR_SUPPRESSIONS = suppression_ratchet.FLOOR_SUPPRESSIONS
Suppression = suppression_ratchet.Suppression
_suppressions = suppression_ratchet.suppressions
_suppression_registry = suppression_ratchet.suppression_registry
_suppression_refusals = suppression_ratchet.suppression_refusals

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
    "harness.core.selftest_page": 1,
    "harness.devx.worklog_log": 1,
    "harness.scenarios": 1,
    "harness.scenarios.cases": 1,
    "harness.scenarios.cases_docs": 1,
    "harness.scenarios.cases_impact": 1,
    "harness.scenarios.cases_spawn": 1,
    "harness.scenarios.labels": 1,
    "harness.scenarios.observe": 1,
    "harness.session.receipts_rows": 1,
    "harness.tests": 1,
    "harness.tests.scrub_support": 1,
    "harness.tests.test_ops": 1,
    "harness.tests.test_primitive_duplication": 1,
    "explain_provenance": 2,
    "impact_fixture": 2,
    "lanes_claims": 2,
    "life": 2,
    "memguard_support": 2,
    "ops": 2,
    "reader_floor": 2,
    "reachable_edges": 2,
    "reachable_graph": 2,
    "selector_fixture": 2,
    "tip_audit": 2,
    "worklog_lint": 2,
    "worklog_log": 2,
}

#: **What this ratchet now means, in one line: an import ignore the rig forces is free, and a
#: silenced finding is not.** A `# pyrefly: ignore[kind]` comment is classified by its kind, so
#: the number that moved three times in one December evening for a reason no reviewer should read
#: is gone. `ignore[missing-import]` under `scripts/` or `harness/` is the house pattern (those
#: trees run by path, so pyrefly cannot resolve the import, and the ignore names the rig: see
#: harness/tests/test_capacity.py:49); it is counted — the test asserts the count is non-zero, so
#: a walk that silently stops seeing the tree is red — and it is never refused.
#: Everything else must carry a reason in the sibling `pyrefly_suppressions.toml`, exactly as
#: `backend/vulture_whitelist.py` carries one per mechanism — and unlike a ceiling, the table says
#: *which* silence was bought and why, so a reviewer reads an argument instead of a delta.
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


def _floor_step_lines() -> list[str]:
    """Every line of the workflow step that calls the floor verb, its `- name:` line included."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    hits = [i for i, line in enumerate(lines) if re.match(r"^\s*run: make land-check\b", line)]
    assert len(hits) == 1, f"the workflow calls the floor verb on {len(hits)} lines, not one"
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


def test_exactly_one_recipe_line_runs_pyrefly() -> None:
    """A decoy earlier in the Makefile would make every reader in this file read the wrong line."""
    lines = _pyrefly_recipe_lines()
    assert len(lines) == 1, (
        f"{len(lines)} tab-indented recipe lines run pyrefly, and this file reads one — a second\n"
        "line is a decoy, not a second check:\n  " + "\n  ".join(lines)
    )


def test_ci_calls_the_floor_verb_instead_of_respelling_the_pyrefly_argv() -> None:
    """One pyrefly argv in the tree: CI calls `make land-check`, the floor runs verify-changed."""
    assert PYREFLY not in WORKFLOW.read_text(encoding="utf-8"), (
        "verify.yml spells the pyrefly command a second time: the floor (`make land-check` -> "
        "verify-changed -> verify-static-changed -> SCOPED_STATIC) is the one owner"
    )
    step = _floor_step_lines()
    assert any("make land-check BASE=" in line for line in step), step
    make_argv = _makefile_argv()
    assert make_argv[4] == ".", f"the repo-wide gate checks the whole tree, not {make_argv[4]!r}"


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


def test_the_workflow_floor_step_cannot_swallow_a_failure() -> None:
    """`|| true` on the line, or `continue-on-error` on the step, is green with the same verb."""
    step = _floor_step_lines()
    check = next(line for line in step if re.match(r"^\s*run: make land-check\b", line))
    assert "|" not in check and ";" not in check, (
        f"the floor line must be the bare command — {check.strip()!r}"
    )
    # A comment on the step may mention the key (one does, saying the drill step has none); only a
    # YAML key turns a red floor into a green job.
    swallowed = [line for line in step if _CONTINUE_ON_ERROR.match(line)]
    assert not swallowed, (
        "the step that runs the floor carries `continue-on-error`, so a red floor is a green job:\n"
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


def test_a_suppression_is_the_house_pattern_or_carries_a_reason() -> None:
    """The house pattern is free; every other kind needs a stated reason, and none is a budget."""
    rows = _suppressions()
    house = sum(row.house_pattern for row in rows)
    assert house, (
        "no house-pattern `# pyrefly: ignore[missing-import]` was found under scripts/ or "
        "harness/: the walk or the classification is wrong, not the tree"
    )
    # A floor on what the walk *sees*, not a budget for what it allows: 466 house-pattern comments
    # on the base of this rule. An anchored `_SUPPRESSION` (a natural first guess: the directive
    # often shares its comment with a `noqa` pragma, 300 sites) drops 63 % of them and would still
    # have passed every refusal below, because the refusal only reads the kinds it does see.
    assert len(rows) >= 400, (
        f"the walk found {len(rows)} suppression comments and the base of this rule has 466 house "
        "pattern alone: `_SUPPRESSION` or the directory walk stopped seeing the tree, which is "
        "invisible to the refusals below — fix the reader, not this number"
    )
    refusals = _suppression_refusals(rows, _suppression_registry())
    assert not refusals, "\n".join(refusals)


def test_an_import_ignore_the_rig_forces_is_free(tmp_path: Path) -> None:
    """A new test file that imports `harness.core` after a `sys.path.insert` costs a comment."""
    module = tmp_path / "scripts" / "tests" / "test_new_house_pattern.py"
    module.parent.mkdir(parents=True)
    module.write_text(
        "import sys\n\nsys.path.insert(0, str(__import__('pathlib').Path(__file__).parents[3]))\n\n"
        "from harness.core import capacity  # pyrefly: ignore[missing-import]\n",
        encoding="utf-8",
    )
    rows = _suppressions(tmp_path)
    assert [row.kind for row in rows] == ["missing-import"], rows
    assert not _suppression_refusals(rows, {}), (
        "the house pattern was refused: this is the firing that made a lane raise the ceiling "
        "three times in one evening"
    )


def test_a_silenced_finding_in_a_new_file_is_red(tmp_path: Path) -> None:
    """The other direction, on the same walk: the rig's exemption is not a kind-wide one."""
    module = tmp_path / "scripts" / "tests" / "test_new_silence.py"
    module.parent.mkdir(parents=True)
    module.write_text("value = 1  # pyrefly: ignore[bad-argument-type]\n", encoding="utf-8")
    refusals = _suppression_refusals(_suppressions(tmp_path), {})
    assert refusals and "test_new_silence.py" in refusals[0], (
        "a suppression of a real finding in a file the registry never saw must be refused: it is "
        f"the class this ratchet watches — {refusals}"
    )


def test_the_registry_refuses_a_mismatch_and_a_row_left_behind(tmp_path: Path) -> None:
    """Both refusal branches on fixtures: a stated count is exact, and a stale row is red too."""
    module = tmp_path / "scripts" / "held.py"
    module.parent.mkdir(parents=True)
    module.write_text("value = 1  # pyrefly: ignore[bad-argument-type]\n", encoding="utf-8")
    reason = "a reason long enough to pass the registry reader's own floor of sixty chars"
    headroom = _suppression_refusals(
        _suppressions(tmp_path), {("scripts/held.py", "pyrefly", "bad-argument-type"): (2, reason)}
    )
    assert len(headroom) == 1 and "states 2" in headroom[0], (
        "a registry count above the site's suppressions was accepted as headroom: the table is "
        f"an exact count, not a ceiling — {headroom}"
    )
    empty = tmp_path / "empty"
    empty.mkdir()
    stale = _suppression_refusals(
        _suppressions(empty), {("scripts/gone.py", "pyrefly", "(bare)"): (1, reason)}
    )
    assert (
        len(stale) == 1 and "gone.py" in stale[0] and "no such suppression is left" in stale[0]
    ), (
        "a registry row with no suppression left was accepted: the table can then hold a reason "
        f"for a finding that is gone — {stale}"
    )


def test_the_house_pattern_is_not_a_kind_wide_exemption(tmp_path: Path) -> None:
    """`missing-import` in product code is a broken import, not the rig: it needs a reason."""
    module = tmp_path / "backend" / "app" / "broken.py"
    module.parent.mkdir(parents=True)
    module.write_text("from harnex.core import capacity  # pyrefly: ignore[missing-import]\n")
    assert _suppression_refusals(_suppressions(tmp_path), {}), (
        "a typo'd import in backend/ was exempted with the rig's kind: the exemption is the "
        "directory, and this file is not in it"
    )


def test_a_type_ignore_with_no_row_is_red_and_a_row_names_it(tmp_path: Path) -> None:
    """The blind review's gap: `# type: ignore[...]` silences pyrefly too, so it is watched."""
    module = tmp_path / "scripts" / "tests" / "test_new_type_silence.py"
    module.parent.mkdir(parents=True)
    module.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    rows = _suppressions(tmp_path)
    assert [(row.tool, row.kind, row.line) for row in rows] == [("type", "arg-type", 1)], rows
    refusals = _suppression_refusals(rows, {})
    assert refusals and "test_new_type_silence.py" in refusals[0] and "type" in refusals[0], (
        "a `# type: ignore[...]` in a walked tree went unseen by the registry: a lane can swap "
        f"`# pyrefly: ignore` for it and stay green — {refusals}"
    )
    reason = "a reason long enough to pass the registry reader's own floor of sixty chars"
    assert not _suppression_refusals(
        rows, {("scripts/tests/test_new_type_silence.py", "type", "arg-type"): (1, reason)}
    ), "a `# type: ignore[...]` row with a reason was refused"


def test_the_type_ignore_walk_is_scoped_to_the_watched_trees(tmp_path: Path) -> None:
    """Measured: 382 legacy `# type: ignore` comments in `backend/`; the walk reads three trees."""
    legacy = tmp_path / "backend" / "app" / "legacy.py"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    assert _suppressions(tmp_path) == [], (
        "backend/ is out of the type-ignore scope: including it would demand a row for 151 "
        "files of legacy mypy ignores — a table of guesses, not reasons"
    )
    for tree in ("scripts", "harness", "evidence"):
        root = tmp_path / f"only-{tree}"
        watched = root / tree / "watched.py"
        watched.parent.mkdir(parents=True, exist_ok=True)
        watched.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
        assert [row.file for row in _suppressions(root)] == [f"{tree}/watched.py"], (
            f"{tree}/ is one of the trees the registry governs and was not read"
        )


def test_a_new_type_ignore_in_an_unwatched_tree_is_red(tmp_path: Path) -> None:
    """pyrefly checks `.`, so the 382 backend ignores are frozen by count, not left unguarded."""
    probe = tmp_path / "backend" / "app" / "probe.py"
    probe.parent.mkdir(parents=True)
    probe.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    frozen = suppression_ratchet.FROZEN_OUT_OF_SCOPE_TYPE_IGNORES
    seen = suppression_ratchet.out_of_scope_type_ignores(tmp_path)
    assert seen == {"backend": 1} and seen != frozen, (
        "a new `# type: ignore[...]` in backend/ was not counted: pyrefly checks that tree, so "
        f"the ignore silences a finding with no row and no refusal — {seen} vs {frozen}"
    )


def test_a_new_type_ignore_in_a_new_top_level_tree_is_red(tmp_path: Path) -> None:
    """The walk takes the complement: a new tree like `tools/` is a new key, never invisible."""
    probe = tmp_path / "tools" / "x.py"
    probe.parent.mkdir(parents=True)
    probe.write_text(
        'DOC = """# type: ignore[arg-type]"""\n'
        "# `# type: ignore[arg-type]` is a mention, not a suppression\n",
        encoding="utf-8",
    )
    assert suppression_ratchet.out_of_scope_type_ignores(tmp_path) == {"tools": 0}, (
        "a docstring or backticked mention in a new tree was counted as a suppression"
    )
    probe.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    frozen = suppression_ratchet.FROZEN_OUT_OF_SCOPE_TYPE_IGNORES
    seen = suppression_ratchet.out_of_scope_type_ignores(tmp_path)
    assert seen == {"tools": 1} and seen != frozen, (
        f"a `# type: ignore[...]` in a new top-level tree stayed invisible: {seen} vs {frozen}"
    )


def test_the_complement_walk_reads_a_loose_root_file_and_a_top_level_build(tmp_path: Path) -> None:
    """The pass-3 gap: root files were skipped and a top-level `build/` fell to `_UNREAD_DIRS`."""
    probe = tmp_path / "probe.py"
    probe.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    seen = suppression_ratchet.out_of_scope_type_ignores(tmp_path)
    assert seen == {".": 1} and seen != suppression_ratchet.FROZEN_OUT_OF_SCOPE_TYPE_IGNORES, (
        f"a loose root .py with a live ignore stayed invisible: {seen}"
    )
    built = tmp_path / "build" / "x.py"
    built.parent.mkdir()
    built.write_text("value = 1  # type: ignore[arg-type]\n", encoding="utf-8")
    seen = suppression_ratchet.out_of_scope_type_ignores(tmp_path)
    assert seen == {".": 1, "build": 1}, (
        f"a top-level build/ x.py was skipped as unread, though it is a top-level tree: {seen}"
    )


def test_the_unwatched_type_ignore_population_is_frozen() -> None:
    """The out-of-scope trees' counted ignores equal the recorded constant, addition or loss."""
    seen = suppression_ratchet.out_of_scope_type_ignores(ROOT)
    frozen = suppression_ratchet.FROZEN_OUT_OF_SCOPE_TYPE_IGNORES
    assert seen == frozen, (
        f"the out-of-scope `# type: ignore` counts read {seen} where the frozen constant says "
        f"{frozen}: a new ignore in backend/frontend/plugins or a new top-level tree silences a "
        "finding pyrefly checks, and a removed one lowers the constant in the commit that pays "
        "it down"
    )


def test_the_two_spellings_in_one_file_do_not_share_a_row(tmp_path: Path) -> None:
    """A `# pyrefly: ignore[k]` and a `# type: ignore[k]` in one file are two counted sites."""
    module = tmp_path / "scripts" / "both.py"
    module.parent.mkdir(parents=True)
    module.write_text(
        "a = 1  # pyrefly: ignore[arg-type]\nb = 2  # type: ignore[arg-type]\n",
        encoding="utf-8",
    )
    refusals = _suppression_refusals(_suppressions(tmp_path), {})
    assert len(refusals) == 2 and any("type: ignore[arg-type]" in one for one in refusals), (
        "the two spellings collapsed into one (file, kind) count, so one could hide the other — "
        f"{refusals}"
    )


def test_the_suppression_count_is_tokenized_not_grepped(tmp_path: Path) -> None:
    """A docstring that names the pattern is not a suppression; a trailing comment is."""
    module = tmp_path / "scripts" / "doc.py"
    module.parent.mkdir(parents=True)
    module.write_text(
        'DOC = """# pyrefly: ignore[missing-import] is the house pattern"""\n'
        "value = 1  # pyrefly: ignore[bad-argument-type]\n",
        encoding="utf-8",
    )
    rows = _suppressions(tmp_path)
    assert [(row.kind, row.line) for row in rows] == [("bad-argument-type", 2)], (
        f"the count is exact: one comment, at line 2, and the docstring is not one — {rows}"
    )


def _suppression_populations(rows: list[Suppression]) -> dict[str, int]:
    """How many suppressions each top-level tree holds, keyed as `FLOOR_SUPPRESSIONS` is."""
    counts = dict.fromkeys(FLOOR_SUPPRESSIONS, 0)
    for row in rows:
        top = row.file.split("/", 1)[0] + "/"
        counts[top] = counts.get(top, 0) + 1
    return counts


def test_the_walk_reads_at_least_the_suppressions_this_tree_holds() -> None:
    """The floor: a walk that goes blind reads nothing and refuses nothing, so it says so here."""
    read = _suppression_populations(_suppressions(ROOT))
    assert not reader_floor.blind(
        "suppression walk",
        read,
        FLOOR_SUPPRESSIONS,
        "`# noqa: E402  # pyrefly: ignore[...]` read only when anchored at the `#`",
    ), (
        f"the suppression walk read {read} comments where this tree holds at least "
        f"{FLOOR_SUPPRESSIONS}: a spelling moved under it, and every refusal below is then a "
        "blind reader passing"
    )


# --- The two guards no linter and no file list selects ---------------------------------------
# The card is a page generated from `scripts/explain_targets.py`; the census is a table about this
# Makefile. Each was the defect behind a lane's lost hour on 16 Dec - a `cp` from an older checkout
# put a stale card block back (3 tests red, no gate ran them), and a merge classified `find` and
# `measure` twice (`make explain` then had to choose). Both are now stages of `verify-static` and
# both had to run *ahead of the linters*, because this tree's pyrefly was red at base (49
# `missing-import` errors) and a guard behind that red is a guard a landing never reads.
#
# A guard an agent can delete with nothing going red is a comment. So the membership *and* the
# order are asserted here: this file already owns "the recipe must carry X, asserted where it is
# written", and it is read by the merge gate rather than by the stage it is pinning (a pin inside
# `test_tool_inventory` would run only on the line whose deletion it would have to report).

CARD_VARIABLE = "CARD_CHECK"
CARD_SCRIPT = "scripts/toolbelt_card.py --check"
CENSUS_TEST = "scripts/tests/test_explain_targets.py"
INVENTORY_TEST = "scripts/tests/test_tool_inventory.py"
SPAWN_PIN = "harness/tests/test_primitive_duplication.py"
RUFF_ALL = "uv run ruff check ."
PYREFLY_RECIPE = "uv run pyrefly check"


def _recipe(target: str) -> list[str]:
    """One target's tab-indented recipe lines in order, every `ifeq` arm in file order.

    Comments, blank lines and `make` conditionals pass through: the recipe of `verify-static` is
    two arms spelled between `ifeq` and `endif`, and a reader that stopped at `else` would see one
    form and call the other missing.
    """
    lines = MAKEFILE.read_text(encoding="utf-8").splitlines()
    assert f"{target}:" in lines, f"there is no `{target}:` line in the Makefile"
    body: list[str] = []
    for line in lines[lines.index(f"{target}:") + 1 :]:
        if line.startswith("\t"):
            body.append(line[1:])
        elif line.strip() and not line.startswith(("#", "ifeq", "else", "endif")):
            break
    assert body, f"`{target}` has no recipe lines"
    return body


def _at(recipe: list[str], marker: str) -> int:
    """The one recipe line carrying `marker`, as an index: a second match is a decoy, not a pass."""
    hits = [index for index, line in enumerate(recipe) if marker in line]
    assert len(hits) == 1, (
        f"`{marker}` appears on {len(hits)} recipe lines, not one:\n  "
        + "\n  ".join(recipe)
        + "\nthis file reads the single match; a second is a decoy, so name the one that runs."
    )
    return hits[0]


def test_verify_static_carries_the_card_and_the_census_ahead_of_the_linters() -> None:
    """Both forms of the stage run both guards, and neither can sit behind a linter's red."""
    assert CARD_SCRIPT in _makefile_variable(CARD_VARIABLE), (
        f"`{CARD_VARIABLE}` no longer runs `{CARD_SCRIPT}`, so `docs/harness/HEAD.md` can drift "
        "from `scripts/explain_targets.py` again with every gate green - the 16 Dec shape, where "
        "a stale `cp` took the card block out of the page and 3 tests red outside any stage"
    )
    recipe = _recipe("verify-static")
    calls = [index for index, line in enumerate(recipe) if f"$({CARD_VARIABLE})" in line]
    assert len(calls) == 2, (
        f"`verify-static` carries the card check on {len(calls)} of its two forms, not two:\n  "
        + "\n  ".join(recipe)
    )
    ruff = _at(recipe, RUFF_ALL)
    scoped_lint = _at(recipe, "SCOPED_STATIC,$(FILES)")
    assert calls[0] < ruff and calls[1] < scoped_lint, (
        "a form of `verify-static` runs the card check after its linters: a pyrefly red at base "
        "(49 errors on 16 Dec) then hides a page fact behind a type count that has nothing to "
        "do with it"
    )

    census = _at(recipe, f"pytest {INVENTORY_TEST} {CENSUS_TEST}")
    assert census < _at(recipe, PYREFLY_RECIPE), (
        "the census runs after pyrefly in `verify-static`: on 16 Dec this tree was red at base "
        "with 49 `missing-import` errors, so a duplicate `NonGate` row reached a merge and the "
        "log never named `test_explain_targets`. Move the pytest line up beside the card check"
    )


def test_verify_static_changed_carries_the_card_and_the_census_in_both_its_branches() -> None:
    """The lane's own gate: both branches, one process each, and the census ahead of the linters."""
    recipe = _recipe("verify-static-changed")
    cards = [index for index, line in enumerate(recipe) if f"$({CARD_VARIABLE})" in line]
    assert len(cards) == 2, (
        "`verify-static-changed` carries the card check on "
        f"{len(cards)} of its two branches (the 0-changed branch and the python-changed one), "
        "not two:\n  " + "\n  ".join(recipe)
    )
    census = [
        (index, line)
        for index, line in enumerate(recipe)
        if CENSUS_TEST in line and "pytest" in line
    ]
    assert len(census) == 2, (
        f"`verify-static-changed` runs `{CENSUS_TEST}` on {len(census)} of its two branches, not "
        "two - a lane that changed a python file is exactly the lane that edits a census row:\n  "
        + "\n  ".join(recipe)
    )
    for _, line in census:
        assert INVENTORY_TEST in line or SPAWN_PIN in line, (
            "the census test runs in a pytest process of its own: "
            f"{line.strip()}\n0.12 s of test behind 0.8 s of startup - fold it into a pytest "
            "this branch already runs"
        )
    scoped = [index for index, line in enumerate(recipe) if "SCOPED_STATIC,$$files" in line]
    assert scoped, "the python-changed branch no longer calls SCOPED_STATIC: this reader is blind"
    assert census[1][0] < scoped[0], (
        "the census runs after the scoped linters: pyrefly red at base (49 `missing-import` "
        "errors, 16 Dec) then reports a duplicate classification as nothing at all. The pair is "
        "one process either way, so this move costs no seconds - only the order of a red"
    )


def test_the_vulture_ratchet_snippet_is_a_group_so_a_red_before_it_cannot_be_swallowed() -> None:
    """verify-static-changed chains `SCOPED_STATIC && $(VULTURE_RATCHET_SCOPED) && check_sizes`.
    The snippet carries `;`, which ends a shell `&&` list: measured 18 Dec, a stale context map
    (`context_map.py --check` exit 1) was swallowed and the gate could print `green`. A `{ ...; }`
    group is one command in that list, so a red ahead of it stops it."""
    snippet = _makefile_variable("VULTURE_RATCHET_SCOPED")
    assert snippet.startswith("{") and snippet.endswith("; }"), (
        "VULTURE_RATCHET_SCOPED is not a `{ ...; }` group: its `;` terminates the && chain in "
        "verify-static-changed, so every red ahead of it (SCOPED_STATIC, the context-map check) is "
        "swallowed and check_sizes becomes the only exit code"
    )
