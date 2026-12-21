"""Is the corpus's blind-spot claim still true, and does every miss say what kind it is?

`defect_replay.py` measures how many shipped defects this suite would have caught, and
`scripts/defect_corpus.json` keeps those replays re-runnable. A `missed` entry is a
claim about the *suite*, and it rots in one silent direction: the claim stays while the suite stops
being blind. A later fix over the same module that brings its own test is exactly the shape of a
closed blind spot — and also exactly the shape of an unrelated one — so this module does not try to
decide: it refuses a `missed` entry that is older than such a commit until the entry says, in
`blind.reviewed`, that the later commit was looked at. Silence under-reports the suite forever.

The second rule is the field itself. A miss is one of three things and the corpus must say which:

* `hole` — the suite could have caught it and did not. The entry names a **witness**: a test that
  fails on the fix's parent (exit 1, a failing node id) and passes on the fix.
* `environment` — the catching test cannot run in a replay's tree (the private corpus, a database),
  so the tool's green is about the harness, not the paper. The entry says what is missing and the
  command that would settle it.
* `lesson` — the commit's test *was* the defect: its assertion already held on the parent, so there
  is nothing for the suite to catch and a replacement test would prove nothing.

Like the polarity of a `caught` entry, this is checked rather than trusted: a `hole` with no red run
is prose. The tool calls this from `corpus_problems`, so the gate that reads the checked-in corpus
holds both rules.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    # `defect_replay.py` puts the repository on the path for `harness.core`; do the same so this
    # module also stands when a test imports it first.
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The same two shapes `defect_replay.mine` matches. They are repeated here rather than imported so
#: that this module needs no dependency on the tool that calls it (and cannot form an import cycle).
FIX = re.compile(r"^(fix|revert)(\(|:|!| )")
TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|\.(test|spec)\.[tj]sx?$")
DOCS = (".md", ".json", ".toml", ".txt")
KINDS = ("hole", "environment", "lesson")


def preserved(corpus: Path) -> dict[str, Any]:
    """The `blind` judgements already in a corpus file, by sha: what a replay cannot re-derive."""
    try:
        old = json.loads(corpus.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return {
        str(one.get("sha", "")): one["blind"]
        for one in old.get("defects") or []
        if one.get("blind")
    }


def _code(paths: Sequence[str]) -> set[str]:
    """The paths that carry behaviour: fixing a doc or a fixture is no product blind spot."""
    return {one for one in paths if not one.endswith(DOCS)}


def _later_fixes(root: Path, oldest: str) -> list[tuple[str, set[str]]]:
    """Every `fix:`/`revert:` commit from the corpus's oldest sha to HEAD, with its paths.

    One `git log --name-only` (0.12 s for 1 864 commits, 766 KB) rather than one call per entry: the
    gate that reads the corpus runs this, so it is measured like any other hot path.
    """
    if not oldest:
        return []
    ran = proc.run(
        [
            "git",
            "log",
            "--reverse",
            "--format=%x01%H%x02%s",
            "--name-only",
            f"{oldest}^..HEAD",
        ],
        cwd=root,
        timeout=120,
    )
    if ran.code != 0:
        return []  # a shallow clone: the sha rule in `corpus_problems` names that instead
    found: list[tuple[str, set[str]]] = []
    for record in ran.stdout.split("\x01"):
        if not record.strip():
            continue
        head, *names = record.split("\n")
        sha, subject = (*head.split("\x02"), "")[:2]
        if FIX.match(subject):
            found.append((sha.strip(), {one for one in names if one.strip()}))
    return found


def _supersession(entry: Mapping[str, Any], later: Sequence[tuple[str, set[str]]]) -> str:
    """The later commit that may have closed this blind spot, or `""`."""
    code = _code(entry.get("fixed") or [])
    if not code:
        return ""
    reviewed = re.findall(r"[0-9a-f]{7,40}", str((entry.get("blind") or {}).get("reviewed") or ""))
    for sha, paths in later:
        if sha == entry.get("sha") or not (_code(list(paths)) & code):
            continue
        if not any(TEST_PATH.search(one) for one in paths):
            continue  # a fix over the same module that brought no test cannot have closed anything
        if any(sha.startswith(token) for token in reviewed):
            continue
        return sha
    return ""


def blind_problems(document: Mapping[str, Any], *, root: Path = ROOT) -> list[str]:
    """Why a `missed` entry has stopped being a claim a reader can trust. Empty means it holds."""
    defects = document.get("defects") or []
    later = _later_fixes(root, min((str(one.get("sha", "")) for one in defects), default=""))
    problems: list[str] = []
    for entry in defects:
        if entry.get("verdict") != "missed":
            continue
        label = str(entry.get("sha", ""))[:8] or "<no sha>"
        blind = entry.get("blind")
        if not isinstance(blind, dict):
            problems.append(
                f"{label}: marked missed with no `blind` field, so nothing says whether this is a "
                "hole the suite should close (`hole`), a test this harness cannot run "
                "(`environment`), or a test that was itself the defect (`lesson`)"
            )
            continue
        kind = blind.get("kind")
        if kind not in KINDS:
            problems.append(f"{label}: `blind.kind` is {kind!r}, not one of {', '.join(KINDS)}")
        elif kind == "hole":
            if not blind.get("witness"):
                problems.append(f"{label}: a hole names no witness test, so the hole is open")
            red = blind.get("witness_red") or {}
            if red.get("exit") != 1 or not red.get("failed"):
                problems.append(
                    f"{label}: a hole's witness has no red run (exit 1 and a failing node id), "
                    "so nobody can tell it catches the defect"
                )
        elif not str(blind.get("note") or "").strip():
            problems.append(f"{label}: `blind.kind` {kind!r} needs a note saying why")
        later_sha = _supersession(entry, later)
        if later_sha:
            problems.append(
                f"{label}: a later fix ({later_sha[:8]}) touched the same code and brought a test, "
                "so this blind spot may be closed; re-measure it or name that commit in "
                "`blind.reviewed` after looking"
            )
    return problems
