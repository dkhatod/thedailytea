"""`make adoption`: did this session reach for the newer form, and what does the page actually know?

On the night of 15 Dec the harness built a better form of three commands and the receipts lake shows
lanes running the old one against it. Measured on the lake's 458 rows since 14:00Z (the command is
in the docstring of `tests/test_adoption.py`, so this number is re-derived on every run):

- **bare `uv run pytest`** instead of `make tests` -- the old form exits with `| tail`'s exit code,
  cannot tell a collection error from a passing suite, and leaves no receipt naming what was
  selected. It was typed **156** times; `make tests` **0**.
- **whole-tree `make verify-static`** instead of `make verify-static-changed` -- 20 rows against 17.
- **`make verify-fast`**, the whole gate, instead of `make verify-changed` -- 1 row against 0.

Nothing told the lanes. This page does, and it is built on one rule the report's own readers already
follow: **count sessions, never invocations**. One lane running bare pytest forty times is *one*
bypassing session; a page that printed forty would say the harness is unloved when it means one
brief routed one agent wrong. The manager's question -- "did the brief I wrote route anyone to the
better command?" -- is a per-lane question, and a per-invocation table cannot answer it.

Four things make it evidence rather than a scoreboard:

1. **The denominator is printed, and its two failures are different sentences.** Sessions in the
   lake, sessions with any command, sessions with a receipt. `0 of 0 measured` means the lake held
   nothing -- nobody bypassed *and nobody worked* -- and it must never read as `0 of N`, a green
   rate over real work. An empty or missing lake exits **2**: absence is not a pass, the repo's rule
   everywhere else.
2. **"A receipt landed" is `kit_corroborated is True`**, from `harness/session/receipts_rows.py` --
   the one rule the report is allowed to call adoption with. 362 of tonight's 458 rows carry no kit
   at all, which is exactly what the old forms leave behind.
3. **The three pairs and their spellings are data**, printed under the table, so a reader can argue
   with the rule that produced a number instead of only with the number (`CAPACITY`'s mapping, same
   reason). A command that is neither form is `—`, not a bypass: `make selftest` is not an old
   `make tests`.
4. **The session is the receipt's own identity**, `lane` then `branch`, and the rows that carry
   neither are *one* session called `(detached)` and counted in the caveats -- never silently
   dropped, never split into forty.

`--path FILE` reads a lake other than `run_root()/receipts.jsonl` (the owner is
`harness/bin/tdt_test_visibility/lake_receipts.py::receipts_path`, which is `home.run_root()`, never
a hardcoded `~`). Any other argument is a refusal: a mode nobody audited must not read green.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# `ROOT` only: `harness/bin/harness.py` is a *module* named `harness`, so putting `harness/bin` on
# the path first makes `import harness.bin.…` fail with "'harness' is not a package" -- the exact
# shadow `scripts/evidence.py` avoids by importing `tdt_test_visibility.home` from that dir instead.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.bin.tdt_test_visibility.lake_receipts import (  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT
    RECEIPTS_NAME,
    receipts_path,
)
from harness.session.receipts_rows import kit_corroborated  # noqa: E402

#: The lake's own timestamp shape, and the only thing a window bound may be. A bound that is not a
#: timestamp does not fail loudly by itself: `--since not-a-date` sorts above every stamp (so it
#: discards everything and the page says MEASURED NOTHING), while `--until not-a-date` sorts above
#: every stamp too and therefore discards *nothing* -- printing the all-time rate as if it were the
#: window asked for. One validates, both are refused, and neither can be silently a no-op.
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def iso_bound(value: str, flag: str) -> str | None:
    """The bound, or None when it is not an ISO-8601 UTC stamp this lake can compare."""
    if STAMP.match(value):
        return value
    return None


@dataclass(frozen=True)
class Pair:
    """One command the harness has two forms of, and the words a reader acts on."""

    key: str
    older: str
    newer: str
    next_cmd: str
    why: str


#: The three pairs, in the order the top line names them. `why` is the cost of the old form, in the
#: one clause a lane can check; `next_cmd` is what it types instead, and is what the top line prints
#: for whichever old form is most common tonight -- a diagnosis with no next command is a complaint.
PAIRS: tuple[Pair, ...] = (
    Pair(
        key="pytest",
        older="bare `uv run pytest`",
        newer="`make tests`",
        next_cmd="make tests FILES=<file> WHY=<why>",
        why="it exits with `| tail`'s code and leaves no receipt naming the selection",
    ),
    Pair(
        key="static",
        older="whole-tree `make verify-static`",
        newer="`make verify-static-changed`",
        next_cmd="make verify-static-changed",
        why="it lints the whole tree to answer a question about this branch's files",
    ),
    Pair(
        key="gate",
        older="`make verify-fast`",
        newer="`make verify-changed`",
        next_cmd="make verify-changed BASE=<integration-ref>",
        why="it runs the whole gate for a branch that changed three files",
    ),
)

PAIR_BY_KEY = {pair.key: pair for pair in PAIRS}


# The classifier is `harness/session/commands.py`, imported rather than copied: the DuckDB lake
# stores that same verdict at ingest (`commands.index_fields`), so the raw fraction and the lake's
# fraction cannot drift into two different answers. Re-exported under the names this file's tests
# have always used.
from harness.bin.tdt_test_visibility.commands import (  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT
    DETACHED,
    session_of,
    verdict,
    words,
)

#: The name this file and its tests have always used for the receipt's session identity.
session_name = session_of


def first_command(cmd: object) -> str:
    """The form of a session's first command, never its arguments.

    A receipt's `cmd` can carry a path or a token, which is why
    `harness/session/receipts_rows.py` refuses to copy it into a row. The words up to the first
    path, assignment or flag are the form (`make verify-static`, `verdict in python -m pytest`) and
    they cannot carry a payload, so the page names what a lane typed without reproducing its input.
    """
    keep: list[str] = []
    for word in words(cmd):
        if "/" in word or "=" in word or (word.startswith("-") and word != "-m"):
            break
        keep.append(word)
        if len(keep) == 3:
            break
    return " ".join(keep) or "?"


# --- the session, which is the unit -------------------------------------------------------------


@dataclass
class Session:
    """One lane's night: what it ran, what landed as a receipt, and which old forms it reached for.

    `commands` counts invocations and `bypasses` counts *forms*, so the three numeric columns are
    disjoint by construction (`scoped + bypassed + neither == commands`) even though one session can
    bypass in two ways in the same night.
    """

    name: str
    commands: int = 0
    scoped: int = 0
    receipts: int = 0
    bypasses: dict[str, int] = field(default_factory=dict)
    first: str = ""
    unattributed_rows: int = 0

    @property
    def bypassed(self) -> int:
        """How many of this session's invocations used an old form."""
        return sum(self.bypasses.values())

    @property
    def rank(self) -> tuple[int, int]:
        """Red first: most bypass invocations, then most work. A reader acts on the top row."""
        return (-self.bypassed, -self.commands)


