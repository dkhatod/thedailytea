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
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

# Before `explain`: importing it puts `harness/bin` on sys.path, and then `import harness` finds
# `harness/bin/harness.py` instead of the package (13 Dec, and test_core_proc.py's docstring).
from harness.core import proc  # noqa: E402, I001 - must precede `explain`  # pyrefly: ignore[missing-import]

import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]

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


def _declared_non_gates() -> set[str]:
    """Targets the catalogue itself says are not gates.

    The name heuristic below (`check-*` is a gate) is a guess; `scripts/explain_targets.py` owns the
    fact, and two owners of one fact is the defect this file exists to catch. `check-sizes-delta` is
    a reader with a `check-` name, so the census now asks the catalogue instead of the spelling.
    """
    return {row.target for row in explain_targets.NON_GATES}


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
    return closure - _declared_non_gates()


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
    listed = proc.run([sys.executable, str(EXPLAIN), "--list"])
    assert listed.code == 0, listed.stderr
    rows_listed = [line.split("\t") for line in listed.stdout.splitlines() if line.strip()]
    # `--list` now carries two kinds: gate ids and log-rule ids. The map is one row per GATE,
    # so the gate half must still be a subset of it - and every rule id it names must be
    # findable in the map text (owned by its gate), or a tool is listing an id nobody explains.
    ids = {row[0] for row in rows_listed if row[1] != "rule"}
    rules = {row[0] for row in rows_listed if row[1] == "rule"}

    mapped = proc.run([sys.executable, str(EXPLAIN), "--map"])
    assert mapped.code == 0, mapped.stderr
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
    checked = proc.run(
        ["git", "cat-file", "--batch-check=%(objecttype)"],
        cwd=REPO,
        input="\n".join(shas) + "\n",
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
    read = proc.run(
        [sys.executable, str(EXPLAIN), "--from-log", "-"],
        input=RUFF_LOG,
    )
    assert read.code == 0, read.stderr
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
    read = proc.run(
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
    )
    assert read.code == 1
    assert "no known gate signature" in read.stdout
    # The file a stranger must edit is the one that owns SIGNATURES (split out 14 Dec).
    assert "explain_shapes.py" in read.stdout


def test_an_unknown_id_lists_the_ids_it_knows() -> None:
    """A typo must teach, not 404 (`make explain statick`)."""
    told = proc.run([sys.executable, str(EXPLAIN), "statick"])
    assert told.code == 2
    assert "static" in told.stdout


def test_a_rule_id_explains_its_gate_and_its_fix() -> None:
    """The brief's second door: `make explain <rule-id>`, for the signature a log just showed."""
    told = proc.run([sys.executable, str(EXPLAIN), "pytest-failed"])
    assert told.code == 0, told.stderr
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
    read = proc.run(
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
    )
    assert read.code == 0, read.stderr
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
    capped = proc.run(
        [sys.executable, str(EXPLAIN), "--from-log", str(log)],
    )
    assert capped.code == 0, capped.stderr
    assert "12 distinct codes" in capped.stdout, capped.stdout[:300]
    assert "and 4 more" in capped.stdout, capped.stdout[:600]
    assert "F411" not in capped.stdout
    whole = proc.run(
        [sys.executable, str(EXPLAIN), "--from-log", str(log), "--all"],
    )
    assert whole.code == 0, whole.stderr
    assert "F411" in whole.stdout and "and 4 more" not in whole.stdout


# --- 5. one owner per fact ---------------------------------------------------------------------


def test_the_map_renders_the_data_and_not_a_second_copy_of_it(monkeypatch) -> None:
    """AGENTS.md's form-mechanism proof: change the data alone, and the output changes."""
    extra = explain_gates.Gate(
        id="dataless-proof",
        kind="make",
        decision="trust this test, or watch the map stop quoting the data",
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
    listed = proc.run(
        [sys.executable, str(EXPLAIN), "--list"],
    )
    assert listed.code == 0, listed.stderr
    rows = [tuple(line.split("\t")) for line in listed.stdout.splitlines() if line.strip()]
    assert ("pytest-failed", "rule") in rows, rows[:3]
    assert ("ruff-error", "rule") in rows
    assert {row[0] for row in rows} == set(explain.explained_ids())


def test_the_listing_is_machine_checkable_and_stable() -> None:
    """`--list` must be parseable by another agent: `id<TAB>kind`, sorted, exit 0."""
    listed = proc.run(
        [sys.executable, str(EXPLAIN), "--list"],
    )
    assert listed.code == 0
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
        told = proc.run([sys.executable, str(EXPLAIN), name])
        assert told.code == 0, told.stdout + told.stderr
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
    told = proc.run([sys.executable, str(EXPLAIN), "ruff", "F401"])
    assert told.code == 2, told.stdout
    assert told.stderr == "", told.stderr
    assert "no gate or rule id" in told.stdout
    assert "ruff F401" in told.stdout
    assert "pytest-failed" in told.stdout, "the unknown-id message must teach the log-rule ids"


def test_two_words_that_contain_a_known_id_explain_that_id() -> None:
    """`observe run` is the spelling a reader types; the row must be reachable by it."""
    told = proc.run(
        [sys.executable, str(EXPLAIN), "observe", "run"],
    )
    assert told.code == 0, told.stdout + told.stderr
    assert "showing 'observe'" in told.stdout, told.stdout[:200]
    assert "exit codes" in told.stdout


# --- 7. the decision census: a gate that changes no call earns nothing ------------------------


def test_every_gate_names_the_decision_it_changes() -> None:
    """A gate with no decision named is a cost with no owner: the owner cannot price it.

    The field is data and this is its census; without it the 46 targets can never be
    ranked by "does anyone decide differently because of this?".
    """
    undecided = [
        gate.id for gate in explain_gates.GATES if not getattr(gate, "decision", "").strip()
    ]
    assert not undecided, f"gates that name no decision: {undecided}"


def test_a_decision_that_only_restates_the_tool_is_declared_or_it_fails() -> None:
    """`check whether X is valid` is the gate's own name said again, not a decision.

    The escape hatch is a declared `RETIRE` entry (what keeping it costs, and why), so a
    weak sentence is either argued for or caught; it can never quietly pass as answered.
    """
    declared = {retire.id for retire in explain_gates.RETIRE}
    undeclared = [
        gate.id
        for gate in explain_gates.GATES
        if getattr(gate, "decision", "") and explain.restates(gate) and gate.id not in declared
    ]
    assert not undeclared, (
        "these decisions only restate the tool's own words; write the call, or declare the "
        f"entry in RETIRE with what keeping it costs: {undeclared}"
    )
    stale = sorted(declared - {gate.id for gate in explain_gates.GATES})
    assert not stale, f"RETIRE names ids the catalogue does not hold: {stale}"
    bare = [
        retire.id
        for retire in explain_gates.RETIRE
        if not (retire.why.strip() and retire.cost.strip())
    ]
    assert not bare, f"RETIRE entries without why-and-cost: {bare}"


def test_the_restatement_detector_fails_the_phrasings_it_was_written_for() -> None:
    """A detector never proved red proves nothing; these are the catalogue's weakest shapes."""
    real = next(gate for gate in explain_gates.GATES if gate.id == "sabotage")
    assert not explain.restates(real), "a real decision must survive the detector"
    for weak in (
        "check whether the gate is green",
        "verify that the contract is up to date",
        "see whether the tool passes",
        "run it and read the output",
    ):
        assert explain.restates(replace(real, decision=weak)), (
            f"not caught as a restatement: {weak}"
        )


def test_the_census_names_a_gate_that_cannot_say_it_and_exits_nonzero() -> None:
    """The gate on the field: green must require every entry measured, and a red names it."""
    real = explain_gates.GATES[0]
    broken = replace(real, id="probe-gate", decision="ensure that the output is valid")
    code, told = explain.render_census([broken], retire=())
    assert code == 3, "a catalogue whose entry cannot name a decision exits 3"
    assert "probe-gate" in told, told

    code, told = explain.render_census([real], retire=())
    assert code == 0, told
    assert "1 of 1 name the decision" in told, told

    code, told = explain.render_census([], retire=())
    assert code == 3, "a census that counted no gate is not green"
    assert "nothing to pass" in told, told


def test_the_map_prints_the_census_and_the_target_drift_count() -> None:
    """Two holdings the owner must see every run: how many name a decision, and the holes.

    The target line used to count "targets with no entry", which conflated two facts: a recipe
    that decides nothing (declared, correct) with a target nobody classified (the drift). It now
    prints both, and the number that must be 0 is the one `scripts/explain_targets.py` owns.
    """
    told = proc.run([sys.executable, str(EXPLAIN), "--map"])
    assert told.code == 0, told.stdout + told.stderr
    assert re.search(
        r"^# \d+ gates catalogued; \d+ make targets · \d+ with an entry · \d+ alias · "
        r"\d+ declared non-gate · 0 unclassified",
        told.stdout,
        re.M,
    ), told.stdout[-800:]
    assert re.search(r"^# \d+ of \d+ name the decision they change", told.stdout, re.M), (
        told.stdout[-800:]
    )


def test_an_explanation_prints_the_decision_above_what_the_gate_proves() -> None:
    """The call is the reason the gate exists, so it is the first line a reader meets."""
    told = proc.run([sys.executable, str(EXPLAIN), "sabotage"])
    assert told.code == 0, told.stdout + told.stderr
    assert told.stdout.index("the decision it changes") < told.stdout.index(
        "what a green run proves"
    ), told.stdout[:600]


def test_every_catalogue_entry_reaches_its_own_answer_with_the_decision_first() -> None:
    """`ARGS=<gate>` must work for every entry, or a field the reader cannot reach is a file."""
    silent = []
    for gate in explain_gates.GATES:
        found = explain.resolve(gate.id)
        text = explain.render_gate(gate) if found is gate else ""
        head = text.split("what a green run proves")[0]
        if "the decision it changes" not in head:
            silent.append(gate.id)
    assert not silent, f"entries whose own id never shows the decision first: {silent}"
