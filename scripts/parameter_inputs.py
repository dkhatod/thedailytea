"""The inputs a parameter proof changes: one value in, one number out, and the tree put back.

The registry (`harness/parameter_proofs.toml`) says which instrument prints a number a lane acts on;
this module owns the *input* for each one — the six functions `PROOFS` names, and the machinery
that makes a proof impossible to confuse with a lane's edit (`restored`: change these files, put
their bytes back, assert `git status --porcelain` is what it was).

Every function returns the line the page prints — `0 over budget → 1 → 0`, `fan-in 2 → 1
→ 2` — and raises `ProofFailed` with the number it expected when the direction is wrong. One
merely *ran* proves nothing: the assertion is that the number moved, in that direction, and that
the tree came back.

`scripts/parameter_proofs.py` is the page (the registry, the census, the exit codes); this is what
it
runs. The split is the 700-line ceiling, not a taste: the two together are what the front door
runs, and a page that also held six fixtures would have no room for the seventh instrument.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
# Read as a script *and* imported by its own tests: `harness.core` and the other `scripts/`
# modules must resolve either way, the same two paths `scripts/instruments.py` sets up.

HEAD_DOC = ROOT / "docs" / "harness" / "HEAD.md"
SELFTEST_MANIFEST = ROOT / "harness" / "selftest.toml"
BUDGETS = ROOT / "scripts" / "size_budgets.json"
SPAWN_PINS = ROOT / "harness" / "tests" / "test_primitive_duplication.py"

for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import adoption  # pyrefly: ignore[missing-import]  # noqa: E402
import explain_targets  # pyrefly: ignore[missing-import]  # noqa: E402
import toolbelt_card  # pyrefly: ignore[missing-import]  # noqa: E402
from harness.core import proc, selftest  # noqa: E402


class ProofFailed(Exception):
    """A parameter proof that did not move its number: red, and the message names the number."""


# --- the tree a proof has to leave where it found it -----------------------------------


def _porcelain() -> str:
    """`git status --porcelain` here: the whole of what "the tree is unchanged" means."""
    ran = proc.run(["git", "status", "--porcelain"], cwd=ROOT)
    if not ran.ok:
        raise ProofFailed(f"git status failed ({ran.code}): {ran.stderr}")
    return str(ran.stdout)


@contextmanager
def restored(*paths: Path) -> Iterator[None]:
    """Change these files inside the block, then put their bytes back and assert the tree matches.

    The assertion is the deliverable, not a nicety: a proof that changes the tree is a lane's edit
    wearing a test's clothes, and the next lane cannot tell the two apart. A body that raises still
    restores (a red proof must not leave the tree dirty), but then the body's own failure is the
    message a reader needs, so the comparison is skipped rather than raised over it.
    """
    before = _porcelain()
    saved = {path: path.read_bytes() for path in paths}
    try:
        yield
    except BaseException:
        for path, data in saved.items():
            path.write_bytes(data)
        raise
    for path, data in saved.items():
        if path.read_bytes() != data:
            path.write_bytes(data)
    after = _porcelain()
    if after != before:
        raise ProofFailed(f"the proof left the tree changed: before {before!r}, after {after!r}")


def _python(*argv: str) -> proc.Ran:
    """One child: this interpreter, a script of this repository, its own words."""
    return proc.run([sys.executable, *argv], cwd=ROOT)


def _output(ran: proc.Ran) -> str:
    return f"{ran.stdout}{ran.stderr}"


def _load(path: Path) -> ModuleType:
    """A `harness/tests` module as a module, for the counter it owns (it is not importable)."""
    spec = importlib.util.spec_from_file_location(f"parameter_proof_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ProofFailed(f"{path} is not importable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the proofs ------------------------------------------------------------------------
#
# Each returns the line the table prints: the numbers before, the number after, and what did it.
# Each raises `ProofFailed` with the number it expected when the direction is wrong. None of them
# writes to the tree outside `restored`.


def one_line_at_budget_reds_the_size_gate() -> str:
    """`scripts/check_sizes.py`: a file AT its budget is the tightest row, not a display.

    This is the claim that was wrong tonight ("100 % cannot detect growth"): a 715/715 row plus one
    line prints `1 over budget` and exits 1, and the same tree without the line exits 0. The
    parameter is
    one line in the file a lane would edit; the predicted direction is the count of files over
    budget, 0 → 1.
    """
    target = "harness/tests/test_selftest.py"
    path = ROOT / target
    budget = int(json.loads(BUDGETS.read_text(encoding="utf-8"))[target])
    lines = len(path.read_text(encoding="utf-8").splitlines())
    if lines != budget:
        raise ProofFailed(
            f"{target} is {lines} lines against a budget of {budget}: this proof needs a file AT "
            "its budget, so re-point `target` at a 100 % row the gate prints"
        )
    before = _python("scripts/check_sizes.py", "--quiet")
    if not before.ok or "0 over budget" not in _output(before):
        raise ProofFailed(
            f"the size gate is already red before the parameter: {_output(before)[-400:]}"
        )
    with restored(path):
        path.write_bytes(
            path.read_bytes() + b"\n# parameter proof: one line over a recorded budget\n"
        )
        red = _python("scripts/check_sizes.py", "--quiet")
    red_output = _output(red)
    if red.code != 1:
        raise ProofFailed(f"one line over budget exited {red.code}, not 1: {red_output[-400:]}")
    if "1 over budget" not in red_output or f"{target}: " not in red_output:
        raise ProofFailed(f"the red did not name the count and the file: {red_output[-400:]}")
    after = _python("scripts/check_sizes.py", "--quiet")
    if not after.ok or "0 over budget" not in _output(after):
        raise ProofFailed(f"the tree did not come back green: {_output(after)[-400:]}")
    grown = int(red_output.split(f"{target}: ")[1].split(" lines")[0])
    return f"0 over budget → 1 ({target} {budget}/{budget} → {grown} lines) → 0 after restore"


def _result_calls(tree: ast.Module) -> int:
    """Calls that build `subprocess.CompletedProcess`: the *result* of a spawn, in either spelling.

    `subprocess.CompletedProcess(...)` and the class bound by name are one exception, found here by
    the class's own name — never through the counter's private name-binder. The mutant below has to
    reproduce a *defect*, and a mutant that reads the internals of what it mutates breaks when
    those internals grow, which is not a fact about the defect (15 Dec: a third set appeared).
    """
    named = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "subprocess"
        for alias in node.names
        if alias.name == "CompletedProcess"
    }
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Attribute) and node.func.attr == "CompletedProcess")
            or (isinstance(node.func, ast.Name) and node.func.id in named)
        )
    )


def _pre_fix_counter(module: ModuleType) -> Callable[[Path], int]:
    """`raw_spawns` as it stood before the exclusion: a call that builds a result counts as one.

    The defect, restored on purpose: it counted `subprocess.CompletedProcess(...)` — the type a
    spawn *returns* — so a test double that built the real result read as a raw runner. Written as
    "the honest count plus the sites the exclusion hides", not as a copy of the counter's body: the
    copy unpacked the counter's private `_bound_to_subprocess`, whose tuple grew a third set for
    this very exclusion, so the spawn-pins proof died with `ValueError: too many values to unpack`
    — a proof that had stopped proving while the page still printed it.
    """
    honest = module.raw_spawns

    def count(path: Path) -> int:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        return honest(path) + _result_calls(tree)

    return count


def a_result_type_is_not_a_spawn() -> str:
    """The spawn pins: 117 real sites under `harness/`, 119 when a result type is counted.

    Three directions, because the original bug was a *class* of mistake rather than a typo: one
    spawn is 1, two are 2, and a `CompletedProcess` is 0. Then the real tree: the pin and the
    counter agree at 117, and the pin's own test — run in process, with the pre-fix counter
    restored — fails naming 119, which is the red this proof exists to keep red.
    """
    module = _load(SPAWN_PINS)
    with tempfile.TemporaryDirectory() as tmp:
        spawns = Path(tmp) / "spawns.py"
        spawns.write_text("import subprocess\nsubprocess.run(['true'])\n", encoding="utf-8")
        if module.raw_spawns(spawns) != 1:
            raise ProofFailed("one `subprocess.run` did not count as one spawn")
        spawns.write_text(
            "import subprocess\nsubprocess.run(['true'])\nsubprocess.Popen(['true'])\n",
            encoding="utf-8",
        )
        if module.raw_spawns(spawns) != 2:
            raise ProofFailed("two spawns did not count as two")
        result = Path(tmp) / "result.py"
        result.write_text(
            "import subprocess\nsubprocess.CompletedProcess(['true'], 0)\n", encoding="utf-8"
        )
        counted = module.raw_spawns(result)
        if counted:
            raise ProofFailed(f"a result type counted as {counted} spawn(s)")
    pins = module.OUTSIDE_PINS
    real = module.outside_counts()
    if real.get("harness") != pins["harness"]:
        raise ProofFailed(
            f"the counter reads {real.get('harness')} spawns under harness/ against a pin of "
            f"{pins['harness']}: the pin is red before the parameter, so this proof cannot "
            "attribute it"
        )
    honest = module.raw_spawns
    module.raw_spawns = _pre_fix_counter(module)  # pyrefly: ignore[missing-attribute]
    try:
        bugged = int(module.outside_counts().get("harness", 0))  # pyrefly: ignore[missing-attribute]
        if bugged <= pins["harness"]:
            raise ProofFailed("the pre-fix counter agreed with the pin: nothing to prove")
        try:
            module.test_no_directory_outside_scripts_gained_a_raw_runner()
        except AssertionError as err:
            over = str(err)
        else:
            raise ProofFailed("the pin stayed green with the defect restored: it guards nothing")
    finally:
        module.raw_spawns = honest  # pyrefly: ignore[missing-attribute]
    if "2 more spawn(s) under harness/" not in over:
        raise ProofFailed(f"the pin did not name the 2 extra sites: {over}")
    module.test_no_directory_outside_scripts_gained_a_raw_runner()
    return (
        f"{real['harness']} spawns under harness/ → {bugged} with a result counted → "
        f"{pins['harness']} (pin {pins['harness']})"
    )


def _card_check() -> tuple[int, str]:
    """`toolbelt_card.main(["--check"])` in process: its code and the receipt it wrote to stderr."""
    receipt = io.StringIO()
    with contextlib.redirect_stderr(receipt):
        code = toolbelt_card.main(["--check"])
    return code, receipt.getvalue()


def a_phantom_row_moves_the_card() -> str:
    """`scripts/toolbelt_card.py`: one more row in the table is one more line on the card.

    Two numbers, one input each. The row count is *data* (`explain_targets.PROVENANCE`): a phantom
    row moves `rows()` and the rendered block by exactly one, which is why the card cannot have a
    second copy of the list. Then the committed page: a hand-added row inside the block makes
    `--check` exit 1 and it exits 0 again once the bytes are back — the freshness verdict the card
    owes a lane, red then green on the same tree.
    """
    table = explain_targets.PROVENANCE
    rows_before = len(toolbelt_card.rows(table))
    lines_before = len(toolbelt_card.block(table).splitlines())
    phantom = replace(table[0], target="parameter-proof-phantom", question="a row no table has")
    grown = (*table, phantom)
    rows_after = len(toolbelt_card.rows(grown))
    lines_after = len(toolbelt_card.block(grown).splitlines())
    if rows_after != rows_before + 1 or lines_after != lines_before + 1:
        raise ProofFailed(
            f"one phantom row gave {rows_before}→{rows_after} rows and {lines_before}→"
            f"{lines_after} lines: the card is not rendered from the table"
        )
    if _card_check()[0] != 0:
        raise ProofFailed("the committed card is already stale, so this proof cannot attribute it")
    with restored(HEAD_DOC):
        text = HEAD_DOC.read_text(encoding="utf-8")
        block = toolbelt_card.extract(text)
        mutated = block.replace(
            toolbelt_card.FOOTER,
            f"- a question the table does not answer → `make card`\n{toolbelt_card.FOOTER}",
        )
        HEAD_DOC.write_text(text.replace(block, mutated), encoding="utf-8")
        code, receipt = _card_check()
    if code != 1 or "drifted" not in receipt:
        raise ProofFailed(f"a phantom row inside the block answered {code}: {receipt!r}")
    code, receipt = _card_check()
    if code != 0 or "current" not in receipt:
        raise ProofFailed(f"`--check` did not come back green after the restore: {receipt!r}")
    return (
        f"{rows_before} rows / {lines_before} lines → {rows_after} / {lines_after}; "
        "--check 0 → 1 → 0"
    )


def one_more_row_is_one_more_instrument() -> str:
    """`make selftest`: the instrument count is read from the manifest, not typed anywhere.

    The number a lane quotes ("13 instruments answer and refuse") moves with one more row in
    `harness/selftest.toml`, and a row missing a field is a CONFIG refusal with the row named — so
    the count cannot be raised by a row that does not work, and a broken registry is never a green
    page. Runs nothing: this is the count, not the instruments, which is why it costs 20 ms.
    """
    real = selftest.load_manifest(SELFTEST_MANIFEST)
    extra = """
