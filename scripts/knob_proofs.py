"""`knob proofs`: every instrument that prints a number a lane acts on, and one input that moves it.

`scripts/sabotage.py` proves a *guard* can fail by mutating code. It cannot see a **number**: on
15 Dec four counted claims were wrong or unmeasurable and every one was caught by a human asking,
not by a test — `impact-base` attributed 0 of 15 real commits; "nothing imports this, a change here
cannot reach a consumer" printed about `harness/tests/impact_fixture.py`, whose change reddened 8
tests; a spawn counter that counted `subprocess.CompletedProcess` (a *result*) as a spawn, so the
pin said 117 where the tree had 115; and a size budget at 100 % that "cannot detect growth" and did
(715/715 + one line → "1 over budget"). The technique that catches all four is metamorphic, and the
repo already used it ad hoc: hand-add a phantom card row → the guards red by name; change
`[visibility]` alone → the fan-in appears; append one line to a 715/715 file → "1 over budget".

Ad hoc, those were luck. This module and `harness/knob_proofs.toml` are the registration:

- one **row per instrument** that prints a number a lane acts on: the file that computes it, the
  command, the number, the proof that moves it (`harness/knob_proofs.toml`);
- one **function per proof**: change one input whose effect is predicted, assert the number moves
  *in that direction*, then put the tree back **byte for byte** and assert `git status --porcelain`
  is what it was (`restored` below). A proof that leaves the tree changed is a lane's edit wearing
  a test's clothes, and it fails as red;
- a **census** whose denominator is not this registry's own list. A registry that decides its own
  completeness can claim it by deleting a row, so the missing set is *derived* from
  `harness/selftest.toml`: every instrument whose declared answer is `expect = "row"` (a line
  carrying a number) is a number a lane reads, and one that is in no row above is printed as
  `no proof` **by name** and exits 2.

**Why the proofs are not pytest tests.** They change files other lanes' tests read, and
`make verify-fast` runs `pytest ... harness/tests scripts/tests -n auto`; a knob proof running in
that pool mutates `docs/harness/HEAD.md` and `harness/tests/test_selftest.py` while another worker
reads them. So they run one at a time here, by the registry, as its own command — and a row whose
`proof` names no function here is red, so deleting a proof cannot pass silently either.

**Exit codes** (`EXIT_CODES` in `scripts/check_examples.py`): 0 every registered number moved and
came back · 1 a proof is red (the number did not move, or the tree was left changed) · 2 at least
one instrument prints a number with no proof — `NOT MEASURED`, never a green.

**What this cannot see.** Whether the number is *right* — only that it responds to the input the
row names. Whether an instrument nobody declared prints a number: the derived set is
`harness/selftest.toml`'s `row` instruments plus the rows here, so an instrument outside both is
still invisible to this page, and that gap is the honest line under the table.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import tomllib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# Read as a script *and* imported by its own tests: `harness.core` and the other `scripts/`
# modules must resolve either way, the same two paths `scripts/instruments.py` sets up.
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import explain_targets  # pyrefly: ignore[missing-import]  # noqa: E402
import toolbelt_card  # pyrefly: ignore[missing-import]  # noqa: E402
from harness.core import proc, selftest  # noqa: E402

MANIFEST = ROOT / "harness" / "knob_proofs.toml"
SELFTEST_MANIFEST = ROOT / "harness" / "selftest.toml"
HEAD_DOC = ROOT / "docs" / "harness" / "HEAD.md"
BUDGETS = ROOT / "scripts" / "size_budgets.json"
SPAWN_PINS = ROOT / "harness" / "tests" / "test_primitive_duplication.py"

#: The three verdicts a row can print. `NO_PROOF` is the one that must never read as debt.
PROVED = "proved"
RED = "red"
NO_PROOF = "no proof"

LEGEND = (
    "0 every registered number moved and came back · 1 a proof is red · "
    "2 an instrument prints a number with no proof"
)


class ProofFailed(Exception):
    """A knob proof that did not move its number: red, and the message names the number."""


class ConfigError(Exception):
    """The registry is wrong, not the tree: a missing field is red here, never defaulted."""


@dataclass(frozen=True)
class Row:
    """One instrument that prints a number a lane acts on, and the proof that moves it."""

    name: str
    entry: str
    command: str
    number: str
    proves: str
    proof: str = ""
    unproved: str = ""


@dataclass(frozen=True)
class Verdict:
    """What one row did when it ran: a state, and the line that says what the number did."""

    row: Row
    state: str
    line: str


def _need(table: dict[str, Any], key: str, where: str) -> str:
    """A required non-empty string, or a ConfigError naming the row.

    `""` is not a value here: a blank `proves` is the placeholder that lets a row look registered
    while telling a reader nothing, which is the rot this file exists to stop.
    """
    value = table.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where} needs a non-empty '{key}' (every field is required)")
    return value


def load_registry(path: Path = MANIFEST) -> tuple[Row, ...]:
    """Read the registry; every field deciding is required and exactly one of proof/unproved."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as err:
        raise ConfigError(f"cannot read {path.name}: {err}") from None
    rows = raw.get("instrument")
    if not isinstance(rows, list) or not rows:
        raise ConfigError(f"{path.name} must hold at least one `[[instrument]]` row")
    out: list[Row] = []
    seen: set[str] = set()
    for entry in rows:
        if not isinstance(entry, dict):
            raise ConfigError(f"{path.name}: every `[[instrument]]` must be a table")
        name = _need(entry, "name", "a row")
        if name in seen:
            raise ConfigError(f"{path.name}: '{name}' is registered twice")
        seen.add(name)
        where = f"{path.name}: '{name}'"
        proof, unproved = entry.get("proof", ""), entry.get("unproved", "")
        if bool(proof) == bool(unproved):
            raise ConfigError(f"{where} needs exactly one of 'proof' and 'unproved'")
        if unproved and len(str(unproved).split()) < 5:
            raise ConfigError(f"{where}: 'unproved' must say what a proof would take, not a shrug")
        out.append(
            Row(
                name=name,
                entry=_need(entry, "entry", where),
                command=_need(entry, "command", where),
                number=_need(entry, "number", where),
                proves=_need(entry, "proves", where),
                proof=str(proof),
                unproved=str(unproved),
            )
        )
    return tuple(out)


