"""What, if anything, makes one queued test redundant with another.

A strict-subset or equal kill-set is **not** a redundancy warrant. The five committed maps judged
46 mutants, four of which are killed incidentally by 9-90 tests: unrelated tests share a kill-set
by both passing one generic validation path. At the prune-2 tip all 146 `redundant` rows (134 with
a load-bearing replacement, 12 in chains) rested on that shadow, and their named replacements
asserted other behaviour and would not catch the row's break.

The only mechanical warrant kept is a **body twin**: identical canonical AST body and identical
kill-set, with the keeper chosen by known-and-lower cost (an unknown cost is not a cheap cost). A
kill-set shadow is returned as a candidate lead for `unseen`, never as a warrant.
"""

from __future__ import annotations

import ast
import copy
import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path

from value_signals import ROOT  # pyrefly: ignore[missing-import]


def file_of(nodeid: str) -> str:
    """The test file a nodeid names."""
    return nodeid.split("::", 1)[0]


def body_signatures(tests: Sequence[Path], nodeids: Sequence[str]) -> dict[str, str]:
    """nodeid -> digest of a non-parametrised test body, with identical helpers canonicalised.

    Docstrings are dropped, and a call to a module-level helper is replaced by the digest of that
    helper's own body, so `measure(png(smooth()))` and `measure(png(photograph_like()))` are the
    same body when the two helpers are. A parametrised nodeid is skipped: its cases share one
    body by construction, not by duplication. Unreadable or absent files yield no signature, never
    a guessed one.
    """
    wanted: dict[str, list[tuple[str, str]]] = {}
    for nodeid in nodeids:
        if "[" in nodeid:
            continue
        file, sep, name = nodeid.partition("::")
        if not sep or not name.startswith("test"):
            continue
        wanted.setdefault(file, []).append((nodeid, name))
    found: dict[str, str] = {}
    for file, rows in wanted.items():
        path = _source_for(file, tests)
        if path is None:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, SyntaxError):
            continue
        found.update(_file_signatures(tree, rows))
    return found


def _file_signatures(tree: ast.Module, rows: Sequence[tuple[str, str]]) -> dict[str, str]:
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    helpers = {name: node for name, node in functions.items() if not name.startswith("test")}
    digests: dict[tuple[str, frozenset[str]], str] = {}

    def digest(name: str, seen: frozenset[str]) -> str:
        key = (name, seen)
        if key in digests:
            return digests[key]
        node = functions[name]
        available = {one: body for one, body in helpers.items() if one not in seen}
        body = list(node.body)
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            body = body[1:]

        class Canon(ast.NodeTransformer):
            def visit_Call(self, node: ast.Call) -> ast.AST:
                self.generic_visit(node)
                if isinstance(node.func, ast.Name) and node.func.id in available:
                    found_id = node.func.id
                    node.func = ast.Name(
                        id=f"__body_{digest(found_id, seen | {found_id})}", ctx=ast.Load()
                    )
                return node

        canon = Canon()
        statements = [copy.deepcopy(canon.visit(stmt)) for stmt in body]
        dumped = ast.dump(node.args, include_attributes=False) + "".join(
            ast.dump(stmt, include_attributes=False) for stmt in statements
        )
        value = hashlib.sha256(dumped.encode()).hexdigest()[:16]
        digests[key] = value
        return value

    return {nodeid: digest(name, frozenset()) for nodeid, name in rows if name in functions}


def _source_for(file: str, tests: Sequence[Path]) -> Path | None:
    for base in (ROOT, *tests):
        candidate = base / file
        if candidate.is_file():
            return candidate
    return None


def redundancy(
    nodeid: str,
    shared: Mapping[str, frozenset[str]],
    measured: set[str],
    costs: Mapping[str, float],
    bodies: Mapping[str, str],
) -> tuple[str, bool, str]:
    """(redundancy warrant, is-keeper, candidate lead).

    `warrant` is non-empty only for a body twin. `candidate` is a kill-set shadow (a strict
    superset or a same-kill-set test with a different body) that a reader may inspect first; it
    never classifies the row as redundant on its own.
    """
    mine = shared.get(nodeid, frozenset())
    if not mine:
        return "", False, ""
    body = bodies.get(nodeid)
    twins = sorted(
        other
        for other, theirs in shared.items()
        if other != nodeid
        and file_of(other) in measured
        and theirs == mine
        and body is not None
        and bodies.get(other) == body
    )
    if twins:
        group = sorted({nodeid, *twins})
        keeper = sorted(
            group, key=lambda one: (costs.get(one) is None, costs.get(one) or 0.0, one)
        )[0]
        if keeper == nodeid:
            return (
                f"twin-keeper of {len(mine)} identical kill(s): {', '.join(twins)}",
                True,
                "",
            )
        return f"twin: same {len(mine)} kill(s) and identical body as {keeper}", False, ""
    candidates = sorted(
        other
        for other, theirs in shared.items()
        if other != nodeid and file_of(other) in measured and mine <= theirs
    )
    if not candidates:
        return "", False, ""
    other = candidates[0]
    more = " and more" if mine < shared[other] else ""
    return (
        "",
        False,
        f"candidate replacement only: {other} kills all {len(mine)} of its mutants{more}"
        " -- a kill-set shadow is a lead, not proof it catches the same break",
    )
