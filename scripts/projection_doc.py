"""The projection doc's census-derived tables and shared cell helpers.

`sections3`/`section4_rows` and the wall-input matrix/also-line are the §3/§4/§6 tables
`scripts/projection_quotes.py` rewrites from `evidence/projection/census.json`. `Rewrite` carries
the document text and names every pattern it cannot find, so the writer refuses rather than blanks.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

#: The wall names, in the order the §6 tables print their columns.
WALLS = ("sabotage", "parameter-proofs", "scenarios", "parity")

FOLD_ROWS = (
    "View `render` functions of the",
    "non-render page formatting",
    "whole file (render 19",
    "`selftest_page.py` render",
    "Tool renderers",
    "total foldable",
)

E2, E3 = "\u2013", "\u2014"
TIMES = "\u00d7"

#: The view rows whose `full_budget_bytes` is the census `byte_baselines` number.
VIEW_BASELINES = {"census": "explain map", "walls": "tip-audit"}


def space(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def range_text(pair: dict[str, int]) -> str:
    return f"{space(pair['min'])}{E2}{space(pair['max'])}"


def stem(module: str) -> str:
    """The §4 label of a module: its short stem, the same rule as `census._view_label`."""
    rel = module.removesuffix(".py")
    parts = rel.split("/")
    if parts[0] == "scripts":
        return "/".join(parts[1:])
    if parts[0] == "harness":
        if len(parts) > 2 and parts[1] in ("core", "bin"):
            return "/".join(parts[2:])
        return "/".join(parts[1:])
    return rel


class Rewrite:
    """The document being rewritten in memory, with every pattern it could not find named."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.misses: list[str] = []

    def sub(self, label: str, pattern: str, repl: Any, *, flags: int = re.M) -> None:
        new, count = re.subn(pattern, repl, self.text, flags=flags)
        if count == 0:
            self.misses.append(f"doc: {label}: no match for {pattern!r}")
            return
        self.text = new

    def line(self, label: str, prefix: str, pattern: str, repl: Any) -> None:
        lines = self.text.split("\n")
        hits = [i for i, line in enumerate(lines) if line.startswith(prefix)]
        if len(hits) != 1:
            self.misses.append(
                f"doc: {label}: expected one row starting {prefix!r}, got {len(hits)}"
            )
            return
        new, count = re.subn(pattern, repl, lines[hits[0]], count=1)
        if count == 0:
            self.misses.append(f"doc: {label}: no match in row {prefix!r} for {pattern!r}")
            return
        lines[hits[0]] = new
        self.text = "\n".join(lines)

    def row(self, label: str, start: str, pattern: str, repl: Any) -> None:
        """Rewrite inside the one line that matches `start` at its beginning."""
        lines = self.text.split("\n")
        hits = [i for i, line in enumerate(lines) if re.match(start, line)]
        if len(hits) != 1:
            self.misses.append(
                f"doc: {label}: expected one row matching {start!r}, got {len(hits)}"
            )
            return
        new, count = re.subn(pattern, repl, lines[hits[0]], count=1)
        if count == 0:
            self.misses.append(f"doc: {label}: no match in row {start!r} for {pattern!r}")
            return
        lines[hits[0]] = new
        self.text = "\n".join(lines)


def section3(orphans: list[dict[str, Any]]) -> str:
    """The three §3 subsections: every orphan row, sorted by module, straight out of the census."""
    kinds = (("view", "named views"), ("one-off", "one-offs"), ("different", "different things"))
    out: list[str] = []
    for cls, heading in kinds:
        rows = sorted((o for o in orphans if o["cls"] == cls), key=lambda o: o["module"])
        out.extend(
            [
                f"### {heading} ({len(rows)})",
                "",
                "| Module | Lines | Found by | Targets | IR read | Why |",
                "|---|---:|---|---|---|---|",
            ]
        )
        for o in rows:
            targets = ", ".join(o["targets"]) or E3
            ir = ", ".join(o["ir"]) or E3
            why = str(o["why"]).replace("|", "\\|")
            out.append(
                f"| `{o['module']}` | {o['lines']} | {o['found_by']} | {targets} | {ir} | {why} |"
            )
        out.append("")
    return "\n".join(out)


