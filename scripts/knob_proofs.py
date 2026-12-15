"""`knob proofs`: the page — which numbers a lane acts on, which proofs move them, which are not.

`scripts/sabotage.py` proves a *guard* can fail by mutating code. It cannot see a **number**: on
15 Dec four counted claims were wrong or unmeasurable and every one was caught by a human asking,
not by a test — `impact-base` attributed 0 of 15 real commits; "nothing imports this, a change
here cannot reach a consumer" printed about `harness/tests/impact_fixture.py`, whose change
reddened 8 tests; a spawn counter that counted `subprocess.CompletedProcess` (a *result*) as a
spawn, so the pin said 117 where the tree had 115; and a size budget at 100 % that "cannot
detect growth" and did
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
reads them. So they run one at a time, by the registry, as its own command — and a row whose
`proof` names no function in `PROOFS` is red, so deleting a proof cannot pass silently either.

**Exit codes** (`EXIT_CODES` in `scripts/check_examples.py`): 0 every registered number moved and
came back · 1 a proof is red (the number did not move, or the tree was left changed) · 2 at least
one instrument prints a number with no proof — `NOT MEASURED`, never a green.

**What this cannot see.** Whether the number is *right* — only that it responds to the input the
row names. Whether an instrument nobody declared prints a number: the derived set is
`harness/selftest.toml`'s `row` instruments plus the rows here, so an instrument outside both is
still invisible to this page, and that gap is the honest line under the table.

**The two modules.** This one is the registry, the census and the exit codes;
`scripts/knob_inputs.py` holds the six proofs (`PROOFS`) and the `restored` machinery that puts
the tree back byte for byte. The split is the 700-line ceiling — one page that also held six
fixtures would have no room for the seventh instrument.
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from knob_inputs import PROOFS as GATE_PROOFS  # noqa: E402  # pyrefly: ignore[missing-import]
from knob_inputs import ProofFailed  # noqa: E402  # pyrefly: ignore[missing-import]
from knob_inputs_pages import PROOFS as PAGE_PROOFS  # noqa: E402  # pyrefly: ignore[missing-import]

#: Every proof this registry can run. Two modules because the 700-line ceiling is real: the gate
#: outputs (`knob_inputs`) and the census pages (`knob_inputs_pages`), merged here so a row names
#: one function and the page cannot tell which module it lives in.
PROOFS: dict[str, Any] = {**GATE_PROOFS, **PAGE_PROOFS}

MANIFEST = ROOT / "harness" / "knob_proofs.toml"
SELFTEST_MANIFEST = ROOT / "harness" / "selftest.toml"

#: The three verdicts a row can print. `NO_PROOF` is the one that must never read as debt.
PROVED = "proved"
RED = "red"
NO_PROOF = "no proof"

LEGEND = (
    "0 every registered number moved and came back · 1 a proof is red · "
    "2 an instrument prints a number with no proof"
)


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
