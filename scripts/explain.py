"""`make explain`: what a red gate is for, and the smallest honest fix.

    make explain                          # the counts, the exit codes, and a named query
    make explain ARGS=--map               # the whole map: one line per gate, proves, cost, when
    make explain ARGS=<gate-or-rule-id>   # what it prevents, the causes, the fix, the command
    make explain ARGS=<any-make-target>   # a gate, an alias, or the line that says "not a gate"
    make explain ARGS="--from-log <path>"  # every rule and code a saved pytest/gate log contains
    make explain ARGS=--list              # machine-readable: id<TAB>kind|rule, sorted

(make eats a bare `--flag` or an unknown word before the recipe sees it, so an
argument goes through ARGS - the same shape `make reel ARGS=...` uses. The script
takes the flags directly: `uv run python scripts/explain.py --list`.)

A name is resolved as the exact id, then by each word in it, so `ruff F401` and
`observe run` reach the id lists instead of dying in argparse.

The facts - every gate, every log signature, every classification of a CI step -
live in `scripts/explain_gates.py`. This module only reads them, so there is no
second copy of the catalogue to drift.

The 28 targets that had no entry are a decision, not an omission, and they live in
`scripts/explain_targets.py` and `scripts/explain_non_gates.py`: an *alias* composes other
entries (a gate or a declared non-gate), and a *declared non-gate* is a recipe: a server, a
setup step, a render, or an oracle whose exit code is not the answer. The census below counts
all three, so the gap between "gate" and "recipe" is a number a reader can see, not silence.

The log reader strips ANSI and OSC-8 escapes first: colour in a saved ruff log
once defeated a line regex and made a red tree read as clean (commit 9e4ea688),
and the stripper that fix produced is reused here rather than written again.

Exit codes: 0 explained; 1 a log with no known signature (it says so rather than
staying silent); 2 an id this catalogue does not know; 3 the catalogue's own census
failed - a gate cannot name the decision it changes. `2` means two other things in
this repo - `make explain` prints all four meanings.
"""

from __future__ import annotations

import argparse
import re
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

import explain_brief  # pyrefly: ignore[missing-import]
import explain_gates  # pyrefly: ignore[missing-import]
import explain_shapes  # pyrefly: ignore[missing-import]
import explain_targets  # pyrefly: ignore[missing-import]
from static_delta import ANSI  # pyrefly: ignore[missing-import]


@dataclass(frozen=True)
class Found:
    """One distinct code (or file, or line) a rule matched, and how many times."""

    label: str
    count: int


@dataclass(frozen=True)
class Hit:
    """One rule a saved log contained, every code it matched, and how many times."""

    rule: str
    gate: str
    rank: int
    count: int  # matching lines
    found: tuple[Found, ...]  # distinct codes/files, first appearance first
    unit: str  # what one distinct match is: "code", "file", "line"


# Distinct codes printed per rule before `... and N more`; the count is always stated
# and `--all` prints the rest. One code per rule was the bug that prompted the column.
SHOWN = 8


def strip_escapes(text: str) -> str:
    """ANSI colour and OSC-8 hyperlinks out: a parser reads the words, not the paint."""
    return ANSI.sub("", text)


def _line_at(clean: str, lines: list[str], match: re.Match[str]) -> str:
    r"""The line a match starts on: `^\s*FAIL` starts on a blank line before the FAIL."""
    content = match.start() + len(match.group(0)) - len(match.group(0).lstrip())
    return lines[clean.count("\n", 0, content)]


def scan_log(text: str) -> list[Hit]:
    """The rules this log contains, worst first, every code of each grouped and counted."""
    clean = strip_escapes(text)
    lines = clean.splitlines()
    hits: list[Hit] = []
    for signature in explain_shapes.SIGNATURES:
        matches = list(re.finditer(signature.pattern, clean))
        if not matches:
            continue
        counts: dict[str, int] = {}
        for match in matches:
            # A named `code` group is the durable label; otherwise the line itself is.
            label = match.groupdict().get("code") or _line_at(clean, lines, match).strip()
            counts[label] = counts.get(label, 0) + 1
        hits.append(
            Hit(
                rule=signature.id,
                gate=signature.gate,
                rank=signature.rank,
                count=len(matches),
                found=tuple(Found(label, count) for label, count in counts.items()),
                unit=signature.unit,
            )
        )
    return sorted(hits, key=lambda hit: hit.rank)


