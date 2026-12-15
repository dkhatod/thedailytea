"""The one adapter that is ours: a guarded run is a turn by a human or a lane.

`scripts/memguard.sh` already appends one JSON line per guarded run to `<runs>/receipts.jsonl`
(peak, seconds, exit, sha, command, sometimes the branch and the lane). That file is the only trace
a contributor leaves when they fix something **without an agent** -- which is most of the people a
harness-shaped report silently drops. So it becomes rows here rather than a second table in the
report, and it obeys the same contract:

- **`tokens` is `null` + `missing`.** A receipt has no token counts and never will; a `0` would say
  the run was free.
- **`turn` is `null` + `missing`.** A guarded run has a duration (`seconds`) and no ordinal.
- **`lane` is the row's own `lane` when the guard wrote one, else resolved from the branch by the
  lane registry, else `null` + `missing`.** That is the join key, so an unresolved lane is visible
  rather than merged into a bucket called "other".

`role` is `operator`, not `user`: nobody typed a prompt. Content never enters the row -- `cmd` is
deliberately *not* copied, because a command line can carry a path or a token; the report reads
counts, classes and exit codes only.

**`kit` is what was typed, and `kit_corroborated` is the only thing that says it ran.** The guard
takes the verb from `TDT_KIT`, which the make recipe sets and any lane can set: `TDT_KIT=find true`
is a row that names a verb nothing ran. So the row carries the label *and* one boolean computed
from `cmd` (the only witness, and a boolean that leaks no command line), and a reader that counts
adoption counts `kit_corroborated is True`. Nothing else is allowed to be called adoption.
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from harness.bin.tdt_test_visibility.lake_receipts import (  # pyrefly: ignore[missing-import]
    receipts_path,
)

from . import schema  # pyrefly: ignore[missing-import]

#: What a guarded run looks like as a tool. Named, so a reader can tell these rows from a turn.
TOOL = "guarded-run"

#: The verbs `KIT_GUARD` wraps in the Makefile, and the payload each recipe hands the guard. A
#: `kit` outside this table names no recipe at all, so it can never be corroborated -- `find`,
#: `explain`, `cost` and `verdict` are here to be *absent*: they have no guard, hence no row.
KIT_WITNESS: dict[str, tuple[str, ...]] = {
    "quick": ("scripts/quick.py",),
    "selftest": ("harness.core.selftest",),
    "lanes": ("scripts/lanes.py",),
    "lane-start": ("scripts/evidence.py",),
    "law-check": ("scripts/law_check.py",),
    "log-lint": ("harness/devx/worklog_lint.py",),
    "harness-docs": ("scripts/harness_docs.py",),
    # The gate, and not a kit verb: `make verify-fast` is the one row that witnesses the gate ran.
    # Its payload is the stage runner, so the witness is the observer the suite stage calls -- the
    # suite inside it belongs to the observer's own record, not to this one.
    "verify-fast": ("harness/bin/observe",),
}

#: The verbs a receipt can witness at all: the eight above, and nothing else.
GUARDED = frozenset(KIT_WITNESS)

#: A run the guard killed at its cap. `exit` rides on the row because `tool_ok: false` cannot tell a
#: kill from a failing test, and a report that counts kills must not call a timeout an error.
KILL_EXITS = (124, 137)


@dataclass(slots=True)
class Receipts:
    """The run rows and the cut they came from. `rows == []` means the lake was read and empty."""

    path: Path
    pin: dict[str, Any]
    rows: list[dict[str, Any]] = field(default_factory=list)
    bad: int = 0


def kit_corroborated(receipt: dict[str, Any], expect: str | None = None) -> bool | None:
    """Whether the receipt's command *invokes* the verb; None if the row claims no verb.

    The recipe passes the verb to the guard and the *payload* to the command, so the payload is the
    witness: `kit:"quick"` beside `cmd:"true"` is a label with nothing behind it. The witness is a
    word the command would execute, never text that merely contains the path -- `sh -c 'echo
    scripts/quick.py'` and `true scripts/quick.py` both name quick.py and run nothing, so both are
    labels.

    `expect` is the verb the reader is asking about. `kit` is an environment variable the lane sets,
    so `make quick` under a `lanes` label is two claims about one command and may not borrow the
    other's corroboration.

    What this still cannot prove, said plainly: that the payload *did anything*. `make lanes --help`
    runs the real `scripts/lanes.py`, so it is an invocation and it counts -- a receipt proves the
    verb's script was started under the guard, never that it read a lake, answered, or was needed.
    """
    kit = receipt.get("kit")
    if not isinstance(kit, str) or not kit:
        return None
    if expect is not None and kit != expect:
        return False
    cmd = receipt.get("cmd")
    if not isinstance(cmd, str):
        return False
    return _invokes(cmd, kit)


#: A leading `NAME=value`, which a shell strips before it runs the command.
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def _invokes(cmd: str, kit: str) -> bool:
    """`cmd` as words: the recipe's payload is run, not mentioned somewhere in the line.

    Three spellings count, and each is a command a shell would really start:

    - `make <kit>` at the head -- the recipe's own guard is what a nested `make` re-enters;
    - a `python`/`python3` head with the payload as its own word (`-m module` included);
    - the payload executed directly. `uv run` is stripped first because it is a launcher.

    Anything else is refused, including a `sh -c` string (the payload is text inside one word) and
    a nested `sh scripts/memguard.sh` (this adapter cannot see through two guards). The price is a
    false negative on a spelling no recipe uses; the alternative was a false positive on `echo`.
    """
    try:
        words = shlex.split(cmd)
    except ValueError:  # an unbalanced quote: not a command line this adapter can read
        return False
    while words and _ASSIGNMENT.match(words[0]):
        words = words[1:]
    if words and PurePosixPath(words[0]).name == "make":
        return words[1:2] == [kit]
    while words[:2] == ["uv", "run"]:
        words = words[2:]
    if not words:
        return False
    payloads = KIT_WITNESS.get(kit, ())
    head = PurePosixPath(words[0]).name
    if head.startswith("python") or head == "pypy3":
        args = words[1:]
        if "-c" in args:  # a code string: a payload word after it is argv, not a script
            return False
        return any(one in args for one in payloads)
    return any(words[0] == one or words[0].endswith("/" + one) for one in payloads)


def _lane_from_branch(branch: object) -> str | None:
    """`lane/<name>` is the registry's own spelling, so the branch is the second resolution step."""
    if not isinstance(branch, str) or not branch.startswith("lane/"):
        return None
    name = branch.removeprefix("lane/").split("/")[0].strip()
    return name or None


