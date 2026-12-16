"""`uv run python scripts/piped.py`: how much instrument output is still piped.

A harness instrument prints a **page**, and the page is meant to be read whole. A pipe
(`| head -3`, `| grep`, `| tail -6`) is a lane reading a slice: the instrument's own bytes,
consumed by a reader that stopped at the first screenful. If most instrument invocations are piped,
the page format is not doing its job — and nothing in the tree recorded which it was until now.

So this is one measurement, over the receipts lake (`scripts/memguard.sh`'s `receipts.jsonl`):

    of the rows that ran an instrument, what fraction had a pipe in `cmd`?

**The instrument set is derived, never listed.** Nothing here names `adoption`, `verdict` or any
other tool. A row ran an instrument when the command it recorded *executes* a script or module
that lives under `scripts/` or `harness/` and is not a test (`test_*.py`, `tests/`, a naming for
the test runner). `make <target>` is resolved through the tree's own `Makefile` — the recipe is the
command the guard was actually handed — and `uv run`, `env NAME=value`, the fleet's `perl -e`
wrapper and `sh -c` are unwrapped to the body underneath, using the same launchers adoption counts
by (`harness/bin/tdt_test_visibility/commands.py`). The entry names it finds are printed under the
table, so a reader can argue with the population instead of only with the fraction.

**`cmd` is a shell string, so it is parsed as one.** `shlex` with `punctuation_chars` is the shell's
own tokenising: a bare `|` token is a pipe, and a `|` inside a quoted argument
(`grep -E 'a|b'`, `pytest -k 'a or b'`) is not — a substring test calls that piped and reads a page
a lane consumed whole. A pipe inside a `$(...)` or backtick substitution pipes that command's
own output into an argument (`cmd --dir $(ls | head -1)` pipes `ls`), not the instrument's page
to a reader, so it is not a pipe here — and a backtick the shell reads as a *literal*
(single-quoted or backslash-escaped, `--pattern 'a`b'`) is an argument, not a substitution.
A string `shlex` cannot parse (an unbalanced quote), one whose backticks never pair, or one at
the guard's 160-byte cut with no pipe visible (`memguard.sh`: `cut -c1-160` — a pipe typed after
the cut is invisible), is **unclassifiable**: counted, printed with its reason, never guessed
into a column.

Two rules the sibling `scripts/adoption.py` settled and this page keeps rather than re-derives:

- **the lake is `receipts_path()`'s** — `home.run_root()`, never a hardcoded `~`, and `--path FILE`
  reads another lake. `adoption.iso_bound` validates a window bound, `adoption.session_name` names
  a session, `adoption.words` unwraps a command line; the fraction here is per **invocation** (the
  brief asks for rows), and the sessions are printed as a column, not a second denominator.
- **absence is not a pass.** A missing or empty lake exits **2**, and so does a lake with no
  instrument row in the window: `0 of 0` is not `0 of N`, the repo's rule everywhere else.

The gap this page cannot close is stated on the page itself: the guard records the command it was
handed, and a lane's `make X | tail -3` hands the guard only the recipe's payload — the pipe stays
in the lane's shell and never reaches the lake.

Its tests are `uv run pytest scripts/tests/test_piped.py -q`.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SCRIPTS) not in sys.path:
    # `import adoption` below: the sibling instrument, read for its home and its rules.
    sys.path.insert(0, str(SCRIPTS))

import adoption  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS
from harness.bin.tdt_test_visibility.commands import (  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT
    _ASSIGNMENT,
    _body,
    _target,
)

#: The guard's own cut on the recorded command (`scripts/memguard.sh`: `CMD=$(printf '%s ' "$@" |
#: cut -c1-160)`). A row whose `cmd` is exactly this long may have had its tail — including a pipe
#: — cut off, and no parser can recover what is not in the record.
CUT = 160

PIPED = "piped"
UNPIPED = "unpiped"
UNKNOWN = "unclassifiable"

#: What follows a pipe when the reader does not add its own word: `| head -3` is a slice by count,
#: `| grep` by pattern, `| tail` by tail. Named only to make the table readable; never a classifier.
_LAUNCHERS = ("sh", "bash", "zsh")

#: A path or module that is a *test* of an instrument, not the instrument. `scripts/tests_cmd.py` is
#: the make `tests` recipe's runner: the one named `tests_*` that is a command, not a page.
_TESTISH = re.compile(r"(^|/)(tests?)/|^tests?_")


def _testish(path: str) -> bool:
    """Whether `path` names a test rather than an instrument."""
    return bool(_TESTISH.search(path.split("/")[-1])) or "/tests/" in f"/{path}"


def _harness_entry(entry: str) -> bool:
    """Whether `entry` is a module or script the harness owns and is not a test."""
    if entry.startswith("harness."):
        return not entry.startswith("harness.tests")
    if not entry.endswith(".py") or _testish(entry):
        return False
    return (
        entry.startswith(("scripts/", "harness/")) or "/scripts/" in entry or "/harness/" in entry
    )


def _strip_env(body: list[str]) -> list[str]:
    """`env NAME=value ... cmd` -> `cmd`: a launcher adoption does not unwrap, this fleet uses."""
    while body and body[0].split("/")[-1] == "env":
        body = body[1:]
        while body and _ASSIGNMENT.match(body[0]):
            body = body[1:]
    return body


def recipes(root: Path | None = None) -> dict[str, list[str]]:
    """Every `make` target's recipe lines, read from the tree's own `Makefile` — never a list here.

    One shape only: a target line, then the indented lines under it. A conditional (`ifeq`) inside a
    recipe ends the block early, which is why a target that resolves to nothing is *reported* rather
    than silently called a non-instrument (`Answer.unresolved`).
    """
    path = (root or ROOT) / "Makefile"
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    found: dict[str, list[str]] = {}
    index = 0
    while index < len(lines):
        line = lines[index]
        match = re.match(r"^([A-Za-z0-9_.\- ]+):(?!=)", line)
        if match and not line.startswith(("\t", "#")):
            targets = [word for word in match.group(1).split() if word and not word.startswith(".")]
            body: list[str] = []
            index += 1
            while (
                index < len(lines) and lines[index].startswith(("\t", " ")) and lines[index].strip()
            ):
                body.append(lines[index].strip())
                index += 1
            for target in targets:
                found.setdefault(target, []).extend(body)
            continue
        index += 1
    return found


def _recipe_body(text: str) -> list[str]:
    """A recipe line as the argv the guard is handed, with make's own prefixes out of the way."""
    line = text.lstrip("@").strip()
    line = line.replace("$(KIT_GUARD)", "")
    line = line.replace("$(or $(wildcard .venv/bin/python),uv run python)", "uv run python")
    try:
        return _body(adoption.words(line))
    except ValueError:  # not recorded as an instrument: an unreadable line names no entry
        return []