def classify_run(run: str) -> str | None:
    """The gate a CI step belongs to, SETUP if it is declared setup, None if nobody decided."""
    flat = " ".join(run.split())
    for rule in explain_shapes.STEP_RULES:
        if re.search(rule.pattern, flat):
            return rule.result
    return None


def explained_ids() -> tuple[str, ...]:
    """Every id this catalogue answers for: gate ids and log-rule ids."""
    ids = {gate.id for gate in explain_gates.GATES}
    ids |= {signature.id for signature in explain_shapes.SIGNATURES}
    return tuple(sorted(ids))


def _gate(gate_id: str) -> explain_gates.Gate | None:
    for gate in explain_gates.GATES:
        if gate.id == gate_id:
            return gate
    return None


def _signature(rule_id: str) -> explain_shapes.Signature | None:
    for signature in explain_shapes.SIGNATURES:
        if signature.id == rule_id:
            return signature
    return None


def resolve(
    query: str,
) -> (
    explain_gates.Gate
    | explain_gates.Signature
    | explain_targets.Alias
    | explain_targets.NonGate
    | None
):
    """The exact id, else the first single word of it that is one: `observe run` -> observe."""
    for word in [query, *query.split()]:
        found = _gate(word) or _signature(word)
        if found is not None:
            return found
        declared: explain_targets.Alias | explain_targets.NonGate | None = explain_targets.alias(
            word
        ) or explain_targets.non_gate(word)
        if declared is not None:
            return declared
    return None


def _wrapped(prefix: str, text: str) -> list[str]:
    """One labelled field, wrapped to 88 columns with the label indented to match."""
    return textwrap.wrap(text, width=88, initial_indent=prefix, subsequent_indent=" " * len(prefix))


def render_exits(
    exits: tuple[tuple[str, str], ...], prefix: str = "  ", mark: str = " "
) -> list[str]:
    """(code, meaning) rows, aligned: the answer when one number means several things.

    `mark` keeps a comment block's `#` on a wrapped line, so the block stays one block.
    """
    width = max((len(code) for code, _ in exits), default=0)
    lines: list[str] = []
    for code, meaning in exits:
        field = f"{prefix}{code:<{width}}  "
        pad = mark + " " * (len(field) - len(mark))
        lines += textwrap.wrap(meaning, width=88, initial_indent=field, subsequent_indent=pad)
    return lines


def render_gate(gate: explain_gates.Gate) -> str:
    """The full answer for one gate: the call it changes, then what it prevents, the fix."""
    lines = [f"{gate.id} ({gate.kind})", ""]
    lines += _wrapped("the decision it changes: ", gate.decision)
    lines.append("")
    if gate.exits:
        lines.append("exit codes:")
        lines += render_exits(gate.exits)
        lines.append("")
    lines += _wrapped("what a green run proves: ", gate.proves)
    lines += _wrapped("when it runs: ", gate.when)
    lines += _wrapped("roughly its cost: ", gate.cost)
    lines += _wrapped(f"the failure it prevents ({gate.sha}): ", gate.prevents)
    lines.append("common false causes:")
    lines += [f"  - {cause}" for cause in gate.causes]
    lines += _wrapped("smallest honest fix: ", gate.fix)
    lines += _wrapped("reproduce locally: ", gate.reproduce)
    return "\n".join(lines)


def render_alias(row: explain_targets.Alias) -> str:
    """The full answer for an alias: the parts it runs, and where each part's answer lives."""
    lines = [f"{row.target} ({explain_targets.ALIAS})", ""]
    lines += _wrapped("it composes: ", " -> ".join(row.composes))
    lines += _wrapped("what a green run proves: ", row.proves)
    lines += _wrapped("when it runs: ", row.when)
    lines += _wrapped("roughly its cost: ", row.cost)
    lines += _wrapped(
        "smallest honest fix: ",
        "the red is in a part, so read its own entry: "
        + ", ".join(f"`make explain ARGS={part}`" for part in row.composes),
    )
    return "\n".join(lines)


