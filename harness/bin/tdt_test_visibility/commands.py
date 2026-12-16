"""What a receipt's command line *is*, decided once, for the raw lake and the DuckDB lake.

Two readers ask the same question of the same `cmd` string: `scripts/adoption.py` over
`receipts.jsonl`, and the `receipt-adoption` canned report over `visibility.duckdb`. A classifier
written twice is a fraction that disagrees with itself, and a disagreement between the raw record
and its index is exactly the thing that makes an adoption number unauditable. So the rules live
here -- in the visibility package, which `harness.session` already depends on, rather than
above it -- and both sides import them: the guard writes the row, the lake stores this module's
verdict, and the report sums what the lake stored.

Three vocabularies, each one a word a shell would really run:

- **`kit_corroborated`** -- the recipe passes the verb to the guard (`MEMGUARD_KIT`, which any
  lane can set) and the *payload* to the command, so the payload is the witness:
  `kit:"quick"` beside
  `cmd:"true"` is a label with nothing behind it.
- **`scoped` / `bypass`** -- the three command pairs the harness has two spellings of. A line that
  invoked both spellings is not a bypass: the lane reached for the better form.
- Anything else is neither, and the page prints `—` rather than a guess.
"""

from __future__ import annotations

import re
import shlex
from pathlib import PurePosixPath
from typing import Any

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
    "verify-fast": ("harness/bin/observe",),
}

#: The verbs a receipt can witness at all: the eight above, and nothing else.
GUARDED = frozenset(KIT_WITNESS)

#: A run the guard killed at its cap. `exit` rides on the row because `tool_ok: false` cannot tell a
#: kill from a failing test, and a report that counts kills must not call a timeout an error.
KILL_EXITS = (124, 137)

#: A leading `NAME=value`, which a shell strips before it runs the command.
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def _invokes(cmd: str, kit: str) -> bool:
    """`cmd` as words: the recipe's payload is run, not mentioned somewhere in the line.

    Three spellings count, and each is a command a shell would really start: `make <kit>` at the
    head; a `python`/`python3` head with the payload as its own word (`-m module` included); the
    payload executed directly (`uv run` stripped first, because it is a launcher). Anything else is
    refused, including a `sh -c` string and a nested `sh scripts/memguard.sh`. The price is a false
    negative on a spelling no recipe uses; the alternative was a false positive on `echo`.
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


def kit_corroborated(receipt: dict[str, Any], expect: str | None = None) -> bool | None:
    """Whether the receipt's command *invokes* the verb; None if the row claims no verb.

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


def words(cmd: object) -> list[str]:
    """The argv a receipt recorded, minus the fleet's `perl -e 'alarm N; exec @ARGV'` wrapper.

    That wrapper is how a lane kills a command that overruns, so it is a launcher *around* the
    command and the command is what follows it. A reader that stopped at `perl` would file those
    rows as neither form and lose them from a page whose whole subject is which form was typed.
    """
    text = str(cmd or "")
    try:
        got = shlex.split(text)
    except ValueError:  # an unbalanced quote: the raw words are still better than nothing
        return text.split()
    if got and PurePosixPath(got[0]).name == "perl":
        index = 1
        while index < len(got) and got[index].startswith("-"):
            if got[index] == "-e":  # `-e <program>`, and the program is the wrapper
                index += 2
                break
            index += 1
        got = got[index:]
    while got and _ASSIGNMENT.match(got[0]):
        got = got[1:]
    return got


def _body(got: list[str]) -> list[str]:
    """The command under `uv run` and its flags: `uv run --with pytest python -m pytest` -> python.

    `uv run` is a launcher, and `--with <package>` takes a value, so stripping the flag but not its
    value leaves a package name as the head and every spelling after it unreachable.
    """
    out = list(got)
    while out[:2] == ["uv", "run"]:
        out = out[2:]
        while out and out[0].startswith("-"):
            flag, out = out[0], out[1:]
            if flag == "--with" and out:
                out = out[1:]
    return out


def _target(body: list[str]) -> str | None:
    """The target a `make` head names, after its flags and `NAME=value`s are out of the way."""
    if not body or PurePosixPath(body[0]).name != "make":
        return None
    rest = [word for word in body[1:] if not word.startswith("-") and not _ASSIGNMENT.match(word)]
    return rest[0] if rest else None


def _named(body: list[str], *names: str) -> bool:
    """Whether the line *executes* one of `names`, as its own word or a path's last segment.

    `scripts/tests/test_tests_cmd.py` is a test file whose name contains `tests_cmd`, and a
    substring test counted it as `make tests` -- the script is `scripts/tests_cmd.py`, so the
    comparison is on the whole last segment and a test *of* the tool is not the tool.
    """
    return any(PurePosixPath(word).name in names for word in body)