[[instrument]]
name = "parameter-proof-extra"
entry = "harness/core/capacity.py"
command = "make capacity-report"
timeout = 20
invoker = "manual: a row that exists only in a copy of this file, inside a temp directory"
valid = { args = [], expect = "text" }
invalid = { args = [], expect = "refuses" }
"""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "selftest.toml"
        copy.write_text(SELFTEST_MANIFEST.read_text(encoding="utf-8") + extra, encoding="utf-8")
        grown = selftest.load_manifest(copy)
        if len(grown.rows) != len(real.rows) + 1:
            raise ProofFailed(f"{len(real.rows)} rows became {len(grown.rows)}, not one more")
        without_invoker = "\n".join(
            line for line in extra.splitlines() if not line.startswith("invoker =")
        )
        copy.write_text(
            SELFTEST_MANIFEST.read_text(encoding="utf-8") + without_invoker, encoding="utf-8"
        )
        try:
            selftest.load_manifest(copy)
        except selftest.ConfigError:
            pass
        else:
            raise ProofFailed("a row with no `invoker` loaded without a refusal")
    return (
        f"{len(real.rows)} instruments → {len(grown.rows)} with one more row → "
        "a row missing a field is refused"
    )


def _impact_fixture() -> tuple[Path, str]:
    """A checkout small enough to read: one module, one importer, one test that reaches it.

    `impact` reads its topology from the checkout's own `harness/harness.toml` `[visibility]`
    table, so a fixture has to declare one — and the trap this fixture walks around is worth
    knowing: pointed at a checkout that declares nothing, `impact` prints
    `fan-in 0 — nothing imports this; a change here cannot reach a consumer` and exits 0, which is
    tonight's wrong sentence with no way to tell "no importer" from "I read no files".
    """
    root = Path(tempfile.mkdtemp(prefix="parameter-impact-"))
    (root / "pkg").mkdir()
    (root / "tests").mkdir()
    (root / "harness").mkdir()
    (root / "harness" / "harness.toml").write_text(
        '[visibility]\npath_roots = ["", "pkg", "tests"]\nscan_roots = ["pkg", "tests"]\n',
        encoding="utf-8",
    )
    (root / "pkg" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "pkg" / "user.py").write_text(
        "from pkg.core import VALUE\n\nprint(VALUE)\n", encoding="utf-8"
    )
    (root / "tests" / "test_core.py").write_text(
        "from pkg.core import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
        encoding="utf-8",
    )
    return root, "pkg/core.py"


def _impact(root: Path, rel: str) -> tuple[int, int]:
    """`(fan-in, tests reached)` as `scripts/impact.py` prints them for one file in one checkout."""
    ran = _python("scripts/impact.py", rel, "--root", str(root))
    page = str(ran.stdout)
    fan_in = re.search(r"^fan-in (\d+):", page, re.MULTILINE)
    tests = re.search(r"^tests (\d+) reached", page, re.MULTILINE)
    if not ran.ok or fan_in is None or tests is None:
        raise ProofFailed(f"impact answered {ran.code} without both numbers: {page[:300]}")
    return int(fan_in.group(1)), int(tests.group(1))


def an_importer_moves_the_fan_in() -> str:
    """`scripts/impact.py`: one importer in, one more on the fan-in line; delete it, one fewer.

    The number that shipped wrong tonight was a fan-in nobody had moved. The parameter is an
    importer
    in a fixture checkout: 2 with `pkg/user.py` and the test that imports the same module, 1 with
    `pkg/user.py` deleted, 2 again when it is written back — and the file itself is untouched, so
    the direction cannot be read off the change you made.
    """
    root, rel = _impact_fixture()
    try:
        before = _impact(root, rel)
        if before[0] != 2:
            raise ProofFailed(f"the fixture's fan-in is {before[0]}, not 2: the fixture is wrong")
        importer = root / "pkg" / "user.py"
        kept = importer.read_bytes()
        importer.unlink()
        without = _impact(root, rel)
        importer.write_bytes(kept)
        again = _impact(root, rel)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if without[0] != 1:
        raise ProofFailed(f"deleting one importer gave fan-in {without[0]}, not 1")
    if again[:2] != before:
        raise ProofFailed(f"writing the importer back gave {again}, not {before}")
    return f"fan-in {before[0]} → {without[0]} with one importer deleted → {again[0]} restored"


def a_test_moves_the_selected_count() -> str:
    """`scripts/impact.py`: the selected-test count is the closure, so removing the test empties it.

    The other number nobody moved: `impact-base` attributed 0 of 15 real commits. Here one test
    reaches the changed file through an import, the page says `tests 1 reached`, deleting that
    test says `tests 0 reached` with the fan-in dropping by the same edge, and restoring it says 1.
    """
    root, rel = _impact_fixture()
    try:
        before = _impact(root, rel)
        if before[1] != 1:
            raise ProofFailed(
                f"the fixture reaches {before[1]} test(s), not 1: it is the wrong fixture"
            )
        test = root / "tests" / "test_core.py"
        kept = test.read_bytes()
        test.unlink()
        without = _impact(root, rel)
        test.write_bytes(kept)
        again = _impact(root, rel)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if without[1] != 0:
        raise ProofFailed(f"deleting the only test selected {without[1]}, not 0")
    if again[:2] != before:
        raise ProofFailed(f"writing the test back gave {again}, not {before}")
    return (
        f"tests {before[1]} → {without[1]} with the test deleted → {again[1]} restored "
        f"(fan-in {before[0]} → {without[0]} → {again[0]})"
    )


def a_scoped_command_moves_the_rate() -> str:
    """`scripts/adoption.py`: the rate is a count of *sessions*, so one lane's spelling moves it.

    The number the brief quoted -- 129 bare pytest against 2 `make tests` -- is a cost nobody could
    check, and the check that matters is the *unit*: one session running the old form reads
    `0 of 1`, the same single row respelled as the scoped form reads `1 of 1`, and a lake with no
    row at all is `0 of 0 measured`, which is not the same green zero. No tree file is touched: the
    input is a lake in a temporary directory, so `restored` has nothing to put back and the check
    below says the bytes really are the lake's own.
    """
    root = Path(tempfile.mkdtemp(prefix="parameter-adoption-"))
    try:
        path = root / "receipts.jsonl"

        def rate(cmd: str) -> str:
            path.write_text(
                json.dumps({"ts": "2026-12-15T14:00:00Z", "lane": "one", "cmd": cmd}) + "\n",
                encoding="utf-8",
            )
            answer = adoption.read(path)
            if answer is None:
                raise ProofFailed(f"the lake this proof just wrote at {path} did not read")
            return adoption.rate_line(answer)

        before = rate("uv run pytest harness/tests -q")
        after = rate("make tests FILES=harness/tests")
        missing = adoption.read(root / "no-such-lake.jsonl")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if "0 of 1" not in before:
        raise ProofFailed(f"one bare-pytest session printed {before!r}, not `0 of 1`")
    if "1 of 1" not in after:
        raise ProofFailed(f"the same session under `make tests` printed {after!r}, not `1 of 1`")
    if missing is not None:
        raise ProofFailed("a lake that does not exist read as an answer instead of `None`")
    return "rate 0 of 1 (bare pytest) → 1 of 1 (make tests) → a lake with no row is not 0 of 0"


#: The proofs this registry can run, by the name a row's `proof` field uses. A row naming a
#: function that is not here is red: deleting a proof cannot pass silently either.
def a_new_session_moves_the_discovery_count() -> str:
    """`scripts/trial_report.py`: sessions, and how many of them found a scoped tool.

    The parameter is one receipt line, not the tree, because the number is arithmetic over rows: a
    lane
    at 10:00 and 10:10 is one session with one discovery; a third run at 20:00 -- no scoped tool --
    is 2 sessions and still 1 discovery, and `gap_s` at 20 h collapses it back to 1 and 1. The
    invocation trap is the direction that matters: the same three rows are *two* tool invocations
    in one session, and a report that counted invocations would print 2 discoveries where the
    claim the trial pre-registered counts 1.
    """
    import trial_report  # pyrefly: ignore[missing-import] - a sibling script, on sys.path

    def rows(ts: list[str], cmds: list[str]) -> list[trial_report.Receipt]:
        return [
            trial_report.Receipt(
                ts=datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(UTC),
                seconds=10,
                exit=0,
                cmd=cmd,
                bypass=False,
                capacity="held",
                branch="lane/probe",
            )
            for stamp, cmd in zip(ts, cmds, strict=True)
        ]

    def counted(gap: int) -> tuple[int, int]:
        made = trial_report.sessions(
            rows(
                ["2026-12-15T10:00:00Z", "2026-12-15T10:10:00Z", "2026-12-15T20:00:00Z"],
                ["make find TERM=card", "make find TERM=unit", "make verify-fast"],
            ),
            gap,
        )
        return len(made), sum(1 for session in made if session.tool)

    once = counted(trial_report.SESSION_GAP_S)
    wide = counted(20 * 3600)
    if once != (2, 1):
        raise ProofFailed(f"sessions, discovered: expected (2, 1) at the default gap, read {once}")
    if wide != (1, 1):
        raise ProofFailed(f"a 20 h gap did not collapse the two sessions: read {wide}")
    return (
        f"sessions, discovered: {once[0]}, {once[1]} at the 30 min gap → "
        f"{wide[0]}, {wide[1]} at 20 h"
    )


def _owns_census(term: str) -> tuple[int, dict[str, int]]:
    """`owns TERM`'s first line as `(owners, {kind: count})`: the row of numbers, not the table.

    Read from the printed line rather than from `--json`, because the number a lane acts on is the
    one the page prints, and `--json` is red on this base (`set` is not serialisable) -- a proof
    that leaned on it would be proving an argument nobody runs.
    """
    ran = _python("scripts/owns.py", term)
    out = _output(ran)
    first = out.splitlines()[0] if out else ""
    match = re.match(rf"owns {term}: (\d+) owner\(s\) \u2014 (.*)$", first)
    if not ran.ok or match is None:
        raise ProofFailed(f"`owns {term}` printed no census line: {out[-400:]}")
    kinds = {part.split()[-1]: int(part.split()[0]) for part in match.group(2).split(" \u00b7 ")}
    return int(match.group(1)), kinds


def an_owner_moves_the_owns_page() -> str:
    """`scripts/owns.py`: one symbol whose name carries the term is one more row, in that kind.

    The row is derived from the tree -- contracts, checks, rules, constants, tests -- so the
    parameter
    is one module-level constant whose own name holds the word `enlarge`: the page must print one
    more owner and one more `constant`, and the delete of a source or a rank that stopped
    matching would print fewer. This is the number the blind lanes lost their minutes to, and a
    count with no input that moves it is the claim this registry exists to stop.
    """
    term, target = "enlarge", "backend/app/core/upscale.py"
    path = ROOT / target
    owners, kinds = _owns_census(term)
    if not kinds.get("constant"):
        raise ProofFailed(f"`owns {term}` printed no `constant` row to grow: {kinds}")
    parameter = (
        b"\n\n# parameter proof: a constant whose own name carries the term\n"
        b"ENLARGED_PROOF_PARAMETER = 1\n"
    )
    with restored(path):
        path.write_bytes(path.read_bytes() + parameter)
        grown, after = _owns_census(term)
    if grown != owners + 1:
        raise ProofFailed(
            f"one more constant moved the owner count {owners} \u2192 {grown}, not +1"
        )
    if after.get("constant") != kinds["constant"] + 1:
        raise ProofFailed(
            f"the new constant landed in {after.get('constant')} `constant` row(s), not "
            f"{kinds['constant'] + 1}: {after}"
        )
    back, _kinds = _owns_census(term)
    if back != owners:
        raise ProofFailed(
            f"the tree did not come back: {owners} owner(s) \u2192 {grown} \u2192 {back}"
        )
    return (
        f"owner(s) {owners} \u2192 {grown} with one more constant ({target}) "
        f"\u2192 {back} restored;"
        f" constant {kinds['constant']} \u2192 {after['constant']}"
    )


PROOFS: dict[str, Callable[[], str]] = {
    "one_line_at_budget_reds_the_size_gate": one_line_at_budget_reds_the_size_gate,
    "a_result_type_is_not_a_spawn": a_result_type_is_not_a_spawn,
    "a_phantom_row_moves_the_card": a_phantom_row_moves_the_card,
    "one_more_row_is_one_more_instrument": one_more_row_is_one_more_instrument,
    "an_importer_moves_the_fan_in": an_importer_moves_the_fan_in,
    "a_test_moves_the_selected_count": a_test_moves_the_selected_count,
    "a_new_session_moves_the_discovery_count": a_new_session_moves_the_discovery_count,
    "a_scoped_command_moves_the_rate": a_scoped_command_moves_the_rate,
    "an_owner_moves_the_owns_page": an_owner_moves_the_owns_page,
}