def section4_rows(data: dict[str, Any], text: str, misses: list[str]) -> list[str]:
    """The §4 table rows from the census groups, keeping each view's hand-written Reads cell."""
    cells_by_view: dict[str, list[str]] = {}
    header = "| View | Reads | Modules (orphans + tool) | Folded |"
    start = text.find(header)
    if start < 0:
        misses.append(f"doc: §4: table header {header!r} is gone")
        return []
    block = text[start:].split("\n\n", 1)[0].splitlines()
    for line in block[2:]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0]:
            cells_by_view[cells[0].strip("`")] = cells
    entries = {tool["entry"] for tool in data["page_tools"].values()}
    groups = data["view_groups"]["groups"]
    rows = [header, "|---|---|---|---:|"]
    for name, group in groups.items():
        reads = cells_by_view.get(name, [None, None])[1]
        if reads is None:
            if not group["reads"]:
                misses.append(f"doc: §4: view {name!r} has no Reads cell and no census reads")
                continue
            reads = ", ".join(f"`{token}`" for token in group["reads"])
        labels = [
            f"**{label}**" if mod in entries else f"`{label}`"
            for mod, label in zip(group["modules"], group["labels"], strict=True)
        ]
        first_tool = next(
            (i for i, mod in enumerate(group["modules"]) if mod in entries), len(labels)
        )
        if first_tool in (0, len(labels)):
            modules = ", ".join(labels)
        else:
            modules = ", ".join(labels[:first_tool]) + " + " + ", ".join(labels[first_tool:])
        rows.append(f"| `{name}` | {reads} | {modules} | {group['folded']} |")
    return rows


def resolve(token: str, row_tokens: list[str], all_paths: set[str]) -> tuple[str, str]:
    """The wall-matrix token's path, the same resolution the census quote test applies."""
    if "*" in token:
        return "glob", token.split("*")[0]
    candidates = [token]
    for other in row_tokens:
        if "/" in other and other != token:
            candidates.append(str(Path(other).parent / token))
    candidates.extend([f"scripts/{token}", f"harness/core/{token}"])
    for cand in candidates:
        if cand in all_paths:
            return "path", cand
    return "path", token


def is_file_token(name: str) -> bool:
    if "*" in name or name == "Makefile":
        return True
    return Path(name).suffix in (".py", ".toml", ".json", ".jsonl", ".md", ".yaml", ".yml")


def wall_matrix(data: dict[str, Any], text: str, misses: list[str]) -> str:
    """Rewrite the ● marks of the §6 wall-input matrix from `wall_inputs.path_list`."""
    walls = data["wall_inputs"]
    path_sets = {name: set(walls[name]["path_list"]) for name in WALLS}
    all_paths = set().union(*path_sets.values())
    header = "| File a P4 change would touch | sab | parameter | scen | parity |"
    start = text.find(header)
    if start < 0:
        misses.append(f"doc: §6 wall matrix: header {header!r} is gone")
        return text
    tail = text[start:]
    block = tail.split("\n\n", 1)[0]
    lines = block.splitlines()
    out = lines[:2]
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or not cells[0]:
            out.append(line)
            continue
        tokens = [tok for tok in re.findall(r"`([^`]+)`", cells[0]) if is_file_token(tok)]
        if not tokens:
            misses.append(f"doc: §6 wall matrix: row {cells[0]!r} names no file")
            out.append(line)
            continue
        claimed: list[list[str]] = []
        for token in tokens:
            kind, val = resolve(token, tokens, all_paths)
            if kind == "glob":
                actual = [n for n in WALLS if any(p.startswith(val) for p in path_sets[n])]
            else:
                actual = [n for n in WALLS if val in path_sets[n]]
            claimed.append(actual)
        if any(actual != claimed[0] for actual in claimed):
            misses.append(
                f"doc: §6 wall matrix: row {cells[0]!r} groups files with different wall "
                f"sets {claimed} — split the row by hand"
            )
            out.append(line)
            continue
        marks = ["●" if n in claimed[0] else "" for n in WALLS]
        out.append(
            "|" + "|".join(" " + cell + " " if cell else " " for cell in [cells[0], *marks]) + "|"
        )
    return text[:start] + "\n".join(out) + tail[len(block) :]


