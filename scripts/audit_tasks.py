"""Audit task files against evidence discipline: does every claim name a probe that exists?

Two claim shapes are accepted, because 247 task files predate the table:

    ## Claims
    - kind: command_ran          # structured, machine-readable
      command: make verify-fast
      result: green

    ## Claims
    | claim | probe | result | not proved |     # the table a new task uses
    |---|---|---|---|
    | no page is taller than its box | `manifest.py` | 0 over | phone at 375 |

What is checked, per claim:
    file_exists      the path is present
    command_ran      a command and a result are present
    gate_passed      a command and a result that is green/passed/exit 0
    criterion_met    a criterion and some evidence
    table row        probe and result are present; a probe that looks like a path exists

The task is reported when a claim fails to name its probe, when `## Claims` or
`## Verification` is empty, when an `## Artifacts` path does not exist, or when the file never
says what is **not** proved. Exit is non-zero when a task at READY_FOR_REVIEW or DONE fails, so a
legacy task in progress does not block work.

    python scripts/audit_tasks.py            # every task, reported, exit 0 (advisory)
    python scripts/audit_tasks.py --strict   # exit 1 when a terminal-status task has a problem
    python scripts/audit_tasks.py --quiet    # summary line only
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "harness" / "tasks"
TERMINAL = {"READY_FOR_REVIEW", "DONE", "MERGED", "BLOCKED"}
GREEN = re.compile(r"\b(green|passed|pass\b|exit 0|ok\b|clean)", re.I)
PATHLIKE = re.compile(r"[`\"']?([\w./-]+\.(?:py|md|json|ts|js|svelte|mjs|toml|yaml|yml))[`\"']?")


def section(text: str, name: str) -> str:
    match = re.search(rf"^##\s+{name}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return (match.group(1) if match else "").strip()


def bullets(block: str) -> list[str]:
    return [line.strip() for line in block.splitlines() if line.strip().startswith("-")]


def field(block: str, name: str) -> str:
    match = re.search(rf"^\s*(?:-\s*)?{name}:\s*(.+)$", block, re.M)
    return match.group(1).strip().strip("\"'") if match else ""


def check_structured(block: str) -> list[str]:
    """One bullet group per claim, `- kind:` starting a new one."""
    problems: list[str] = []
    claims = re.split(r"\n(?=\s*-\s*kind:)", "\n" + block)
    for claim in claims:
        claim = claim.strip()
        if "kind:" not in claim:
            continue
        kind = field(claim, "kind")
        label = claim.splitlines()[0].strip("- ").strip() or kind
        if kind == "file_exists":
            path = field(claim, "path")
            if not path:
                problems.append(f"{label}: no path")
            elif not (ROOT / path).exists():
                problems.append(f"{label}: path does not exist ({path})")
        elif kind == "command_ran":
            if not field(claim, "command"):
                problems.append(f"{label}: no command")
            if not field(claim, "result"):
                problems.append(f"{label}: no result recorded")
        elif kind == "gate_passed":
            result = field(claim, "result")
            if not result:
                problems.append(f"{label}: no result recorded")
            elif not GREEN.search(result):
                problems.append(f"{label}: gate result does not read as a pass ({result[:40]})")
        elif kind == "criterion_not_met":
            if not field(claim, "criterion"):
                problems.append(f"{label}: no criterion")
        elif kind == "criterion_met":
            if not field(claim, "criterion"):
                problems.append(f"{label}: no criterion")
            if not field(claim, "evidence"):
                problems.append(f"{label}: no evidence")
        else:
            problems.append(f"{label}: unknown kind {kind!r}")
    return problems


def check_table(block: str) -> list[str]:
    """Rows of `| claim | probe | result | not proved |`."""
    problems: list[str] = []
    rows = [line for line in block.splitlines() if line.strip().startswith("|")]
    if len(rows) < 3:
        return problems  # not a table; the structured check owns this file
    for row in rows[2:]:
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if len(cells) < 3 or not any(cells):
            continue
        claim, probe, result = cells[0], cells[1], cells[2]
        if not claim:
            continue
        if not probe:
            problems.append(f"{claim[:50]}: no probe")
        if not result:
            problems.append(f"{claim[:50]}: no result")
        for candidate in PATHLIKE.findall(probe):
            if not (ROOT / candidate).exists() and "/" in candidate:
                problems.append(f"{claim[:50]}: probe path does not exist ({candidate})")
    return problems


def audit(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    status = re.search(r"^status:\s*(\S+)", text, re.M)
    status = status.group(1) if status else "UNKNOWN"
    claims, verification = section(text, "Claims"), section(text, "Verification")
    artifacts = section(text, "Artifacts")
    problems: list[str] = []
    if not claims:
        problems.append("no ## Claims section")
    else:
        problems += check_structured(claims) + check_table(claims)
    if not verification:
        problems.append("no ## Verification section")
    for line in bullets(artifacts):
        for candidate in PATHLIKE.findall(line):
            # a bare filename names a file somewhere in the repo, not a repo-relative path
            if "/" in candidate and not (ROOT / candidate).exists():
                problems.append(f"artifact does not exist: {candidate}")
    if "not proved" not in text.lower() and "not_proved" not in text.lower():
        problems.append("never says what is not proved")
    return {"task": path.name, "status": status, "problems": problems}


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    quiet = "--quiet" in argv
    files = sorted(p for p in TASKS.rglob("*.md") if p.name != "TEMPLATE.md")
    rows = [audit(p) for p in files]
    failing = [r for r in rows if r["problems"] and (not strict or r["status"] in TERMINAL)]
    for row in failing:
        print(f"\n{row['task']}  [{row['status']}]")
        for problem in row["problems"]:
            print(f"  - {problem}")
    total = len(rows)
    clean = sum(1 for r in rows if not r["problems"])
    if not quiet:
        print()
    print(f"audit: {total} tasks, {clean} clean, {len(failing)} reported")
    return 1 if failing and strict else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