def instrument(
    body: list[str], table: dict[str, list[str]] | None = None, depth: int = 0
) -> str | None:
    """The instrument a command body *executes*, or None when it is not one.

    The entry is matched at the head of the command the shell would really start — never a `.py`
    argument to `ruff check` or a test file passed to `pytest`, which is how a substring rule read
    a linter run as an instrument page.
    """
    table = table if table is not None else recipes()
    body = _body(_strip_env(body))
    if not body:
        return None
    head = body[0].split("/")[-1]
    if head in _LAUNCHERS and "-c" in body[:2] and depth < 3:
        script = body[body.index("-c") + 1 :]
        if script and (len(script) == 1 or any(ch.isspace() for ch in script[0])):
            # A quoted script (`bash -c 'uv run python scripts/x.py | tail -3'`) reaches the
            # guard as one argv word; the shell re-tokenises it before running, so the instrument
            # is at the head only after the same split. Read unsplit, the row left the denominator.
            script = (_tokens(script[0], partial=True) or [script[0]]) + script[1:]
        return instrument(script, table, depth + 1)
    if head == "make":
        target = _target(body)
        if not target or target not in table or depth >= 3:
            return None
        for line in table[target]:
            name = instrument(_recipe_body(line), table, depth + 1)
            if name:
                return name
        return None
    if head.startswith("python") or head == "pypy3":
        args = body[1:]
        if args and args[0] == "-c":  # a code string: nothing after it is a script
            return None
        for index, arg in enumerate(args):
            if arg == "-m":
                entry = args[index + 1] if index + 1 < len(args) else ""
                return entry if _harness_entry(entry) else None
            if arg.startswith("-"):
                continue
            return arg if _harness_entry(arg) else None
        return None
    return body[0] if _harness_entry(body[0]) else None