def derived_numbers(path: Path = SELFTEST_MANIFEST) -> tuple[Row, ...]:
    """The numbers `harness/selftest.toml` already declares, as rows nobody had to remember.

    `expect = "row"` is that file's own statement that an instrument's answer is a line carrying a
    number. They are the denominator this registry cannot shrink by editing itself: a `row`
    instrument with no row here is printed as `no proof`, by name, from the file that owns it.
    """
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    out: list[Row] = []
    for entry in raw.get("instrument", []):
        valid = entry.get("valid") if isinstance(entry, dict) else None
        if not isinstance(valid, dict) or valid.get("expect") != "row":
            continue
        out.append(
            Row(
                name=f"selftest/{entry.get('name', '?')}",
                entry=str(entry.get("entry", "?")),
                command=str(entry.get("command", "?")),
                number="a row of numbers (declared `expect = row`)",
                proves="nothing yet — no knob proof names this number",
                unproved=(
                    f"derived from harness/selftest.toml, which declares this instrument answers"
                    f" `{entry.get('command', '?')}` with a row of numbers"
                ),
            )
        )
    return tuple(out)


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
    spec = importlib.util.spec_from_file_location(f"knob_proof_{path.stem}", path)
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
    line prints `1 over budget` and exits 1, and the same tree without the line exits 0. The knob is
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
        raise ProofFailed(f"the size gate is already red before the knob: {_output(before)[-400:]}")
    with restored(path):
        path.write_bytes(path.read_bytes() + b"\n# knob proof: one line over a recorded budget\n")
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


def _pre_fix_counter(module: ModuleType) -> Callable[[Path], int]:
    """`raw_spawns` as it stood before the exclusion: every call on the `subprocess` name counts.

    The defect, restored on purpose. It counted `subprocess.CompletedProcess(...)` — the type a
    spawn *returns* — so a test double that built the real result read as a raw runner.
    """

    def count(path: Path) -> int:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        modules, functions = module._bound_to_subprocess(tree)
        return sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and (
                (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id in modules
                )
                or (isinstance(node.func, ast.Name) and node.func.id in functions)
            )
        )

    return count


