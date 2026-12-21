"""Is the kit reached for, where is it skipped, and which skip class dominates.

The question is about **lanes**, not sessions: a session is one developer's afternoon, a lane is a
unit of work with a branch, a claim and a work log. Lane work logs are the only place a lane says
what it reached for first and what it deliberately did not use, so this module reads them and
nothing else.

Four rules, each earned by a count this repository got wrong:

1. **A skip class is counted in §10 only.** `blocked` is ordinary English -- one work log says "the
   escape-sequence guard is what blocked it" -- so a whole-file count reported `blocked 3` where the
   file has 2. The enum lives in one section because the section exists to hold it.
2. **Setup is not a first move.** `git coworktree add` is where a lane stood; `cat briefs/x.md` is
   the brief being read. The first move is the first command that seeks a fact about the repo.
3. **A lane with no §10 row is silent, not zero.** Counting it as `not_needed` 0 would say the lane
   considered the kit and declined; it never considered it.
4. **A routed share with no denominator is `null`.** Three work logs carry the `LOG` jsonl block;
   the rest describe their commands in prose, so their share is unmeasured and says so.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

#: The five kit commands `HEAD.md` keeps at five, in the order it lists them.
VERBS = ("find", "verdict", "cost", "lanes", "evidence")

#: The lanes whose own work log is not evidence about the kit. `session-adapters` built this
#: instrument and wrote its §10 while using it; including it moves `routed` 3 -> 4 and skip rows
#: 39 -> 45, which is a lane grading its own homework. Excluding it by name keeps the sample the
#: same on every re-run, and `--check` fails the moment the sample moves.
EXCLUDED = ("session-adapters",)

#: The §10 vocabulary. Each word has a different owner: `not_known` is a briefing defect,
#: `not_needed` a correct choice, `blocked` a tool defect, `wrong_shape` a design defect.
SKIP_CLASSES = ("not_known", "not_needed", "blocked", "wrong_shape")

#: A routed answer: a verb answered the question, however it was spelled.
ROUTED = re.compile(
    r"^(?:make (?:find|explain|cost|verdict|lanes|evidence|who|concepts|reds|report|scorecard"
    r"|capacity-report|mem-map|friction|sabotage|page-end|mttc|cover|judge|tests"
    r"|engine-ab|flake-test"
    r"|verify-|check-sizes|reds)\b"
    r"|harness/bin/harness\.py|scripts/(?:report|explain|concepts|lanes|check_sizes)\.py)"
)

#: Where a lane stood, or what it read to start: neither is a move toward an answer.
SETUP = re.compile(
    r"^(?:git (?:coworktree|worktree|checkout|switch|add|status|branch|commit|push|merge)"
    r"|cat \S*briefs?/|cat \S*HEAD\.md|ls |pwd |make lanes CLAIM|make evidence REL)"
)

#: A command worth classifying at all. A bare path (`harness/verdict`) is a mention, not a run.
COMMAND = re.compile(
    r"^(?:make |git |cat |grep |rg |ls |find |sed |awk |uv |pytest|python|head |tail"
    r"|harness/|scripts/"
    r"|npx |node |ffgrep|fffind|wc |curl |gh )"
)


def _sections(text: str) -> dict[int | str, str]:
    """`## N.` sections by number, plus `LOG`; §10 is the only one whose contents are an enum."""
    out: dict[int | str, str] = {}
    for match in re.finditer(r"\n## (\d+)\.[^\n]*\n(.*?)(?=\n## |\Z)", text, re.S):
        out[int(match.group(1))] = match.group(2)
    return out


def _commands(blob: str) -> list[str]:
    """Backticked spans that could be a *run* command, setup excluded, in the order they appear.

    A bare path is a mention, not a run: `harness/verdict`, `harness/scorecard/` and
    `scripts/tests/*.py` are what a lane looked *at*. A glob and a directory are rejected for the
    same reason -- counting them as commands is how a `re-derived` lane is born from a file name.
    """
    found = [
        c.strip().splitlines()[0].strip() for c in re.findall(r"`([^`]{3,160})`", blob) if c.strip()
    ]
    runs = []
    for candidate in found:
        if "*" in candidate or candidate.endswith(("/", ".md")) or " " not in candidate:
            continue  # a path with no argument is a mention ("harness/verdict"); a run has one
        if COMMAND.match(candidate) and not SETUP.match(candidate):
            runs.append(candidate)
    return runs


def skip_classes(section10: str) -> dict[str, int]:
    """The §10 enum, counted. Words in prose elsewhere in the file are not this section's."""
    return {name: len(re.findall(r"\b" + name + r"\b", section10)) for name in SKIP_CLASSES}


def verb_mentions(text: str) -> dict[str, int]:
    """How often each kit verb is named anywhere in the log -- a mention, never a use."""
    return {verb: len(re.findall(rf"make {verb}\b", text)) for verb in VERBS}