def is_pytest(cmd: object) -> bool:
    """Whether the line runs pytest at all: the old form's shape, before its selection is read."""
    body = _body(words(cmd))
    head = PurePosixPath(body[0]).name if body else ""
    if head.startswith("python") or head == "pypy3":
        return "-m" in body[1:2] and _named(body[2:3], "pytest")
    return _named(body[:1], "pytest", "py.test")


def verdict(cmd: object) -> tuple[bool, frozenset[str]]:
    """`(used a newer form, the old forms this line is)` -- written so a line is one or neither.

    A line that invoked both spellings (`make verify-static && make verify-static-changed`) is not
    a bypass: the lane reached for the better form. Counting it both ways would make the columns
    stop adding up to the command count, and a table whose columns do not add up is the kind of
    arithmetic a reader stops trusting the whole page over.
    """
    body = _body(words(cmd))
    target = _target(body)
    old: set[str] = set()
    scoped_tests = target == "tests" or _named(body, "tests_cmd.py")
    if not scoped_tests and is_pytest(cmd):
        old.add("pytest")
    new = scoped_tests
    scoped_static = target in {"verify-static-changed", "verify-changed"} or _named(
        body, "static_changed.py", "verify_changed.py"
    )
    if target == "verify-static" and not any(word.startswith("FILES=") for word in body):
        # `make verify-static FILES="a.py b.py"` is the scoped form of the same recipe, so the
        # whole-tree form is the one with no selection on it.
        old.add("static")
    new = new or scoped_static
    if target == "verify-fast" or _named(body, "verify_stages.py") or "verify-fast" in body:
        # The whole gate. Its own receipt is the *suite stage's* guard (`... observe run verify-fast
        # -- uv run pytest ...`), so `verify-fast` as a word in the line is what a lane that typed
        # `make verify-fast` leaves behind.
        old.add("gate")
    return (new and not old, frozenset(old))


def session_of(receipt: dict[str, Any]) -> str:
    """`lane` when the guard wrote one, else the branch, else the one `(detached)` bucket."""
    lane = receipt.get("lane")
    if isinstance(lane, str) and lane.strip():
        return lane.strip()
    branch = receipt.get("branch")
    if isinstance(branch, str) and branch.strip() and branch != "HEAD":
        return branch.strip()
    return DETACHED


#: The session name for the rows that carry no lane and no branch: one bucket, named as a bucket.
DETACHED = "(detached)"


def index_fields(receipt: dict[str, Any]) -> dict[str, Any]:
    """The verdict the DuckDB lake stores beside a receipt, so the report sums instead of guessing.

    Written at **ingest** from the same functions the raw reader uses, which is what makes the two
    fractions (one over `receipts.jsonl`, one over `visibility.duckdb`) comparable by construction
    instead of by hope. Everything the guard measured is copied, never re-derived: `class`, `gate`,
    `bytes_out` and `schema` are facts only the writer could know, and a reader that reconstructed
    them would be a second owner.

    Two fields exist to stop two silent lies:

    - **`bytes_out_state`** -- `measured` (the guard saw the stream), `unmeasurable` (it wrote null:
      a terminal or a pipe) or `absent` (a row from before the field). Without it a `null` and a
      missing key are the same JSON and a page cannot say which zeros it is printing.
    - **`schema_version`** -- the row's own `schema`, so a version this reader has never seen is
      *recorded* and countable instead of pooled into a denominator as if it were understood.
    """
    scoped, old = verdict(receipt.get("cmd"))
    return {
        "session": session_of(receipt),
        "scoped": scoped,
        "bypass": sorted(old),
        "kit_corroborated": kit_corroborated(receipt),
        "class": receipt.get("class"),
        "gate": receipt.get("gate") if isinstance(receipt.get("gate"), bool) else None,
        "bytes_out": receipt.get("bytes_out"),
        "bytes_out_state": _bytes_state(receipt),
        "schema_version": receipt.get("schema")
        if isinstance(receipt.get("schema"), int) and not isinstance(receipt.get("schema"), bool)
        else None,
    }


def _bytes_state(receipt: dict[str, Any]) -> str:
    """Whether `bytes_out` was measured, measured-as-impossible, or never written at all."""
    if "bytes_out" not in receipt:
        return "absent"
    value = receipt.get("bytes_out")
    if isinstance(value, int) and not isinstance(value, bool):
        return "measured"
    return "unmeasurable"
