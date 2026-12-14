"""`make explain`: what a red gate is for, and the smallest honest fix.

    make explain                          # one line per gate: proves, cost, when it runs
    make explain ARGS=<gate-or-rule-id>   # what it prevents, the causes, the fix, the command
    make explain ARGS="--from-log <path>"  # only the rules a saved pytest/gate log contains
    make explain ARGS=--list              # machine-readable: id<TAB>kind, sorted

(make eats a bare `--flag` or an unknown word before the recipe sees it, so an
argument goes through ARGS - the same shape `make reel ARGS=...` uses. The script
takes the flags directly: `uv run python scripts/explain.py --list`.)

The facts - every gate, every log signature, every classification of a CI step -
live in `scripts/explain_gates.py`. This module only reads them, so there is no
second copy of the catalogue to drift.

The log reader strips ANSI and OSC-8 escapes first: colour in a saved ruff log
once defeated a line regex and made a red tree read as clean (commit 9e4ea688),
and the stripper that fix produced is reused here rather than written again.

Exit codes: 0 explained; 1 a log with no known signature (it says so rather than
staying silent); 2 an id this catalogue does not know.
"""

from __future__ import annotations

import argparse
import re
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

import explain_gates  # pyrefly: ignore[missing-import]
from static_delta import ANSI  # pyrefly: ignore[missing-import]


@dataclass(frozen=True)
class Hit:
    """One rule a saved log contained, and the line that proves it."""

    rule: str
    gate: str
    rank: int
    evidence: str


def strip_escapes(text: str) -> str:
    """ANSI colour and OSC-8 hyperlinks out: a parser reads the words, not the paint."""
    return ANSI.sub("", text)


def scan_log(text: str) -> list[Hit]:
    """The rules this log contains, worst first, one hit per rule."""
    clean = strip_escapes(text)
    lines = clean.splitlines()
    hits: list[Hit] = []
    for signature in explain_gates.SIGNATURES:
        match = re.search(signature.pattern, clean)
        if match is None:
            continue
        # After the leading whitespace: `^\s*FAIL` starts on a blank line before the FAIL.
        content = match.start() + len(match.group(0)) - len(match.group(0).lstrip())
        line_number = clean.count("\n", 0, content)
        hits.append(
            Hit(
                rule=signature.id,
                gate=signature.gate,
                rank=signature.rank,
                evidence=lines[line_number].strip(),
            )
        )
    return sorted(hits, key=lambda hit: hit.rank)


def classify_run(run: str) -> str | None:
    """The gate a CI step belongs to, SETUP if it is declared setup, None if nobody decided."""
    flat = " ".join(run.split())
    for rule in explain_gates.STEP_RULES:
        if re.search(rule.pattern, flat):
            return rule.result
    return None


def explained_ids() -> tuple[str, ...]:
    """Every id this catalogue answers for: gate ids and log-rule ids."""
    ids = {gate.id for gate in explain_gates.GATES}
    ids |= {signature.id for signature in explain_gates.SIGNATURES}
    return tuple(sorted(ids))


def _gate(gate_id: str) -> explain_gates.Gate | None:
    for gate in explain_gates.GATES:
        if gate.id == gate_id:
            return gate
    return None


def _signature(rule_id: str) -> explain_gates.Signature | None:
    for signature in explain_gates.SIGNATURES:
        if signature.id == rule_id:
            return signature
    return None


def _wrapped(prefix: str, text: str) -> list[str]:
    """One labelled field, wrapped to 88 columns with the label indented to match."""
    return textwrap.wrap(text, width=88, initial_indent=prefix, subsequent_indent=" " * len(prefix))


def render_gate(gate: explain_gates.Gate) -> str:
    """The full answer for one gate: what it prevents, what fools you, the fix, the command."""
    lines = [f"{gate.id} ({gate.kind})", ""]
    lines += _wrapped("what a green run proves: ", gate.proves)
    lines += _wrapped("when it runs: ", gate.when)
    lines += _wrapped("roughly its cost: ", gate.cost)
    lines += _wrapped(f"the failure it prevents ({gate.sha}): ", gate.prevents)
    lines.append("common false causes:")
    lines += [f"  - {cause}" for cause in gate.causes]
    lines += _wrapped("smallest honest fix: ", gate.fix)
    lines += _wrapped("reproduce locally: ", gate.reproduce)
    return "\n".join(lines)