def log_commands(section: str) -> list[dict[str, Any]]:
    """The `## LOG` jsonl rows, if the lane kept that block. Absent is an empty list, not a 0."""
    block = re.search(r"```jsonl\n(.*?)```", section, re.S)
    if not block:
        return []
    rows: list[dict[str, Any]] = []
    for line in block.group(1).splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def lane_row(path: Path, known_lanes: int | None = None) -> dict[str, Any]:
    """One lane's utilization row. Every unmeasured column is `null` and named in `missing`."""
    text = path.read_text(encoding="utf-8", errors="replace")
    parts = _sections(text)
    sec10 = parts.get(10)
    early = "\n".join(str(parts.get(n, "")) for n in (1, 2))
    first_cmd = next(iter(_commands(early)), None) or next(iter(_commands(text)), None)
    logged = log_commands(parts.get("LOG", "")) if "LOG" in parts else []
    routed = sum(1 for row in logged if ROUTED.match(str(row.get("cmd") or "")))
    mentions = _commands(text)
    routed_mentions = [c for c in mentions if ROUTED.match(c)]
    missing: list[str] = []
    share = None if not logged else round(routed / len(logged), 3)
    if share is None:
        missing.append("routed_share")
    if sec10 is None:
        missing.append("skip_classes")
    return {
        "lane": path.stem,
        "bytes": len(text.encode()),
        "first_command": first_cmd,
        "first_move": "unknown"
        if first_cmd is None
        else ("routed" if ROUTED.match(first_cmd) else "re-derived"),
        "verbs": verb_mentions(text),
        "skip_classes": None if sec10 is None else skip_classes(sec10),
        "routed_share": share,
        "routed_share_mentions": None
        if not mentions
        else round(len(routed_mentions) / len(mentions), 3),
        "commands_mentioned": len(mentions),
        "log_rows": len(logged),
        "silent": sec10 is None,
        "missing": missing,
    }


def study(directory: str | Path, known_lanes: int | None = None) -> dict[str, Any] | None:
    """Every work log in one directory, aggregated. None when the directory is not there."""
    root = Path(directory)
    if not root.is_dir():
        return None
    lanes = [lane_row(p, known_lanes) for p in sorted(root.glob("*.md")) if p.stem not in EXCLUDED]
    counted = [lane for lane in lanes if lane["skip_classes"] is not None]
    totals: dict[str, Any] = {
        "worklogs": len(lanes),
        "excluded": [p.stem for p in sorted(root.glob("*.md")) if p.stem in EXCLUDED],
        "lanes_with_sec10": len(counted),
        "silent_lanes": len(lanes) - len(counted),
        "silent_lanes_of_known": None if known_lanes is None else max(0, known_lanes - len(lanes)),
        "first_move": {
            move: sum(1 for lane in lanes if lane["first_move"] == move)
            for move in ("routed", "re-derived", "unknown")
        },
        "verbs": {verb: sum(lane["verbs"][verb] for lane in lanes) for verb in VERBS},
        "skip_classes": {
            name: sum(lane["skip_classes"][name] for lane in counted) for name in SKIP_CLASSES
        },
        "skip_rows": sum(sum(lane["skip_classes"].values()) for lane in counted),
    }
    totals["dominant_skip"] = max(totals["skip_classes"], key=lambda k: totals["skip_classes"][k])
    return {"lanes": lanes, "totals": totals}


def three_sentences(result: dict[str, Any]) -> list[str]:
    """The answer in order: reached for, where skipped, which class dominates."""
    totals = result["totals"]
    routed = totals["first_move"]["routed"]
    known = totals["first_move"]["routed"] + totals["first_move"]["re-derived"]
    first = (
        f"Reached for first in {routed} of {known} lanes whose first move is readable "
        f"({round(100 * routed / known) if known else 0}%), and {totals['silent_lanes']} of "
        f"{totals['worklogs']} work logs never considered it at all."
    )
    skipped = (
        f"Skipped inside lanes that did use it: {totals['skip_rows']} skip rows across "
        f"{totals['lanes_with_sec10']} lanes, and every `not_known` names the page"
        " that failed to say so."
    )
    class_name = totals["dominant_skip"]
    fix = {
        "not_known": "a briefing defect -- the fix is one line in HEAD.md, not a new tool",
        "not_needed": "a correct choice -- the fix is to stop counting it as a miss",
        "blocked": "a tool defect -- the fix is the error message",
        "wrong_shape": "a design defect -- the fix is the verb's interface",
    }[class_name]
    third = (
        f"`{class_name}` dominates at {totals['skip_classes'][class_name]}"
        f" of {totals['skip_rows']} rows, "
        f"and that class is the fix: {fix}."
    )
    return [first, skipped, third]