def row_from_receipt(receipt: dict[str, Any], pin: dict[str, Any]) -> dict[str, Any]:
    """One guarded run, expressed as one contract row."""
    lane = receipt.get("lane") or _lane_from_branch(receipt.get("branch"))
    missing = ["tokens", "turn"]
    if lane is None:
        missing.append("lane")
    seconds = receipt.get("seconds")
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
        seconds = None
        missing.append("seconds")
    exit_code = receipt.get("exit")
    killed = exit_code in KILL_EXITS
    if killed:
        missing.append("tool_ok")  # a killed run did not fail a test; it never got to run one
    tool_ok = (
        None
        if killed or not isinstance(exit_code, int) or isinstance(exit_code, bool)
        else exit_code == 0
    )
    if tool_ok is None:
        missing.append("tool_ok")
    kit = receipt.get("kit") if isinstance(receipt.get("kit"), str) else None
    if not kit:
        missing.append("kit")
    return {
        "schema": schema.SCHEMA_VERSION,
        "source": {
            "harness": "receipts",
            "host": schema.host_hash(),
            "user_hash": schema.user_hash(),
            "session": "receipts",
            "bytes": pin["bytes"],
            "sha256": pin["sha256"],
        },
        "rev": {"repo": "tea-pgstack", "cwd": None, "branch": receipt.get("branch") or None},
        "ts": receipt.get("ts"),
        "turn": None,
        "role": "operator",
        "tokens": None,
        "tool": TOOL,
        "tool_ok": tool_ok,
        "lane": lane,
        "seconds": seconds,
        "exit": exit_code,
        "kit": kit,
        "kit_corroborated": kit_corroborated(receipt),
        "missing": missing,
    }


def load(explicit: str | Path | None = None) -> Receipts | None:
    """Every parseable receipt as a row, plus the file's pin. None when the lake does not exist.

    The lake is per checkout (`<runs>/receipts.jsonl`, `VISIBILITY_HOME` overrides), so a
    fresh worktree has none: that returns None and the report says NOT MEASURED, naming the path it
    looked at. Silence is not zero.
    """
    path = Path(explicit).expanduser() if explicit else receipts_path()
    if not path.is_file():
        return None
    pin = schema.pin(path)
    rows: list[dict[str, Any]] = []
    bad = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            receipt = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        if not isinstance(receipt, dict):
            bad += 1
            continue
        rows.append(row_from_receipt(receipt, pin))
    return Receipts(path=path, pin=pin, rows=rows, bad=bad)