def also_line(data: dict[str, Any], text: str, misses: list[str]) -> str:
    """Rewrite the wall names on the §6 `Also in wall inputs` line from the census sets."""
    anchor = text.find("Also in wall inputs")
    trap = text.find("**The trap")
    if anchor < 0 or trap < 0 or trap < anchor:
        misses.append("doc: §6: `Also in wall inputs` or `**The trap` marker is gone")
        return text
    block = text[anchor:trap]
    head, sep, body = block.partition(":")
    if not sep:
        misses.append("doc: §6: `Also in wall inputs` lost its colon")
        return text
    walls = data["wall_inputs"]
    path_sets = {name: set(walls[name]["path_list"]) for name in WALLS}
    parts: list[str] = []
    for segment in body.split(";"):
        lhs, arrow, rhs = segment.partition("→")
        if not arrow:
            misses.append(f"doc: §6 also-line: segment without →: {segment.strip()[:60]!r}")
            parts.append(segment)
            continue
        files = re.findall(r"`([^`]+)`", lhs)
        if not files:
            misses.append(f"doc: §6 also-line: segment names no file: {lhs.strip()[:60]!r}")
            parts.append(segment)
            continue
        sets = [[n for n in WALLS if mod in path_sets[n]] for mod in files]
        if any(actual != sets[0] for actual in sets):
            misses.append(
                f"doc: §6 also-line: {files} have different wall sets {sets} — split by hand"
            )
            parts.append(segment)
            continue
        trailing = rhs[len(rhs.rstrip()) :]
        leading = rhs[: len(rhs) - len(rhs.lstrip())]
        middle = rhs[len(leading) : len(rhs) - len(trailing)]
        punct = middle[-1] if middle.endswith((".", ";", ",")) else ""
        names = " + ".join(sets[0]) if sets[0] else "none"
        parts.append(f"{lhs}{arrow}{leading}{names}{punct}{trailing}")
    return text[:anchor] + head + sep + ";".join(parts) + text[trap:]


def split_cells(line: str) -> list[str]:
    """Split a Markdown table line into raw cells, keeping each cell's surrounding spaces."""
    return line.split("|")


def lead(cell: str, value: int) -> str:
    """Replace the leading integer of a cell, keeping the padding and any trailing prose."""
    new, count = re.subn(r"\d(?:[\d ]*\d)?", space(value), cell, count=1)
    if count == 0:
        raise ValueError(cell)
    return new


def rewrite_view(text: str, base: dict[str, Any]) -> tuple[str, list[str]]:
    """Rewrite the census-pinned `full_budget_bytes` rows; return the text and its misses."""
    lines = text.split("\n")
    misses: list[str] = []
    current = ""
    seen: set[str] = set()
    for i, line in enumerate(lines):
        name_match = re.search(r'\bname="([a-z-]+)"', line)
        if name_match:
            current = name_match.group(1)
        budget = re.match(r"^(\s*full_budget_bytes=)(\d+)(,\s*)$", line)
        if budget and current in VIEW_BASELINES:
            key = VIEW_BASELINES[current]
            value = base[key]
            if not isinstance(value, int):
                misses.append(f"view.py: census baseline {key!r} is not an int")
                continue
            lines[i] = f"{budget.group(1)}{value}{budget.group(3)}"
            seen.add(current)
    for name in VIEW_BASELINES:
        if name not in seen:
            misses.append(f"view.py: no full_budget_bytes row for view {name!r}")
    return "\n".join(lines), misses


def load_census(root: Path, rel: str) -> Any:
    """The census document, or None after naming why it could not be read."""
    try:
        return json.loads((root / rel).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"projection-quotes: REFUSED — cannot read {rel}: {exc}", file=sys.stderr)
        return None