@dataclass
class Answer:
    """The page: every session, and the three denominators a rate over sessions needs."""

    path: Path
    rows: int
    unreadable: int
    sessions: list[Session]
    first_ts: str = ""
    last_ts: str = ""
    classes: dict[str, int] = field(default_factory=dict)
    bytes_measured: int = 0
    bytes_null: int = 0
    bytes_absent: int = 0
    since: str = ""
    until: str = ""

    @property
    def named(self) -> int:
        """Sessions in the lake: one per identity the receipts carry."""
        return len(self.sessions)

    @property
    def commanded(self) -> int:
        """Sessions with any command -- what the denominators `0 of N` and `N of N` count."""
        return sum(1 for one in self.sessions if one.commands)

    @property
    def with_receipt(self) -> int:
        """Sessions whose night contains at least one `kit_corroborated` row."""
        return sum(1 for one in self.sessions if one.receipts)

    @property
    def using_scoped(self) -> int:
        """Sessions that reached for a newer form at least once."""
        return sum(1 for one in self.sessions if one.scoped)

    @property
    def invocations(self) -> int:
        """Every guarded invocation the window holds: the widest population on the page."""
        return sum(one.commands for one in self.sessions)

    @property
    def scoped_invocations(self) -> int:
        """Invocations of a newer form -- the numerator of the smallest fraction here."""
        return sum(one.scoped for one in self.sessions)

    @property
    def bypassing(self) -> list[Session]:
        return [one for one in self.sessions if one.bypassed]

    def counted(self, key: str) -> int:
        """Invocations in the lake that used old form `key`, across every session."""
        return sum(one.bypasses.get(key, 0) for one in self.sessions)

    def measured(self) -> bool:
        """Whether there was a session to measure at all. False is `0 of 0`, never a green 0."""
        return self.named > 0