def render_non_gate(row: explain_targets.NonGate) -> str:
    """The full answer for a declared non-gate: what it does, and why it decides nothing.

    This is the answer the census buys: a target with no entry used to say "no gate or rule
    id", which reads as a defect in the catalogue rather than a decision somebody made.
    """
    lines = [f"{row.target} ({explain_targets.NON_GATE})", ""]
    lines += _wrapped("what it does: ", row.does)
    lines += _wrapped("why it is not a gate: ", row.because)
    lines += _wrapped(
        "where the decision lives: ",
        "scripts/explain_non_gates.py - one line per declared non-gate, so the census in "
        "`make explain` counts it as classified rather than forgotten",
    )
    return "\n".join(lines)


def render_map() -> str:
    """One line per gate, grouped by kind, with the log rules each gate owns indented below.

    Core entries and aliases get a row; the declared non-gates get one line of names, because a
    reader looks for a gate by name and finds a recipe the same way (`ARGS=<target>` answers).
    """
    titles = {
        "make": "# make targets: the gates you can run yourself",
        "ci": "# CI-only steps: no local target, the command is in `make explain ARGS=<id>`",
        "tool": "# the tool the gates run through: no target of its own, and 2 is not just 'red'",
        "prep": "# prerequisites: they prepare a gate rather than judge the product",
        "other": "# gates of a kind this renderer did not expect",
    }
    lines = [
        "# what each gate proves, roughly what it costs, and when it runs",
        "# what to run first: `make search TERM=<pattern>` (where is this string?) · "
        "`make cost CMD='pytest …' ARGS='--cap <MB>'` (will this run kill the machine?) · "
        "`make verdict` (is this red mine?) · `make lanes CLAIM=<file> LANE=<lane>` (who else is "
        "editing it?) · `make explain ARGS=<gate>` (why is it red?)",
        "# `make explain ARGS=<id>`: the failure it prevents, the false causes, the fix",
        '# `make explain ARGS="--from-log <path>"`: every rule, code and count a saved log has',
        "# `make explain ARGS=--list`: id<TAB>kind (or id<TAB>rule), sorted, for another tool",
        "# exit codes, because 2 means three different things in this repository:",
        *render_exits(explain_gates.EXIT_CODES, prefix="#   ", mark="#"),
        "",
    ]
    known = ("make", "ci", "tool", "prep")
    for kind in (*known, "other"):
        group = [
            gate
            for gate in explain_gates.GATES
            if (gate.kind if gate.kind in known else "other") == kind
        ]
        if not group:
            continue
        lines.append(titles[kind])
        for gate in sorted(group, key=lambda gate: gate.id):
            lines.append(f"{gate.id}\t{gate.proves}\t{gate.cost}\t{gate.when}")
            owned = [
                signature.id
                for signature in sorted(explain_shapes.SIGNATURES, key=lambda sig: sig.rank)
                if signature.gate == gate.id
            ]
            if owned:
                lines.append(f"  reads from a log: {', '.join(owned)}")
        lines.append("")
    lines.append("# aliases: no verdict of their own, they run other entries")
    for row in sorted(explain_targets.ALIASES, key=lambda row: row.target):
        lines.append(f"{row.target}\t{row.proves}\t{row.cost}\t{row.when}")
    lines.append("")
    lines.append(
        "# declared non-gates (classified, not forgotten; every target has a decision): "
        + ", ".join(sorted(row.target for row in explain_targets.NON_GATES))
    )
    return "\n".join(lines)


_ROOT = Path(__file__).resolve().parents[1]