def a_result_type_is_not_a_spawn() -> str:
    """The spawn pins: 115 real sites under `harness/`, 117 when a result type is counted.

    Three directions, because the original bug was a *class* of mistake rather than a typo: one
    spawn is 1, two are 2, and a `CompletedProcess` is 0. Then the real tree: the pin and the
    counter agree at 115, and the pin's own test — run in process, with the pre-fix counter
    restored — fails naming 117, which is the red this proof exists to keep red.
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
            f"{pins['harness']}: the pin is red before the knob, so this proof cannot attribute it"
        )
    honest = module.raw_spawns
    module.raw_spawns = _pre_fix_counter(module)
    try:
        bugged = int(module.outside_counts().get("harness", 0))
        if bugged <= pins["harness"]:
            raise ProofFailed("the pre-fix counter agreed with the pin: nothing to prove")
        try:
            module.test_no_directory_outside_scripts_gained_a_raw_runner()
        except AssertionError as err:
            over = str(err)
        else:
            raise ProofFailed("the pin stayed green with the defect restored: it guards nothing")
    finally:
        module.raw_spawns = honest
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
    phantom = replace(table[0], target="knob-proof-phantom", question="a row no table has")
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
name = "knob-proof-extra"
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


#: The proofs this registry can run, by the name a row's `proof` field uses. A row naming a
#: function that is not here is red: deleting a proof cannot pass silently either.
PROOFS: dict[str, Callable[[], str]] = {
    "one_line_at_budget_reds_the_size_gate": one_line_at_budget_reds_the_size_gate,
    "a_result_type_is_not_a_spawn": a_result_type_is_not_a_spawn,
    "a_phantom_row_moves_the_card": a_phantom_row_moves_the_card,
    "one_more_row_is_one_more_instrument": one_more_row_is_one_more_instrument,
}


# --- the page --------------------------------------------------------------------------


def rows_to_run(only: str, registry: tuple[Row, ...]) -> tuple[Row, ...]:
    """The rows a run covers: every registered row, or the single one a builder named."""
    if not only:
        return registry
    chosen = tuple(row for row in registry if row.name == only)
    if not chosen:
        names = ", ".join(row.name for row in registry)
        raise ConfigError(f"--only {only!r}: no row of that name (registered: {names})")
    return chosen


def verdict(row: Row) -> Verdict:
    """Run one row's proof and say what the number did."""
    if row.unproved:
        return Verdict(row, NO_PROOF, row.unproved)
    proof = PROOFS.get(row.proof)
    if proof is None:
        return Verdict(row, RED, f"no function {row.proof!r} in PROOFS: the proof was deleted")
    try:
        return Verdict(row, PROVED, proof())
    except ProofFailed as err:
        return Verdict(row, RED, str(err))
    except Exception as err:  # a proof that crashed proves nothing: red, with the type named
        return Verdict(row, RED, f"{type(err).__name__}: {err}")


def render(verdicts: tuple[Verdict, ...]) -> str:
    """The page: one line per instrument, then the counts, then the gap this page cannot see."""
    marks = {PROVED: "✓", RED: "✗", NO_PROOF: "—"}
    width = max(len(v.row.name) for v in verdicts)
    lines = [
        f"{marks[v.state]} {v.row.name.ljust(width)}  {v.row.number}: {v.line}" for v in verdicts
    ]
    proved = sum(1 for v in verdicts if v.state == PROVED)
    red = sum(1 for v in verdicts if v.state == RED)
    missing = sum(1 for v in verdicts if v.state == NO_PROOF)
    lines.append(
        f"knob proofs: {len(verdicts)} number(s) · {proved} proved · {red} red · "
        f"{missing} with no proof"
    )
    if missing:
        named = ", ".join(v.row.name for v in verdicts if v.state == NO_PROOF)
        lines.append(f"knob proofs: NOT MEASURED — {missing} number(s) no input has moved: {named}")
    lines.append(
        "knob proofs: what this cannot see — whether a number is *right*, and any instrument in "
        "neither this registry nor harness/selftest.toml's `row` instruments"
    )
    return "\n".join(lines)


def exit_code(verdicts: tuple[Verdict, ...], *, census: bool) -> int:
    """Red first, then the honest absence: a red proof is a defect, a missing one is no evidence."""
    if any(v.state == RED for v in verdicts):
        return 1
    if census and any(v.state == NO_PROOF for v in verdicts):
        return 2
    return 0


USAGE = "usage: knob_proofs.py [--only NAME]"


def main(argv: list[str]) -> int:
    """Print the page. `--only NAME` runs one row's proof, for a builder checking its own seam.

    No `--list`: a census that does not run the proofs would print `proved` for a row nobody ran,
    and a page that reports a green it did not earn is the failure this whole module answers.

    An unknown argument is a refusal, not a shrug: a typo'd `--none` that printed the census and
    exited 0 would read as "every number moved" to whoever ran it.
    """
    only = ""
    rest = list(argv)
    if "--only" in rest:
        at = rest.index("--only")
        if at + 1 >= len(rest):
            print(
                f"knob-proofs: --only needs a row name - nothing measured\n{USAGE}", file=sys.stderr
            )
            return 2
        only = rest[at + 1]
        del rest[at : at + 2]
    if rest:
        print(f"knob-proofs: no such argument {rest} - nothing measured\n{USAGE}", file=sys.stderr)
        return 2
    try:
        registry = load_registry()
        chosen = rows_to_run(only, registry)
        unregistered = tuple(
            row for row in derived_numbers() if row.command not in {r.command for r in registry}
        )
    except ConfigError as err:
        print(f"knob-proofs: CONFIG — {err}", file=sys.stderr)
        return 2
    verdicts = tuple(verdict(row) for row in chosen)
    if not only:
        verdicts += tuple(Verdict(row, NO_PROOF, row.unproved) for row in unregistered)
    print(render(verdicts))
    code = exit_code(verdicts, census=not only)
    print(f"knob-proofs: exit {code} — {LEGEND}", file=sys.stderr)
    return code


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