def render_map() -> str:
    """One line per gate, grouped by kind, with the log rules each gate owns indented below."""
    titles = {
        "make": "# make targets: the gates you can run yourself",
        "ci": "# CI-only steps: no local target, the command is in `make explain ARGS=<id>`",
        "prep": "# prerequisites: they prepare a gate rather than judge the product",
        "other": "# gates of a kind this renderer did not expect",
    }
    lines = [
        "# what each gate proves, roughly what it costs, and when it runs",
        "# `make explain ARGS=<id>`: the failure it prevents, the false causes, the fix",
        '# `make explain ARGS="--from-log <path>"`: only the rules a saved log contains',
        "# `make explain ARGS=--list`: id<TAB>kind, sorted, for another tool to key on",
        "",
    ]
    known = ("make", "ci", "prep")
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
                for signature in sorted(explain_gates.SIGNATURES, key=lambda sig: sig.rank)
                if signature.gate == gate.id
            ]
            if owned:
                lines.append(f"  reads from a log: {', '.join(owned)}")
        lines.append("")
    return "\n".join(lines)


def render_listing() -> str:
    """`id<TAB>kind` per gate, sorted: the shape another agent can key on."""
    return "\n".join(
        f"{gate.id}\t{gate.kind}" for gate in sorted(explain_gates.GATES, key=lambda gate: gate.id)
    )


def render_unknown_id(name: str) -> str:
    """A typo teaches: name what is known, gates first and log rules second."""
    gates = sorted(gate.id for gate in explain_gates.GATES)
    rules = sorted(signature.id for signature in explain_gates.SIGNATURES)
    return "\n".join(
        [
            f"no gate or rule id {name!r} in scripts/explain_gates.py",
            "",
            "gate ids: " + ", ".join(gates),
            "log-rule ids (what `--from-log` prints): " + ", ".join(rules),
        ]
    )


def render_from_log(path: str, hits: list[Hit]) -> str:
    """Only the rules this log contains, worst first, each with its gate's full answer."""
    if not hits:
        return "\n".join(
            [
                f"no known gate signature in {path}",
                "",
                "Every signature this tool reads is a `SIGNATURES` entry in",
                "scripts/explain_gates.py. Add the shape your log shows: one regex over the",
                "escape-stripped text, with the gate it belongs to, then run",
                "`make explain ARGS=<that-gate>`. Do not add a signature that",
                "matches a green log: a false hit is worse than the silence it replaces.",
                "",
                "Known signatures: "
                + ", ".join(signature.id for signature in explain_gates.SIGNATURES),
            ]
        )
    blocks: list[str] = []
    for hit in hits:
        gate = _gate(hit.gate)
        blocks.append(f"# {hit.rule} in {path}: {hit.evidence}")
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
    parser.add_argument("--list", action="store_true", help="id<TAB>kind per gate, sorted")
    parser.add_argument("--from-log", metavar="PATH", help="read a saved log ('-' for stdin)")
    args = parser.parse_args(argv)

    if args.list:
        _write(render_listing())
        return 0
    if args.from_log is not None:
        hits = scan_log(_read_log(args.from_log))
        _write(render_from_log(args.from_log, hits))
        return 0 if hits else 1
    if args.name is None:
        _write(render_map())
        return 0

    gate = _gate(args.name)
    if gate is not None:
        _write(render_gate(gate))
        return 0
    signature = _signature(args.name)
    if signature is not None:
        found = _gate(signature.gate)
        header = f"# rule {signature.id}: {signature.proves}\n# it belongs to the gate below\n"
        _write(header + (render_gate(found) if found else signature.gate))
        return 0
    _write(render_unknown_id(args.name))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