def restates(gate: explain_gates.Gate) -> bool:
    """True when a `decision` describes the tool instead of naming a call.

    Three shapes, taken from the catalogue's weakest entries: it opens by asking whether
    the tool passed, it names no second action anyone could take instead, or it is too
    short to hold two calls. The last two are what separate "the generated client matches
    the app" - a description - from "regenerate the client, or hand-edit it".
    """
    text = gate.decision.strip()
    if any(re.match(pattern, text.lower()) for pattern in explain_gates.RESTATEMENTS):
        return True
    if f" {text.lower()} ".find(" or ") < 0:
        return True
    return len(text.split()) < 5


def _make_targets() -> set[str] | None:
    """Every name `make` accepts, or None if the Makefile cannot be read.

    The parser is `scripts/explain_targets.makefile_targets`, one owner for what a target is:
    a census whose idea of "a target" differs from the guard that must stay 0 is two answers
    to one question. None is not an empty set: a count nobody took must not print as "no
    drift".
    """
    try:
        text = (_ROOT / "Makefile").read_text(errors="replace")
    except OSError:
        return None
    return set(explain_targets.makefile_targets(text))


def render_census(
    gates: tuple[explain_gates.Gate, ...] | None = None,
    retire: tuple[explain_gates.Retire, ...] | None = None,
) -> tuple[int, str]:
    """The audit of the field: how many entries name a decision, and which cannot.

    Green requires every entry measured and passing: a blank or restating `decision` is a
    gate nobody argued to keep, and it exits 3 rather than letting the field rot. A
    `RETIRE` entry is answered, not failing - its cost is printed until the owner acts.
    The target line is a census for the reader, never a gate: a target is a gate, an alias, or
    a declared non-gate, and the number that must stay 0 is the last one - the targets nobody
    decided about. That count cannot turn this green or red (a recipe is not a gate), which is
    why `scripts/tests/test_explain_targets.py` is the guard that keeps it at 0.

    Nothing measured is not green: a catalogue with no entries exits 3.
    """
    gates = explain_gates.GATES if gates is None else gates
    retire = explain_gates.RETIRE if retire is None else retire
    ids = {gate.id for gate in gates}
    declared = {entry.id: entry for entry in retire if entry.id in ids}
    failing = [gate for gate in gates if restates(gate) and gate.id not in declared]
    named = len(gates) - len(failing) - len(declared)
    lines = ["# the census of this catalogue (exit 3 when an entry cannot say it):"]
    targets = _make_targets()
    if targets is None:
        lines.append("# target drift unknown: the Makefile is not readable")
    else:
        counted = explain_targets.census(sorted(targets), ids)
        lines.append(
            f"# {len(gates)} gates catalogued; {counted.line()}"
            " - the last number is the drift, and a target nobody decided is invisible here"
        )
    lines.append(
        f"# {named} of {len(gates)} name the decision they change;"
        f" {len(declared)} declare no call of their own"
    )
    for entry in declared.values():
        lines += _wrapped(f"#   {entry.id}: ", f"{entry.why} ({entry.cost})")
    for gate in failing:
        said = gate.decision.strip() or "nothing"
        lines.append(f"#   {gate.id} cannot say it: {said!r}")
    if not gates:
        lines.append("# no gate measured: this census has nothing to pass")
        return 3, "\n".join(lines)
    return (3 if failing else 0), "\n".join(lines + explain_targets.census_tail_lines())


def render_listing() -> str:
    """`id<TAB>kind` per gate and `id<TAB>rule` per log rule, sorted: what to key on."""
    rows = [(gate.id, gate.kind) for gate in explain_gates.GATES]
    rows += [(signature.id, "rule") for signature in explain_shapes.SIGNATURES]
    return "\n".join(f"{name}\t{kind}" for name, kind in sorted(rows))


def render_unknown_id(name: str) -> str:
    """A typo teaches: name what is known, gates first and log rules second."""
    gates = sorted(gate.id for gate in explain_gates.GATES)
    rules = sorted(signature.id for signature in explain_shapes.SIGNATURES)
    declared = sorted(row.target for row in explain_targets.NON_GATES)
    return "\n".join(
        [
            f"no gate or rule id {name!r} in scripts/explain_gates.py or scripts/explain_shapes.py",
            "",
            "gate ids: " + ", ".join(gates),
            "log-rule ids (what `--from-log` prints): " + ", ".join(rules),
            "aliases: " + ", ".join(row.target for row in explain_targets.ALIASES),
            "declared non-gates (answerable too): " + ", ".join(declared),
        ]
    )


