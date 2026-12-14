"""A newcomer must be able to fix a red gate without asking anyone.

The map (`make explain`) is only worth reading if it is complete, and only trustworthy if every
incident it cites happened. So the tool is judged by sources outside itself, in this file:

- the **gate census** is re-derived here from `Makefile` and `.github/workflows/*.yml`, by its own
  parser, and compared with what `scripts/explain.py` explains. A future gate cannot be added
  silently un-explained: this test goes red and names it;
- every cited sha must be **a real commit of this repository** (`git cat-file`), so no incident can
  be invented;
- every reproduce command must name a **make target or file that exists today**, so a newcomer
  copying it cannot dead-end;
- the log reader is proved on **real saved logs** from `harness-local/agent-workflow/evidence/`,
  whose ruff output carries ANSI/OSC-8 colour — the same escapes that made the attribution tool
  report a false PASS (commit 9e4ea688).

Each test states the failure it prevents, in the commit that paid for it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]

SETUP = "setup"
EXPLAIN = REPO / "scripts" / "explain.py"


# --- the census: an independent parser of the two files a new gate lands in --------------------


def _makefile() -> dict[str, list[str]]:
    """target -> recipe lines (empty list = a variable or a rule with no recipe)."""
    recipe: dict[str, list[str]] = {}
    current: str | None = None
    for line in (REPO / "Makefile").read_text().splitlines():
        if line.startswith("\t") and current:
            recipe[current].append(line.strip())
            continue
        # make's own grammar: a conditional directive (or a comment, or a blank
        # line) may sit between recipe lines without ending the recipe. Without
        # this, `verify-static` - a recipe in both branches of an ifeq - reads as
        # "no recipe", and a real target looks broken.
        if current and re.match(r"^(?:ifeq|ifneq|ifdef|ifndef|else|endif)\b|^\s*(?:#|$)", line):
            continue
        current = None
        match = re.match(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if match:
            current = match.group(1)
            recipe.setdefault(current, [])
    return recipe


def _prereqs(target: str) -> list[str]:
    for line in (REPO / "Makefile").read_text().splitlines():
        match = re.match(rf"^{re.escape(target)}\s*:\s*(.*)$", line)
        if match:
            deps = match.group(1).split()
            return [d for d in deps if "=" not in d and not d.startswith("$")]
    return []


def _workflow_text() -> str:
    return "\n".join(p.read_text() for p in sorted((REPO / ".github" / "workflows").glob("*.yml")))


def _gate_targets() -> set[str]:
    """Every Makefile target a newcomer can be red on: CI runs it, or it is a gate by name,
    plus the prerequisites those pull in."""
    targets = _makefile()
    invoked = {t for t in re.findall(r"\bmake ([a-z][a-z0-9-]*)", _workflow_text()) if t in targets}
    seeds = invoked | {t for t in targets if t.startswith(("verify-", "check-"))}
    closure: set[str] = set()
    stack = list(seeds)
    while stack:
        name = stack.pop()
        if name in closure:
            continue
        closure.add(name)
        stack.extend(dep for dep in _prereqs(name) if dep in targets)
    return closure


def _run_steps() -> list[tuple[str, str]]:
    """(workflow/job/step key, run text) for every CI step that runs a command."""
    import yaml

    steps: list[tuple[str, str]] = []
    for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        workflow = yaml.safe_load(path.read_text())
        for job, spec in (workflow.get("jobs") or {}).items():
            for index, step in enumerate(spec.get("steps") or []):
                run = step.get("run")
                if run:
                    key = f"{path.stem}/{job}/{step.get('name', f'#{index}')}"
                    steps.append((key, str(run)))
    return steps


# --- 1. the map -------------------------------------------------------------------------------


def test_the_map_gives_one_line_per_gate_with_its_proof_cost_and_trigger() -> None:
    """The question a newcomer asks first: what does this gate exist for, and when does it run?

    A map that silently omits a gate is the `scripts/tests` hole of commit 203937b8, one level up.
    """
    listed = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--list"], capture_output=True, text=True, check=False
    )
    assert listed.returncode == 0, listed.stderr
    rows_listed = [line.split("\t") for line in listed.stdout.splitlines() if line.strip()]
    # `--list` now carries two kinds: gate ids and log-rule ids. The map is one row per GATE,
    # so the gate half must still be a subset of it - and every rule id it names must be
    # findable in the map text (owned by its gate), or a tool is listing an id nobody explains.
    ids = {row[0] for row in rows_listed if row[1] != "rule"}
    rules = {row[0] for row in rows_listed if row[1] == "rule"}

    mapped = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN)], capture_output=True, text=True, check=False
    )
    assert mapped.returncode == 0, mapped.stderr
    rows = {
        line.split("\t")[0]: line.split("\t")[1:]
        for line in mapped.stdout.splitlines()
        if not line.startswith((" ", "#")) and "\t" in line
    }
    assert ids <= set(rows), f"gates missing from the map: {sorted(ids - set(rows))}"
    unseen = sorted(rule for rule in rules if rule not in mapped.stdout)
    assert not unseen, f"log rules `--list` names that no gate row mentions: {unseen}"
    thin = [
        name for name, cells in rows.items() if len(cells) < 3 or not all(c.strip() for c in cells)
    ]
    assert not thin, f"map rows without proves/cost/when: {thin}"


# --- 2. completeness: the harness teaching itself ---------------------------------------------


def test_every_gate_the_repo_runs_has_an_explanation() -> None:
    """A gate added to the Makefile or a workflow with no entry here is invisible."""
    derived = _gate_targets()
    explained = set(explain.explained_ids())
    missing = sorted(derived - explained)
    assert not missing, (
        "these gates run in this repo and have no explanation entry in scripts/explain_gates.py: "
        f"{missing}"
    )


def test_every_ci_step_is_either_a_gate_we_explain_or_a_declared_setup() -> None:
    """A new workflow step must be classified: explained as a gate, or declared setup with a reason.

    Otherwise a future `bandit`/`deptry` step lands and the map quietly stops being the whole story.
    """
    unclassified = [key for key, run in _run_steps() if explain.classify_run(run) is None]
    assert not unclassified, f"unclassified CI steps (add a STEP_RULES entry): {unclassified}"

    known = set(explain.explained_ids())
    wrong = {
        key: explain.classify_run(run)
        for key, run in _run_steps()
        if explain.classify_run(run) not in (None, SETUP) and explain.classify_run(run) not in known
    }
    assert not wrong, f"CI steps classified to a gate that has no entry: {wrong}"


# --- 3. no invented incidents, no dead-end commands -------------------------------------------


def test_every_cited_incident_is_a_real_commit_in_this_repository() -> None:
    """`do not invent` — git itself is the judge, so a plausible-looking sha cannot get in."""
    shas = sorted({gate.sha for gate in explain_gates.GATES})
    checked = subprocess.run(  # noqa: S603 - this repo's own git, fixed argv, no shell
        [shutil.which("git") or "git", "cat-file", "--batch-check=%(objecttype)"],
        cwd=REPO,
        input="\n".join(shas) + "\n",
        capture_output=True,
        text=True,
        check=False,
    )
    answers = checked.stdout.split()
    assert len(answers) == len(shas), checked.stderr
    invented = [sha for sha, kind in zip(shas, answers, strict=True) if kind != "commit"]
    assert not invented, f"citations that are not commits: {invented}"


def test_every_reproduce_command_names_a_target_or_file_that_exists() -> None:
    """The fix must be copyable today: a command for a renamed target is worse than none."""
    targets = {name for name, recipe in _makefile().items() if recipe}
    scripts = set((REPO / "frontend" / "package.json").read_text().split('"'))
    broken: list[str] = []
    for gate in explain_gates.GATES:
        command = gate.reproduce
        for target in re.findall(r"\bmake ([a-z][a-z0-9-]*)", command):
            if target not in targets:
                broken.append(f"{gate.id}: make {target} is not a target with a recipe")
        for name in re.findall(r"\bnpm run ([a-z0-9:_-]+)", command):
            if name not in scripts:
                broken.append(f"{gate.id}: npm run {name} is not a frontend script")
        for path in re.findall(r"[\w./-]+\.(?:py|sh|mjs|yml|json)", command):
            if not (REPO / path).exists():
                broken.append(f"{gate.id}: {path} does not exist")
    assert not broken, broken


def test_a_gate_explanation_states_the_failure_causes_and_the_smallest_fix() -> None:
    """The three things the question needs: what it prevents, what usually fools you, the fix."""
    empty = [
        gate.id
        for gate in explain_gates.GATES
        if not (gate.proves and gate.cost and gate.when and gate.prevents and gate.fix)
        or len(gate.causes) < 2
    ]
    assert not empty, f"entries with a blank field or fewer than two false causes: {empty}"


# --- 4. the killer feature: read a saved red log ----------------------------------------------

# Real lines, from harness-local/agent-workflow/evidence (ruff and pyrefly agree to shout).
RUFF_LOG = """\
\x1b[1m\x1b[91mF541\x1b[0m [\x1b[1m\x1b[96m*\x1b[0m] f-string without any placeholders
   \x1b[1m\x1b[94m-->\x1b[0m harness-local/probe.py:183:9
    \x1b[1m\x1b[94m|\x1b[0m

Found 5 errors.
[\x1b[36m*\x1b[0m] 5 fixable with the `--fix` option.
"""

PYREFLY_AND_PYTEST_LOG = """\
ERROR Cannot use `Engine` as a context manager [bad-context-manager]
   --> backend/tests/db_server.py:158:10
    |
 INFO 2 errors (255 suppressed, 48 warnings not shown)
=================== short test summary info ====================
FAILED backend/tests/test_curated_spine_rules.py::test_no_row_stands_flush_on_the_rule_above_it
"""


def test_a_ruff_log_with_colour_escape_codes_is_read_as_the_static_gate() -> None:
    """Commit 9e4ea688: colour and OSC-8 escapes defeated a line regex and produced a false PASS."""
    read = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--from-log", "-"],
        input=RUFF_LOG,
        capture_output=True,
        text=True,
        check=False,
    )
    assert read.returncode == 0, read.stderr
    assert "static" in read.stdout
    assert explain.scan_log(RUFF_LOG)[0].rule == "ruff-error"


def test_one_log_names_every_rule_it_contains_worst_first() -> None:
    """A lane's saved log is usually two reds at once; showing only the first wastes the other."""
    hits = explain.scan_log(PYREFLY_AND_PYTEST_LOG)
    assert [hit.rule for hit in hits] == ["pyrefly-error", "pytest-failed"]


def test_a_log_with_no_known_signature_says_so_and_exits_one(tmp_path: Path) -> None:
    """Silence is the worst answer: an unexplained red must say that it is unexplained."""
    log = tmp_path / "unknown.log"
    log.write_text("some tool said something nobody taught me to read\n")
    read = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert read.returncode == 1
    assert "no known gate signature" in read.stdout
    assert "explain_gates.py" in read.stdout


def test_an_unknown_id_lists_the_ids_it_knows() -> None:
    """A typo must teach, not 404 (`make explain statick`)."""
    told = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "statick"], capture_output=True, text=True, check=False
    )
    assert told.returncode == 2
    assert "static" in told.stdout


def test_a_rule_id_explains_its_gate_and_its_fix() -> None:
    """The brief's second door: `make explain <rule-id>`, for the signature a log just showed."""
    told = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "pytest-failed"], capture_output=True, text=True, check=False
    )
    assert told.returncode == 0, told.stderr
    assert "smallest honest fix" in told.stdout.lower()


# The cold-start witness, rebuilt: a saved ruff log with three codes of one rule plus a
# type error. Before the fix this printed the F401 block and silently dropped RUF100,
# F541 and the rule below it - a reader fixed one lint, the gate stayed red, and the
# tool had said the log was triaged.
MANY_CODES_LOG = "\n".join(
    [f"F401 [*] `mod{i}` imported but unused" for i in range(21)]
    + ["RUF100 [*] Unused `noqa` directive (unused: `F401`)"] * 2
    + ["F541 [*] f-string without any placeholders"]
    + ["ERROR Cannot use `Engine` as a context manager [bad-context-manager]"]
    + ["   --> backend/tests/db_server.py:158:10"]
)


def test_a_log_with_several_codes_of_one_rule_prints_every_code_and_its_count(
    tmp_path: Path,
) -> None:
    """A confident partial answer is the worst shape: the log said 24 things, this said one."""
    log = tmp_path / "witness.log"
    log.write_text(MANY_CODES_LOG)
    read = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert read.returncode == 0, read.stderr
    out = read.stdout
    lines = [line.strip() for line in out.splitlines()]
    for code in ("F401  x21", "RUF100  x2", "F541  x1"):
        assert code in lines, f"{code} was in the log and never reached the reader: {lines[:9]}"
    assert "24 matches" in out, out[:300]
    assert "3 distinct codes" in out, out[:300]
    assert "pyrefly-error" in out, "the second rule in the log was dropped"
    assert out.index("F401") < out.index("pyrefly-error"), "worst rule first"


def test_a_noisy_rule_states_the_count_it_did_not_print(tmp_path: Path) -> None:
    """`and N more` is allowed; silence is not. --all prints the rest."""
    log = tmp_path / "wide.log"
    log.write_text("\n".join(f"F4{i:02d} [*] rule {i} fired" for i in range(12)))
    capped = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert capped.returncode == 0, capped.stderr
    assert "12 distinct codes" in capped.stdout, capped.stdout[:300]
    assert "and 4 more" in capped.stdout, capped.stdout[:600]
    assert "F411" not in capped.stdout
    whole = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--from-log", str(log), "--all"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert whole.returncode == 0, whole.stderr
    assert "F411" in whole.stdout and "and 4 more" not in whole.stdout


# --- 5. one owner per fact ---------------------------------------------------------------------


def test_the_map_renders_the_data_and_not_a_second_copy_of_it(monkeypatch) -> None:
    """AGENTS.md's form-mechanism proof: change the data alone, and the output changes."""
    extra = explain_gates.Gate(
        id="dataless-proof",
        kind="make",
        proves="nothing; this entry exists only in this test",
        cost="0 s",
        when="never",
        sha=explain_gates.GATES[0].sha,
        prevents="a second copy of the gate list",
        causes=("one owner per fact", "the renderer reading the data"),
        fix="none",
        reproduce="make explain",
    )
    monkeypatch.setattr(explain_gates, "GATES", (*explain_gates.GATES, extra))
    assert "dataless-proof" in explain.render_map()


def test_the_listing_names_the_log_rules_too_so_a_tool_can_key_on_them() -> None:
    """`--list` is the machine door: an id a tool cannot list is an id it cannot name."""
    listed = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--list"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert listed.returncode == 0, listed.stderr
    rows = [tuple(line.split("\t")) for line in listed.stdout.splitlines() if line.strip()]
    assert ("pytest-failed", "rule") in rows, rows[:3]
    assert ("ruff-error", "rule") in rows
    assert {row[0] for row in rows} == set(explain.explained_ids())


def test_the_listing_is_machine_checkable_and_stable() -> None:
    """`--list` must be parseable by another agent: `id<TAB>kind`, sorted, exit 0."""
    listed = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "--list"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert listed.returncode == 0
    rows = [line.split("\t") for line in listed.stdout.splitlines() if line.strip()]
    assert rows, "empty listing"
    assert all(len(row) == 2 for row in rows), rows[:3]
    ids = [row[0] for row in rows]
    assert ids == sorted(ids)
    assert json.dumps(ids)  # every id is a plain string another tool can key on


# --- 6. the observer's row, and a two-word id --------------------------------------------------


def test_the_observer_lane_has_a_row_and_states_what_its_exit_codes_mean() -> None:
    """The cold-start trial asked `make explain ARGS=observe` and got "unknown id".

    The answer - red iff a test failed, rc=2 when the tests passed but the observation is
    not evidence - existed as one clause under a *frontend* heading of
    docs/testing-visibility.md, which is not where a newcomer looks for a gate.
    """
    for name in ("observe", "test-visible"):
        told = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
            [sys.executable, str(EXPLAIN), name], capture_output=True, text=True, check=False
        )
        assert told.returncode == 0, told.stdout + told.stderr
        assert "exit codes" in told.stdout, told.stdout
        assert "untrustworthy" in told.stdout, told.stdout


def test_the_map_names_what_rc_two_means_in_each_place_it_means_it() -> None:
    """Three different meanings of 2 in one repo; a reader who assumes one mis-reads two."""
    out = explain.render_map()
    assert "flake-test" in out, out[:400]
    assert "untrustworthy" in out
    assert "unknown" in out


def test_two_words_reach_the_helpful_id_message_instead_of_argparse_dying() -> None:
    """The cold-start witness: `make explain ARGS="ruff F401"` exited 2 from argparse.

    The answer - the id lists, and that F401 is a code and not an id - never printed at all.
    """
    told = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "ruff", "F401"], capture_output=True, text=True, check=False
    )
    assert told.returncode == 2, told.stdout
    assert told.stderr == "", told.stderr
    assert "no gate or rule id" in told.stdout
    assert "ruff F401" in told.stdout
    assert "pytest-failed" in told.stdout, "the unknown-id message must teach the log-rule ids"


def test_two_words_that_contain_a_known_id_explain_that_id() -> None:
    """`observe run` is the spelling a reader types; the row must be reachable by it."""
    told = subprocess.run(  # noqa: S603 - fixed argv of this repo's own script
        [sys.executable, str(EXPLAIN), "observe", "run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert told.returncode == 0, told.stdout + told.stderr
    assert "showing 'observe'" in told.stdout, told.stdout[:200]
    assert "exit codes" in told.stdout
