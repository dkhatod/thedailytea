"""The catalogue: one deterministic, reversible break per interesting node in a module.

Split out of `mutation_probe.py` so each file has one job — this one *finds* the breaks and knows
nothing about tests, pytest or the lake; the probe runs them and judges them. The break is a pair of
character offsets into the source plus the text it replaces, so two breaks in one expression never
interact and putting the file back is the original bytes rather than a checkout.

`ast` says which nodes are interesting; `tokenize` says exactly where their operators are. That
division is what keeps an edit on the operator itself (`<` -> `<=`) instead of on a substring that
happens to appear twice on the line.
"""

from __future__ import annotations

import ast
import bisect
import io
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass

KINDS = ("cmp", "bool", "negate", "early-return", "literal", "minmax", "await")
FLIPS = {"<": "<=", "<=": "<", ">": ">=", ">=": ">", "==": "!=", "!=": "=="}
SWAPS = {"and": "or", "or": "and"}
EXTREMES = {"max": "min", "min": "max"}


@dataclass(frozen=True)
class Mutation:
    """One break: the exact span it replaces, the text it replaces, and what it becomes."""

    ident: str
    kind: str
    line: int
    start: int
    end: int
    old: str
    new: str
    context: str

    @property
    def note(self) -> str:
        return f"{_flat(self.old)} -> {_flat(self.new)}"


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- the catalogue: deterministic mutations over one module's source -------------------------


def _line_offsets(lines: Sequence[str]) -> list[int]:
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    return offsets


def _char_col(line: str, byte_col: int) -> int | None:
    """`ast` columns are UTF-8 bytes, tokenize's are characters; None on a split character."""
    try:
        return len(line.encode("utf-8")[:byte_col].decode("utf-8"))
    except UnicodeDecodeError:
        return None


def _span(lines: Sequence[str], offsets: Sequence[int], node: ast.AST) -> tuple[int, int] | None:
    start_row, end_row = getattr(node, "lineno", None), getattr(node, "end_lineno", None)
    if start_row is None or end_row is None or end_row > len(lines):
        return None
    start_col = _char_col(lines[start_row - 1], node.col_offset)  # type: ignore[attr-defined]
    end_col = _char_col(lines[end_row - 1], node.end_col_offset)  # type: ignore[attr-defined]
    if start_col is None or end_col is None:
        return None
    return offsets[start_row - 1] + start_col, offsets[end_row - 1] + end_col


def _tokens(source: str) -> list[tuple[int, int, int, str]]:
    """(start, end, row, text) for every token, positioned in characters like the spans above."""
    lines = source.splitlines(keepends=True)
    offsets = _line_offsets(lines)
    found = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type in {tokenize.OP, tokenize.NAME} and not token.start[0] > len(lines):
            start = offsets[token.start[0] - 1] + token.start[1]
            end = offsets[token.end[0] - 1] + token.end[1]
            found.append((start, end, token.start[0], token.string))
    return found


def mutations(source: str) -> tuple[Mutation, ...]:
    """Every break this module knows how to make, in one deterministic order.

    A mutation is an edit, not a rewrite: `old` is `source[start:end]` and `new` replaces exactly
    that, so two mutations in the same expression never interact and restore is the original text.
    """
    lines = source.splitlines(keepends=True)
    offsets = _line_offsets(lines)
    tree = ast.parse(source)
    tokens = _tokens(source)
    edits: list[tuple[int, int, str, str]] = []

    def span(node: ast.AST) -> tuple[int, int] | None:
        return _span(lines, offsets, node)

    for node in ast.walk(tree):
        # Plain `if`s, not `elif`: an `If` node carries two breaks (its condition and an early
        # return), and an `elif` chain here silently drops the second one.
        if isinstance(node, (ast.If, ast.While)) and (where := span(node.test)):
            edits.append((where[0], where[1], "negate", f"not ({source[where[0] : where[1]]})"))
        if isinstance(node, ast.If) and len(node.body) == 1:
            body = node.body[0]
            if isinstance(body, ast.Return) and (where := span(body)):
                edits.append((where[0], where[1], "early-return", "pass"))
        if isinstance(node, ast.Compare) and (where := span(node)):
            for start, end, _row, text in tokens:
                if where[0] <= start < end <= where[1] and text in FLIPS:
                    edits.append((start, end, "cmp", FLIPS[text]))
        elif isinstance(node, ast.BoolOp) and (where := span(node)):
            for start, end, _row, text in tokens:
                if where[0] <= start < end <= where[1] and text in SWAPS:
                    edits.append((start, end, "bool", SWAPS[text]))
        elif isinstance(node, ast.Constant) and type(node.value) is int and (where := span(node)):
            # `True` is an int in Python; `1_000` is not `repr(1000)`. Both are left alone.
            if source[where[0] : where[1]] == repr(node.value):
                edits.append((where[0], where[1], "literal", repr(node.value + 1)))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in EXTREMES and (where := span(node.func)):
                edits.append((where[0], where[1], "minmax", EXTREMES[node.func.id]))
        elif isinstance(node, ast.Await) and (where := span(node)) and (value := span(node.value)):
            edits.append((where[0], where[1], "await", source[value[0] : value[1]]))

    seen: set[tuple[int, int, str]] = set()
    ordered = sorted(
        (one for one in edits if one[1] > one[0] and one[0] <= one[1] <= len(source)),
        key=lambda one: (one[0], one[2], one[3]),
    )
    unique: list[tuple[int, int, str, str]] = []
    for start, end, kind, new in ordered:
        if source[start:end] == new or (start, end, kind) in seen:
            continue
        seen.add((start, end, kind))
        unique.append((start, end, kind, new))

    ordinals: dict[str, int] = {}
    made: list[Mutation] = []
    for start, end, kind, new in unique:
        # `start` is always inside the source (zero-length edits are filtered above), so the index
        # bisect returns is already the 1-based line number of the mutation.
        line = bisect.bisect_right(offsets, start)
        ordinal = ordinals.get(f"{kind}@{line}", 0)
        ordinals[f"{kind}@{line}"] = ordinal + 1
        made.append(
            Mutation(
                ident=f"{kind}@{line}#{ordinal}",
                kind=kind,
                line=line,
                start=start,
                end=end,
                old=source[start:end],
                new=new,
                context=lines[line - 1].rstrip() if lines else "",
            )
        )
    return tuple(made)


def subsample(catalogue: Sequence[Mutation], limit: int) -> tuple[Mutation, ...]:
    """A stable, kind-spanning prefix: the same limit always measures the same mutants.

    Round-robin over kinds, so a small `--max` still exercises every kind of break instead of the
    first n comparisons in the file.
    """
    buckets: dict[str, list[Mutation]] = {kind: [] for kind in KINDS}
    for one in catalogue:
        buckets.setdefault(one.kind, []).append(one)
    chosen: list[Mutation] = []
    depth = 0
    while len(chosen) < limit:
        added = False
        for kind in buckets:
            if len(chosen) >= limit:
                break
            if depth < len(buckets[kind]):
                chosen.append(buckets[kind][depth])
                added = True
        if not added:
            break
        depth += 1
    return tuple(chosen)