def render_from_log(path: str, hits: list[Hit], show_all: bool = False) -> str:
    """Every rule this log contains, worst first, every code counted, then its gate's answer."""
    if not hits:
        return "\n".join(
            [
                f"no known gate signature in {path}",
                "",
                "Every signature this tool reads is a `SIGNATURES` entry in",
                "scripts/explain_shapes.py. Add the shape your log shows: one regex over the",
                "escape-stripped text, with the gate it belongs to, then run",
                "`make explain ARGS=<that-gate>`. Do not add a signature that",
                "matches a green log: a false hit is worse than the silence it replaces.",
                "",
                "Known signatures: "
                + ", ".join(signature.id for signature in explain_shapes.SIGNATURES),
            ]
        )
    blocks: list[str] = []
    for hit in hits:
        matches = "1 match" if hit.count == 1 else f"{hit.count} matches"
        if hit.unit == "line":
            distinct = ""
        else:
            unit = hit.unit if len(hit.found) == 1 else f"{hit.unit}s"
            distinct = f" ({len(hit.found)} distinct {unit})"
        blocks.append(f"# {hit.rule} ({hit.gate}) in {path}: {matches}{distinct}")
        shown = hit.found if show_all else hit.found[:SHOWN]
        blocks += [f"  {code.label}  x{code.count}" for code in shown]
        if len(shown) < len(hit.found):
            blocks.append(f"  ... and {len(hit.found) - len(shown)} more (--all prints them)")
        gate = _gate(hit.gate)
        blocks.append(render_gate(gate) if gate else f"{hit.gate}: no entry in explain_gates.py")
        blocks.append("")
    return "\n".join(blocks)


def _write(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def _read_log(path: str) -> str:
    """A saved log by path, or stdin for '-'. A missing path says so instead of a traceback."""
    if path == "-":
        return sys.stdin.read()
    log = Path(path)
    if not log.is_file():
        raise SystemExit(f"no such log: {path}")
    return log.read_text(errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="explain",
        description="What a red gate is for, what fools you, and the smallest honest fix.",
    )
    parser.add_argument("name", nargs="?", help="a gate id or a log-rule id")
    parser.add_argument(
        "more",
        nargs="*",
        help="extra words: `ruff F401` reaches the id lists instead of dying in argparse",
    )
    parser.add_argument("--list", action="store_true", help="id<TAB>kind|rule, sorted")
    parser.add_argument("--map", action="store_true", help="the whole map, byte for byte")
    parser.add_argument("--from-log", metavar="PATH", help="read a saved log ('-' for stdin)")
    parser.add_argument("--all", action="store_true", help="--from-log: every code, not 8 per rule")
    args = parser.parse_args(argv)

    if args.list:
        _write(render_listing())
        return 0
    if args.from_log is not None:
        hits = scan_log(_read_log(args.from_log))
        _write(render_from_log(args.from_log, hits, show_all=args.all))
        return 0 if hits else 1
    if args.name is None:
        return explain_brief.print_default(args.map, render_map, render_census, _write)

    query = " ".join([args.name, *args.more])
    found = resolve(query)
    if found is None:
        _write(render_unknown_id(query))
        return 2
    if isinstance(found, explain_targets.Alias | explain_targets.NonGate):
        if found.target != query:
            _write(f"# no id named {query!r}; showing {found.target!r}")
        is_alias = isinstance(found, explain_targets.Alias)
        _write(render_alias(found) if is_alias else render_non_gate(found))  # pyrefly: ignore
        return 0
    if found.id != query:
        _write(f"# no id named {query!r}; showing {found.id!r}")
    if isinstance(found, explain_gates.Gate):
        _write(render_gate(found))
        return 0
    gate = _gate(found.gate)
    header = f"# rule {found.id}: {found.proves}\n# it belongs to the gate below\n"
    _write(header + (render_gate(gate) if gate else found.gate))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