#: A backtick the shell reads as a literal stands in as this word character (`_masked`).
_LITERAL = "\x01"


def _masked(cmd: str) -> str:
    """`cmd` with each backtick the shell reads as a literal replaced by `_LITERAL`.
    Single quotes and a backslash escape make a backtick a literal; double quotes do not. Masked,
    `--pattern 'a`b' | tail -3` keeps its pipe instead of losing it to one literal backtick."""
    out: list[str] = []
    quote = ""
    index = 0
    while index < len(cmd):
        char = cmd[index]
        after = cmd[index + 1] if index + 1 < len(cmd) else ""
        if char == "\\" and quote != "'" and after:
            out += [char, _LITERAL if after == "`" else after]
            index += 2
            continue
        if char == quote:
            quote = ""
        elif not quote and char in "'\"":
            quote = char
        out.append(_LITERAL if char == "`" and quote == "'" else char)
        index += 1
    return "".join(out)


def _tokens(cmd: str, partial: bool = False) -> list[str] | None:
    """The shell's own tokenising of `cmd`, or None when it is not a shell string shlex can read.
    `partial` keeps the tokens `shlex` read before it choked: enough to name what a
    `bash -c '… "unterminated` script runs, so that row is `unclassifiable` in the denominator
    and not a row the page drops."""
    lexer = shlex.shlex(_masked(cmd), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.wordchars += _LITERAL
    out: list[str] = []
    try:
        out.extend(lexer)
    except ValueError:  # an unbalanced quote
        return out if partial else None
    return out


def _substituted(tokens: list[str]) -> list[bool] | None:
    """True for each token the shell reads as inside a `$(...)` or backtick substitution; None
    when the backticks do not pair, so where a `|` sits is unknown rather than unpiped. `$(` is a
    `$` token followed by `(` (a depth count); a backtick stays inside words (`\\`ls`, `head``),
    counted by parity over the backticks `_masked` left."""
    inside: list[bool] = []
    parens = 0
    ticks = 0
    for index, part in enumerate(tokens):
        before = tokens[index - 1] if index else ""
        if part == "(" and before.endswith("$"):
            parens += 1
        elif part == ")" and parens:
            parens -= 1
        else:
            ticks += part.count("`")
        inside.append(bool(parens) or ticks % 2 == 1)
    return None if ticks % 2 else inside


def _consumers(tokens: list[str]) -> list[str] | None:
    """The word that reads the stream after each `|`; None when the backticks do not pair."""
    inner = _substituted(tokens)
    if inner is None:
        return None
    out: list[str] = []
    for index, part in enumerate(tokens):
        if part != "|" or inner[index]:
            continue
        rest = tokens[index + 1 :]
        while rest and (rest[0] in ("!", "time") or _ASSIGNMENT.match(rest[0])):
            rest = rest[1:]
        if rest:
            out.append(rest[0].split("/")[-1])
    return out


def pipes(cmd: str, depth: int = 0) -> tuple[str, list[str], str]:
    """`(state, consumers, why)` for a shell string: PIPED, UNPIPED, or UNKNOWN when the string
    cannot be read — an unbalanced quote or an unmatched backtick — never guessed unpiped.
    Recurses into `sh -c '<script>'` / `bash -c '<script>'`: a wrapper makes the whole script one
    argv word to any non-recursive parser, and that is where tonight's pipes are."""
    tokens = _tokens(cmd)
    if tokens is None:
        return UNKNOWN, [], "not a shell string shlex can parse (unbalanced quote)"
    consumers = _consumers(tokens)
    if consumers is None:
        return UNKNOWN, [], "a backtick that never pairs: where its `|` sits is unknown"
    if consumers:
        return PIPED, consumers, ""
    if depth < 3:
        for index, part in enumerate(tokens):
            outer = tokens[index - 1].split("/")[-1] if index else ""
            if part == "-c" and outer in _LAUNCHERS and index + 1 < len(tokens):
                # the -c word is re-read by a shell that never saw the outer quotes: unmask it
                script = tokens[index + 1].replace("\\" + _LITERAL, "`").replace(_LITERAL, "`")
                state, inner, why = pipes(script, depth + 1)
                if state == UNKNOWN:
                    return UNKNOWN, [], f"inside its {outer} -c script: {why}"
                if state == PIPED:
                    return PIPED, inner, ""
    return UNPIPED, [], ""


def pipe_state(cmd: object) -> tuple[str, list[str], str]:
    """`(state, consumers, why)` for one row's recorded command.
    Three states, never two, and the third is not a silent one: a command this parser cannot read
    (an unbalanced quote or backtick), or one the guard cut at 160 bytes with no pipe visible, is
    `unclassifiable` with its reason. A cut row is not `unpiped`: the pipe this page measures is
    usually typed *after* the command, which is exactly the tail the cut removes."""
    if not isinstance(cmd, str) or not cmd.strip():
        return UNKNOWN, [], "no command recorded"
    state, consumers, why = pipes(cmd)
    if state == UNKNOWN:
        return UNKNOWN, [], why
    if state == PIPED:
        return PIPED, consumers, ""
    if len(cmd) == CUT:
        return UNKNOWN, [], f"cmd is the guard's {CUT}-byte cut; a pipe after it is invisible"
    return UNPIPED, [], ""


@dataclass
class Answer:
    """The page: the three counts, the window they were folded over, and what it cannot see."""

    path: Path
    rows: int
    no_cmd: int
    unreadable: int
    piped: int = 0
    unpiped: int = 0
    why: Counter[str] = field(default_factory=Counter)
    consumers: Counter[str] = field(default_factory=Counter)
    entries: Counter[str] = field(default_factory=Counter)
    piped_rows: list[str] = field(default_factory=list)
    sessions: Counter[str] = field(default_factory=Counter)
    unresolved: Counter[str] = field(default_factory=Counter)
    shas: Counter[str] = field(default_factory=Counter)
    first_ts: str = ""
    last_ts: str = ""
    since: str = ""
    until: str = ""

    @property
    def invocations(self) -> int:
        """Every row whose command ran a harness instrument inside the window."""
        return self.piped + self.unpiped + sum(self.why.values())

    @property
    def unknown(self) -> int:
        """Instrument rows this parser cannot call piped or unpiped, whatever the reason."""
        return sum(self.why.values())

    @property
    def newest_sha(self) -> str:
        """The sha the newest row in the window ran on — the tree the reading is a reading of."""
        if not self.shas:
            return ""
        newest = max(self.rows_ts_sha, default=("", ""))
        return newest[1]

    #: `(ts, sha)` pairs kept only to name the newest row's sha; never printed row by row.
    rows_ts_sha: list[tuple[str, str]] = field(default_factory=list)

    def measured(self) -> bool:
        """Whether any instrument invocation was measured: False is `0 of 0`, not a green 0."""
        return self.invocations > 0


def read(path: Path, since: str = "", until: str = "", root: Path | None = None) -> Answer | None:
    """Fold every row of `path` in the window, or None when the lake is absent or cannot be read."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    table = recipes(root)
    answer = Answer(path=path, rows=0, no_cmd=0, unreadable=0, since=since, until=until)
    stamps: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            receipt = json.loads(line)
        except ValueError:
            answer.unreadable += 1
            continue
        if not isinstance(receipt, dict):
            answer.unreadable += 1
            continue
        # The window is applied per row, before anything is folded, exactly as `adoption.read` does:
        # `ts` is `...T..:..:..Z`, so a lexical compare is a time compare.
        stamp = receipt.get("ts")
        if isinstance(stamp, str) and ((since and stamp < since) or (until and stamp > until)):
            continue
        answer.rows += 1
        if isinstance(stamp, str) and stamp:
            stamps.append(stamp)
            sha = receipt.get("sha")
            if isinstance(sha, str) and sha:
                answer.shas[sha] += 1
                answer.rows_ts_sha.append((stamp, sha))
        cmd = receipt.get("cmd")
        if not isinstance(cmd, str) or not cmd.strip():
            answer.no_cmd += 1
            continue
        try:
            entry = instrument(_body(adoption.words(cmd)), table)
        except ValueError:  # an unbalanced quote names no entry: not counted as an instrument
            entry = None
        if entry is None:
            body = _body(adoption.words(cmd))
            target = _target(body)
            if target and not table.get(target):
                answer.unresolved[target] += 1
            continue
        answer.entries[entry] += 1
        state, consumers, why = pipe_state(cmd)
        session = adoption.session_name(receipt)
        if state == PIPED:
            answer.piped += 1
            answer.sessions[session] += 1
            for one in consumers:
                answer.consumers[one] += 1
            answer.piped_rows.append(f"{session}: {entry} | {' | '.join(consumers)}")
        elif state == UNKNOWN:
            answer.why[why] += 1
        else:
            answer.unpiped += 1
    answer.first_ts = min(stamps) if stamps else ""
    answer.last_ts = max(stamps) if stamps else ""
    return answer


# --- the page ----------------------------------------------------------------------------------


def _fraction(part: int, whole: int, digits: int = 0) -> str:
    """`5 of 503 (1%)`, or `0 of 0 (—)` — a percentage of nothing is not 0%."""
    return f"{part} of {whole} ({part / whole:.{digits}%})" if whole else f"{part} of 0 (—)"


def window(answer: Answer) -> str:
    """The period the counts are a fraction of, and the tree the newest row ran on."""
    asked = (
        f"{answer.since or 'start'} -> {answer.until or 'now'}"
        if (answer.since or answer.until)
        else "the whole lake (no window asked for; state one with --since/--until)"
    )
    seen = (
        f"{answer.first_ts or '?'} -> {answer.last_ts or '?'}"
        if answer.rows
        else "no row in the window"
    )
    sha = answer.newest_sha
    return (
        f"window asked: {asked}\n"
        f"rows folded: {answer.rows} ({seen})\n"
        f"sha: {sha[:12] if sha else '—'} (newest row in the window; "
        f"{len(answer.shas)} distinct sha(s) across the rows folded)"
    )


def rate_line(answer: Answer) -> str:
    """The one line a lane acts on: the fraction, of what, over which window."""
    if not answer.measured():
        return (
            f"piped: 0 of 0 measured — no instrument invocation in {answer.path} inside the "
            "window, so there is no fraction. Not a green 0: run an instrument under "
            "`scripts/memguard.sh` and ask again"
        )
    total = answer.invocations
    return (
        f"piped: {answer.piped} of {total} instrument invocations had a pipe in `cmd` "
        f"({answer.piped / total:.0%}) — {answer.unpiped} were a whole page read, "
        f"{answer.unknown} unclassifiable; window {answer.first_ts or '?'} -> "
        f"{answer.last_ts or '?'} · sha {answer.newest_sha[:12] or '—'}"
    )


def counts(answer: Answer) -> list[str]:
    """The brief's three rows, each with its share, and the reason a row is unclassifiable."""
    total = answer.invocations
    width = len("instrument invocations")
    rows = (
        ("piped", answer.piped),
        ("unpiped", answer.unpiped),
        ("unclassifiable", answer.unknown),
    )
    lines = [f"{'instrument invocations':<{width}}   {total}"]
    for label, count in rows:
        lines.append(f"  {label:<{width - 2}}   {count:<4} ({_fraction(count, total)})")
    for why, count in sorted(answer.why.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"      {count} x {why}")
    if not answer.why:
        lines.append(
            "      none: every instrument row this window held was a shell string under the cut"
        )
    return lines


def table(answer: Answer) -> list[str]:
    """One row per piped invocation: its session, the instrument it ran, and the reader it fed.

    The command's arguments are never printed (`adoption.first_command`'s rule: a receipt's `cmd`
    can carry a path or a token); the instrument's name and the pipe's consumer are the whole fact.
    """
    if not answer.piped_rows:
        return ["piped invocations: none"]
    return ["piped invocations (session: instrument | reader):"] + [
        f"  {row}" for row in answer.piped_rows
    ]


def population(answer: Answer) -> list[str]:
    """What the denominator is made of, printed as data so a reader can argue with the rule."""
    lines = [
        "instrument invocations by entry (from the lake's own command strings, none listed here):"
    ]
    for entry, count in answer.entries.most_common(12):
        lines.append(f"  {count:>4}  {entry}")
    if len(answer.entries) > 12:
        lines.append(
            f"  … {len(answer.entries) - 12} more entry name(s), "
            f"{sum(answer.entries.values())} rows in all"
        )
    readers = " · ".join(f"{one} {count}" for one, count in answer.consumers.most_common()) or "—"
    lines.append(f"pipe readers: {readers}")
    return lines


def caveats(answer: Answer) -> list[str]:
    """What this page cannot see, said plainly — a number reads as if it is all known."""
    notes = [
        "the gap this page cannot close: the guard records the command it was *handed* "
        "(`scripts/memguard.sh`), and a lane's `make X | tail -3` hands the guard only the "
        "recipe's payload — the pipe stays in the lane's shell and never reaches the lake, so "
        "every `make` row here is an unpiped recipe by construction and the piped share of "
        "`make` invocations is a floor, not a measurement",
        "and only a command run under the guard leaves a row: an instrument invoked without it is "
        "invisible to this page, and so is every read that slices a page without a pipe "
        "(`--limit`, `head` via `xargs`, a truncating `sed -n 1,3p`)",
        "the unit here is an invocation, not a session (the brief asks for rows). "
        "`scripts/adoption.py` counts sessions, because 'did a brief route one agent wrong' is a "
        "per-lane question; 'did the reader stop at the first screenful' is a per-read one",
        "a row is one command line, and a `bash -c 'a | tail; b'` line with a pipe on the "
        "non-instrument half is still counted piped: the row is the unit the guard wrote, and "
        "splitting it would be a second classifier over a string the guard already collapsed",
    ]
    if answer.unresolved:
        named = " · ".join(
            f"make {one} ({count})" for one, count in sorted(answer.unresolved.items())
        )
        notes.append(
            f"`{named}` target(s) whose recipe this Makefile reader did not resolve: their "
            "instrument-ness is unknown, so they are in neither column — `ifeq` blocks inside a "
            "recipe are where it stops"
        )
    if answer.rows and not answer.no_cmd:
        notes.append("every row folded carried a `cmd`: nothing was dropped for having no command")
    if answer.no_cmd:
        notes.append(
            f"{answer.no_cmd} row(s) carried no `cmd` at all: they cannot be called an instrument "
            "or not, and they are in none of the three columns"
        )
    if answer.unreadable:
        notes.append(
            f"{answer.unreadable} line(s) were not JSON and were skipped — the guard appends while "
            "other guards append, so a torn last line is expected and never fatal"
        )
    notes.append(
        "an instrument row is a row whose executed entry is a non-test script or module under "
        "`scripts/` or `harness/` (a `make <target>` resolved through the Makefile): tests, "
        "linters, `git` and shells are not instruments, and `harness/bin/observe` — the gate "
        "runner, no `.py` suffix — is not counted as one"
    )
    notes.append(
        "a pipe is a bare `|` token from `shlex(punctuation_chars=True)`, recursed into `sh -c` / "
        "`bash -c` scripts (`bash -c 'uv run python scripts/x.py | tail -3'` is a quoted script, "
        "re-tokenised like the shell would); a `|` inside a quoted argument (`grep -E 'a|b'`, "
        "`pytest -k 'a or b'`) is not one, and neither is a pipe inside a `$(...)` or backtick "
        "substitution (`cmd --dir $(ls | head -1)` pipes `ls`, not the instrument); a backtick "
        "the shell reads as a literal (`--pattern 'a`b'`) is an argument, not a substitution, "
        "and one that never pairs leaves the row unclassifiable"
    )
    notes.append(
        "an instrument invoked *inside* a substitution (`echo $(uv run python scripts/x.py | "
        "head -3)`) is not an instrument row here: the guard recorded `echo`, and the row is read "
        "at the head it really executes"
    )
    return notes


def render(answer: Answer) -> str:
    """The page: the line, the three counts, the window and sha, the population, the caveats."""
    lines = [rate_line(answer), "", *counts(answer), ""]
    lines.append(window(answer))
    lines += ["", *population(answer), ""]
    lines += table(answer)
    lines += ["", "caveats, because a number reads as if it is all known:"]
    lines += [f"  · {note}" for note in caveats(answer)]
    return "\n".join(lines)


# --- the entry point ---------------------------------------------------------------------------


def _flag(argv: list[str], name: str) -> tuple[str, int] | None:
    """`--name value` or `--name=value` at argv[i]; `(value, words consumed)` or None."""
    word = argv[0]
    if word == name and len(argv) > 1:
        return argv[1], 2
    if word.startswith(name + "="):
        return word.split("=", 1)[1], 1
    return None


def main(argv: list[str]) -> int:
    """Print the fraction, or refuse with exit 2 when there is no lake, or no instrument in it."""
    path: Path | None = None
    since = ""
    until = ""
    rest: list[str] = []
    index = 0
    while index < len(argv):
        word = argv[index]
        got = _flag(argv[index:], "--path")
        if got is not None:
            path, used = Path(got[0]), got[1]
            index += used
            continue
        got = _flag(argv[index:], "--since")
        if got is not None:
            since, used = got
            index += used
            continue
        got = _flag(argv[index:], "--until")
        if got is not None:
            until, used = got
            index += used
            continue
        rest.append(word)
        index += 1
    for flag, value in (("--since", since), ("--until", until)):
        if value and adoption.iso_bound(value, flag) is None:
            print(
                f"piped: {flag} {value!r} is not an ISO-8601 UTC stamp, so no window can be "
                "stated — nothing measured. Type it as the lake writes it: "
                f"`{flag} 2026-12-15T00:00:00Z`",
                file=sys.stderr,
            )
            return 2
    if since and until and since > until:
        print(
            f"piped: --since {since} is after --until {until}: an empty window asked for by hand, "
            "not a finding — nothing measured",
            file=sys.stderr,
        )
        return 2
    if rest:
        print(
            f"piped: no such argument {rest} — nothing measured\n"
            f"usage: piped.py [--path {adoption.RECEIPTS_NAME}] [--since TS] [--until TS]"
            "   (TS is ISO-8601 UTC, e.g. 2026-12-15T00:00:00Z)",
            file=sys.stderr,
        )
        return 2
    target = path if path is not None else adoption.receipts_path()
    answer = read(target, since=since, until=until)
    if answer is None:
        print(
            f"piped: NOT MEASURED — no readable {adoption.RECEIPTS_NAME} at {target}. A lake "
            "nobody can open is not `0 of 0`: run an instrument under `scripts/memguard.sh` and "
            "ask again",
            file=sys.stderr,
        )
        return 2
    print(render(answer))
    if not answer.measured():
        print(
            f"piped: MEASURED NOTHING — {target} holds 0 instrument invocations in the window, so "
            "there is no fraction to print. `0 of 0` is not `0 of N`",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