def read(path: Path, since: str = "", until: str = "") -> Answer | None:
    """Parse every row of `path`, or None when the lake is absent or cannot be read.

    None is a *finding*, never an empty lake: `render` turns it into exit 2 with the path named,
    because a page that printed `0 of 0` for a lake nobody could open would be the exact defect
    this instrument exists to name.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found: dict[str, Session] = {}
    unreadable = 0
    rows = 0
    stamps: list[str] = []
    classes: dict[str, int] = {}
    bytes_measured = bytes_null = bytes_absent = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            receipt = json.loads(line)
        except ValueError:
            unreadable += 1
            continue
        if not isinstance(receipt, dict):
            unreadable += 1
            continue
        # The window is applied per ROW, before anything is folded: a session is a lane's whole
        # night, and cutting rows inside one would print a fraction over a period no lane worked.
        # `ts` is `...T..:..:..Z`, so a lexical compare is a time compare.
        stamp = receipt.get("ts")
        if isinstance(stamp, str) and ((since and stamp < since) or (until and stamp > until)):
            continue
        rows += 1
        kind = receipt.get("class")
        if isinstance(kind, str) and kind:
            classes[kind] = classes.get(kind, 0) + 1
        # Three states, never two: `0 measured` alone cannot say whether nobody's guard wrote the
        # field, or every guard that wrote it could not see the stream.
        if "bytes_out" not in receipt:
            bytes_absent += 1
        elif isinstance(receipt.get("bytes_out"), int) and not isinstance(
            receipt.get("bytes_out"), bool
        ):
            bytes_measured += 1
        else:
            bytes_null += 1
        if isinstance(stamp, str):
            stamps.append(stamp)
        name = session_name(receipt)
        one = found.setdefault(name, Session(name=name, first=first_command(receipt.get("cmd"))))
        one.commands += 1
        if kit_corroborated(receipt) is True:
            one.receipts += 1
        scoped, old = verdict(receipt.get("cmd"))
        if scoped:
            one.scoped += 1
        for key in old:
            one.bypasses[key] = one.bypasses.get(key, 0) + 1
        if name == DETACHED:
            one.unattributed_rows += 1
    return Answer(
        path=path,
        rows=rows,
        unreadable=unreadable,
        sessions=sorted(found.values(), key=lambda one: one.rank),
        first_ts=min(stamps) if stamps else "",
        last_ts=max(stamps) if stamps else "",
        classes=classes,
        bytes_measured=bytes_measured,
        bytes_null=bytes_null,
        bytes_absent=bytes_absent,
        since=since,
        until=until,
    )


# --- the page ----------------------------------------------------------------------------------


def rate_line(answer: Answer) -> str:
    """The one line a lane acts on: the rate, **whose** rate it is, and the next command.

    The population is in the sentence because a fraction without one is a number a reader supplies
    a meaning for -- five defensible adoption fractions can be computed from this one lake (of
    invocations, of sessions, of sessions with a receipt, of lanes that used the guard at all, and
    of any of those inside a window), and a page that printed one of them bare would be asking to be
    quoted as a fleet rate. It is not one: a session exists only where somebody already ran under
    the guard, so this is a rate **among lanes that already used the guard**, in the window printed
    below. The ladder is in `fractions`, and the manager reads this line for the routing question.
    """
    if not answer.measured():
        return (
            f"adoption: 0 of 0 measured — no session in {answer.path} ran a guarded command, so "
            "there is no rate. Not a green 0: run something under `scripts/memguard.sh` (or "
            "`make tests`) and ask again"
        )
    named, scoped, guarded = answer.named, answer.using_scoped, answer.with_receipt
    among = f"{scoped} of {guarded} ({scoped / guarded:.0%})" if guarded else "0 of 0"
    verdict_text = (
        f"adoption: {scoped} of {named} sessions used a scoped command ({scoped / named:.0%}); "
        f"among the {guarded} session(s) that used the guard at all, {among} — a self-selected "
        "population, not a fleet"
    )
    bypassing = answer.bypassing
    if not bypassing:
        return f"{verdict_text}; none ran an old form"
    counted = ", ".join(
        f"{PAIR_BY_KEY[key].older} in {answer.counted(key)} invocation(s)"
        for key in PAIR_BY_KEY
        if answer.counted(key)
    )
    worst = max(PAIR_BY_KEY, key=lambda key: answer.counted(key))
    return (
        f"{verdict_text}; {len(bypassing)} ran an old form ({counted}). "
        f"Next: `{PAIR_BY_KEY[worst].next_cmd}` — {PAIR_BY_KEY[worst].why}"
    )


def _fraction(part: int, whole: int) -> str:
    """`7 of 33 (21%)`, or `0 of 0 (—)` -- a percentage of nothing is not 0%."""
    return f"{part} of {whole} ({part / whole:.0%})" if whole else f"{part} of 0 (—)"


def fractions(answer: Answer) -> list[str]:
    """Every defensible fraction this lake supports, each with the population it divides by.

    Printed together because they differ by an order of magnitude and any one of them can be
    quoted as "adoption". The smallest is invocations (one lane typing a scoped command inside a
    night of bare pytest); the largest is among sessions that used the guard at all. A reader who
    wants one number has to say which question they are asking, out loud.
    """
    return [
        "fractions, each with the population it is a fraction of:",
        f"  scoped invocations / invocations                        "
        f"{_fraction(answer.scoped_invocations, answer.invocations)}",
        f"  scoped sessions / all sessions in the window            "
        f"{_fraction(answer.using_scoped, answer.named)}",
        f"  scoped sessions / sessions with a corroborated kit      "
        f"{_fraction(answer.using_scoped, answer.with_receipt)}",
        f"  sessions with a corroborated kit / all sessions         "
        f"{_fraction(answer.with_receipt, answer.named)}",
    ]


def table(answer: Answer) -> list[str]:
    """One row per session: what it ran, what landed, what it reached for, and its first command.

    Every column is as wide as its own data -- a session name or a form list is never cut, because a
    table whose first job is naming a lane must not be the reason a lane cannot be named.
    """
    forms = {
        one.name: ", ".join(
            f"{key}:{count}" for key, count in sorted(one.bypasses.items(), key=lambda kv: -kv[1])
        )
        for one in answer.sessions
    }
    name_width = max([len("lane / session"), *(len(one.name) for one in answer.sessions)])
    form_width = max([len("bypasses"), *(len(text) for text in forms.values())])
    lines = [
        f"{'lane / session':<{name_width}}  {'commands':>8}  {'scoped':>6}  {'receipts':>8}  "
        f"{'bypasses':<{form_width}}  first command"
    ]
    for one in answer.sessions:
        lines.append(
            f"{one.name:<{name_width}}  {one.commands:>8}  {one.scoped:>6}  {one.receipts:>8}  "
            f"{(forms[one.name] or '—'):<{form_width}}  {one.first}"
        )
    return lines


def denominators(answer: Answer) -> list[str]:
    """The three counts the rate is a fraction of -- printed even when the rate is `0 of 0`.

    `sessions in the lake` and `sessions with any command` are equal for every lake the guard
    writes, because a session exists only as a receipt row. They are printed as two columns anyway:
    a reader who knows why they agree can see that they agree, and one who assumes they must agree
    would not notice the day a row arrives with no command in it.

    The window is on the page because a rate is a fraction of a *period*: a lake keeps growing while
    the reader reads it, and a page that did not say which rows it folded could not be re-derived.
    `--since`/`--until` cut that period, which is what makes two checkouts comparable: the same
    window over the same lake is the same fraction, and a window is a thing a reviewer can state.

    `unparsed` is printed even when it is 0. A skipped line is a study leaving the denominator,
    and a page that mentioned it only when it was non-zero would make its absence
    indistinguishable from its never having been counted.
    """
    asked = (
        f"{answer.since or 'start'} -> {answer.until or 'now'}"
        if (answer.since or answer.until)
        else "the whole lake (no window asked for; state one with --since/--until)"
    )
    lines = [
        f"window asked: {asked}",
        f"rows: {answer.rows} ({answer.first_ts or '?'} -> {answer.last_ts or '?'})",
        f"sessions: {answer.named} in the lake · {answer.commanded} with any command · "
        f"{answer.with_receipt} with a receipt (a `kit` the guard corroborated)",
        f"unparsed: {answer.unreadable} line(s) were not a JSON object and are in neither count",
        "class: "
        + (" · ".join(f"{one} {count}" for one, count in sorted(answer.classes.items())) or "—"),
        # The bytes column in three parts: measured, measured-as-impossible, never written. The
        # single `0 measured` this page used to print was the same sentence for all three states.
        f"bytes_out: {answer.bytes_measured} measured · {answer.bytes_null} unmeasurable (null: a "
        f"terminal or a pipe) · {answer.bytes_absent} row(s) written before the field existed",
    ]
    return lines


def mapping() -> list[str]:
    """The three pairs as data, so a reader can argue with the rule instead of the number."""
    lines = ["old form -> newer form (what makes a row a bypass):"]
    for pair in PAIRS:
        lines.append(f"  {pair.older:<38}-> {pair.newer}")
        lines.append(f"  {'':<38}   next: {pair.next_cmd}  ({pair.why})")
    return lines


def caveats(answer: Answer) -> list[str]:
    """What this page cannot see, said plainly -- a table reads as if it is all known."""
    notes = []
    detached = [one for one in answer.sessions if one.name == DETACHED]
    if detached:
        notes.append(
            f"{detached[0].unattributed_rows} row(s) carry no lane and a HEAD branch: they are "
            f"counted as ONE session, `{DETACHED}`, because the guard recorded no identity and "
            "inventing one would be a second guess on top of a missing field"
        )
    if answer.unreadable:
        notes.append(
            f"{answer.unreadable} line(s) were not JSON and were skipped -- the guard appends "
            "while other guards append, so a torn last line is expected and never fatal"
        )
    if answer.counted("gate"):
        notes.append(
            "a whole `make verify-fast` is the integration floor at a merge point, not a bypass: "
            "it is counted because a lane pays the same 40 minutes for a branch that changed three "
            "files, and the table says which session paid it"
        )
    notes.append(
        "the unit is a session, never an invocation: one lane running bare pytest forty times is "
        "one bypassing session, and the `commands` column is where the forty is counted"
    )
    notes.append(
        "a receipt proves a command started under the guard, never that it answered, and a name "
        "typed inside `sh -c '...'` is text in one word, so it is neither form here"
    )
    return notes


def render(answer: Answer) -> str:
    """The page: the line, then the table, then the denominator, then the rule and the caveats."""
    lines = [rate_line(answer), "", *fractions(answer), ""]
    lines += table(answer)
    lines += ["", *denominators(answer), ""]
    lines += mapping()
    lines += ["", "caveats, because a table reads as if it is all known:"]
    lines += [f"  · {note}" for note in caveats(answer)]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    """Print the rate, or refuse with exit 2 when there is no lake to measure a rate in."""
    path: Path | None = None
    since = ""
    until = ""
    rest: list[str] = []
    index = 0
    while index < len(argv):
        word = argv[index]
        if word == "--path" and index + 1 < len(argv):
            path = Path(argv[index + 1])
            index += 2
            continue
        if word.startswith("--path="):
            path = Path(word.split("=", 1)[1])
            index += 1
            continue
        if word in {"--since", "--until"} and index + 1 < len(argv):
            if word == "--since":
                since = argv[index + 1]
            else:
                until = argv[index + 1]
            index += 2
            continue
        if word.startswith("--since=") or word.startswith("--until="):
            key, value = word.split("=", 1)
            if key == "--since":
                since = value
            else:
                until = value
            index += 1
            continue
        rest.append(word)
        index += 1
    for flag, value in (("--since", since), ("--until", until)):
        if value and iso_bound(value, flag) is None:
            print(
                f"adoption: {flag} {value!r} is not an ISO-8601 UTC stamp, so no window can be "
                "stated — nothing measured. Type it as the lake writes it: "
                "`--"
                f"{flag.lstrip('-')} 2026-12-15T00:00:00Z` (a bare date would silently mean "
                "'before the day' for --until)",
                file=sys.stderr,
            )
            return 2
    if since and until and since > until:
        print(
            f"adoption: --since {since} is after --until {until}: an empty window asked for by "
            "hand, not a finding — nothing measured",
            file=sys.stderr,
        )
        return 2
    if rest:
        print(
            f"adoption: no such argument {rest} — nothing measured\n"
            f"usage: adoption.py [--path {RECEIPTS_NAME}] [--since TS] [--until TS]"
            "   (TS is ISO-8601 UTC, e.g. 2026-12-15T00:00:00Z)",
            file=sys.stderr,
        )
        return 2
    target = path if path is not None else receipts_path()
    answer = read(target, since=since, until=until)
    if answer is None:
        print(
            f"adoption: NOT MEASURED — no readable {RECEIPTS_NAME} at {target}. A lake nobody can "
            "open is not `0 of 0`: run something under `scripts/memguard.sh` and ask again",
            file=sys.stderr,
        )
        return 2
    print(render(answer))
    if not answer.measured():
        # The page is still printed -- the denominator is the answer -- but exit 2 says it
        # measured nothing, so no caller can read an empty lake as a clean adoption record.
        print(
            f"adoption: MEASURED NOTHING — {target} holds 0 sessions, so there is no rate to "
            "print. `0 of 0` is not `0 of N`",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
