"""Where one fact on the report page comes from: a file a tool owns, or that tool's own output.

`scripts/report.py` decides what the page looks like; this module decides what is true. It exists
as its own file because the two responsibilities are different — a reader here answers "what did
the artefact say", a renderer there answers "how does a stranger read it" — and because the page
module passed the 700-line ceiling the moment the seven readers were inline.

**One rule, and it is the reason this file exists: nothing is typed.** Each reader either returns
a value with the command or path that produced it, or a `Cell` that is not measured and carries
the reason. There is no fallback constant, no default and no `or 0`, because a plausible number
from a source that was not read is the defect this whole page exists to catch.

A slow fact (the example sweep is 50 s, a mutation probe is minutes) is read from a captured
artefact under `harness/report/sources/`, in one of two shapes: a header naming who produced the
line (`# via:`), the tree (`# sha:`) and the day (`# at:`) followed by the tool's own line, or —
when the tool writes JSON — a document carrying `sha` and `at` itself. Either way an artefact
without the tree it was measured on is refused by name, because a bare number in a file is a
transcription, not evidence. `make report ARGS=--capture` re-takes them; `capture()` below is
that command.

Nothing here renders and nothing here decides an exit code.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import kill_map  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

Ran = proc.Ran
#: How one live fact is measured. A test passes its own to answer without a child process.
Runner = Callable[[Sequence[str]], Ran]

REPORT_DIR = Path("harness") / "report"
SOURCES = REPORT_DIR / "sources"


# --- the page's data -----------------------------------------------------------------------
@dataclass(frozen=True)
class Cell:
    """One measured value, or the reason it is not measured.

    `live` means the fact is re-measured on every run, so a committed page may hold an older value
    and `--check` must not compare it blindly. `unpinned` means no commit pins the value — a
    lake-derived number moves with use, a tree-wide file count moves on every landing that adds or
    removes a file — so `--check` never compares it. `source` is always the producer: a command to
    type, or a path to read. `why` is only set when `measured` is false.
    """

    text: str
    source: str
    measured: bool = True
    why: str = ""
    live: bool = True
    unpinned: bool = False


@dataclass(frozen=True)
class Row:
    """A fact, its cells, and the one place its rules live."""

    label: str
    owner: str
    cells: tuple[Cell, ...] = field(default_factory=tuple)


# --- reading one fact ----------------------------------------------------------------------
def _not_measured(source: str, why: str, *, live: bool = True) -> Cell:
    return Cell(text="", source=source, measured=False, why=why, live=live)


def _read_json(path: Path) -> Any:
    """One JSON document, or the reason it cannot be read — never an exception out of the page."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return _Unreadable(f"{path.name} is missing")
    except ValueError:
        return _Unreadable(f"{path.name} is undecodable (not JSON)")


class _Unreadable:
    """A source that exists in name only. Distinguishes "absent" from "empty" in a reason."""

    def __init__(self, why: str) -> None:
        self.why = why


def _argv(display: str) -> list[str]:
    """The argv for a display command, using the interpreter already running (`uv run` is slow)."""
    words = display.split()
    if words[:3] == ["uv", "run", "python"]:
        return [sys.executable, *words[3:]]
    return words


def _first(text: str) -> str:
    """A child's first non-empty line: the part of a refusal that names the reason."""
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def _refused(result: Ran, display: str) -> Cell:
    said = _first(result.stdout) or _first(result.stderr) or "no output"
    return _not_measured(display, f"the tool refused: exit {result.code} — {said}")


# --- fact 1: defect replay -----------------------------------------------------------------
def defect_replay(root: Path) -> Cell:
    """Read by `scripts/defect_replay.py`, which alone decides what a replay counts as."""
    path = root / "scripts" / "defect_corpus.json"
    document = _read_json(path)
    if isinstance(document, _Unreadable):
        return _not_measured(
            "scripts/defect_corpus.json",
            f"{document.why} — run `make defect-replay` to build one",
            live=False,
        )
    if not isinstance(document, dict) or not isinstance(document.get("sample"), dict):
        return _not_measured(
            "scripts/defect_corpus.json",
            "has no `sample` block — not a corpus this page can read",
            live=False,
        )
    sample, measured = document["sample"], document.get("measured", {})
    caught, missed = sample.get("caught"), sample.get("missed")
    replays, error = sample.get("replays"), sample.get("error")
    if (
        not isinstance(caught, int)
        or not isinstance(missed, int)
        or not isinstance(replays, int)
        or not isinstance(error, int)
    ):
        return _not_measured(
            "scripts/defect_corpus.json",
            "its `sample` block lacks a whole-number caught/missed/replays/error",
            live=False,
        )
    replayable = caught + missed
    rate = f"{round(100 * caught / replayable)} %" if replayable else "no rate (nothing replayable)"
    text = (
        f"{caught} caught of {replayable} replayable ({rate}) · {missed} missed · "
        f"{error} could not replay, of {replays} attempts · "
        f"{measured.get('candidates', '?')} defects mined from "
        f"{measured.get('commits_mined', '?')} commits"
    )
    when = measured.get("at", "undated")
    return Cell(text=text, source=f"scripts/defect_corpus.json (taken {when})", live=False)


# --- fact 2: mutation floor ----------------------------------------------------------------
def mutation_floor(root: Path) -> tuple[Cell, ...]:
    """Every kill map and every refusal the probe left in `sources/`, in file-name order.

    A kill map is the probe's own JSON (`kill_map.is_kill_map` is the one owner of its shape), so
    the percentage is computed from `killed`/`judged` rather than copied from a summary line. Which
    files are maps is `kill_map.maps`' answer: the layout mirrors the module's path, so a flat
    `glob` here would show a tree of nested maps as "no kill map".
    """
    sources = root / SOURCES
    cells: list[Cell] = []
    location = SOURCES / "kill-map"
    for path in kill_map.maps(sources / "kill-map"):
        shown = path.relative_to(sources / "kill-map").as_posix()
        document = _read_json(path)
        if not isinstance(document, dict) or not kill_map.is_kill_map(document):
            cells.append(
                _not_measured(
                    f"{location}/{shown}",
                    "is not a kill map (kill_map.is_kill_map refused it)",
                    live=False,
                )
            )
            continue
        judged, killed = document.get("judged", 0), document.get("killed", 0)
        if not judged:
            cells.append(
                _not_measured(
                    f"{location}/{shown}",
                    "judged no mutants — the probe could not score this module",
                    live=False,
                )
            )
            continue
        text = (
            f"{document['module']} — {killed} of {judged} judged mutants killed "
            f"({round(100 * killed / judged)} %) · {document.get('survived', '?')} survived · "
            f"taken {document.get('at', 'undated')}"
        )
        cells.append(Cell(text=text, source=f"{location}/{shown} (`--keep-kills`)", live=False))
    if not cells:
        return (
            _not_measured(
                f"{location}/",
                "no kill map: run `make mutation-score MODULE=<file> "
                'ARGS="--keep-kills .cache/tdt-visibility/test-value/kill-map"` '
                "(minutes per module) and copy the JSON with `make report ARGS=--capture`",
                live=False,
            ),
        )
    return tuple(cells)


# --- fact 3: static delta ------------------------------------------------------------------
DELTA = "uv run python scripts/static_delta.py --base origin/main"
_DELTA_CHECK = re.compile(r"^(?P<name>\w+): (?P<intro>\d+) introduced")


def static_delta(run: Runner) -> Cell:
    """Is this red mine? The tool attributes; this page only quotes its arithmetic."""
    result = run(_argv(DELTA))
    introduced = [match for match in map(_DELTA_CHECK.match, result.stdout.splitlines()) if match]
    if not introduced:
        return _refused(result, DELTA)
    total = sum(int(match.group("intro")) for match in introduced)
    parts = " · ".join(f"{match.group('name')} {match.group('intro')}" for match in introduced)
    fixed = sum(int(n) for n in re.findall(r", (\d+) fixed", result.stdout))
    text = f"{total} introduced ({parts}) · {fixed} fixed by this tree"
    return Cell(text=text, source=DELTA)


# --- fact 4: sizes --------------------------------------------------------------------------
SIZES = "uv run python scripts/check_sizes.py --quiet"
_QUIET = re.compile(
    r"size: (?P<files>\d+) files, (?P<budgets>\d+) budgets, "
    r"(?P<over>\d+) over budget, (?P<ceiling>\d+) over ceiling"
)


def sizes(run: Runner) -> tuple[Cell, ...]:
    """Named debt, not growth: `check_sizes.py` owns that. Counts are `unpinned`, not compared."""
    result = run(_argv(SIZES))
    match = _QUIET.search(result.stdout)
    if not match:
        return (_refused(result, SIZES),)
    over, ceiling = int(match.group("over")), int(match.group("ceiling"))
    debt = " (named debt, not growth)" if ceiling else ""
    files, budgets = match.group("files"), match.group("budgets")
    return (
        Cell(text=f"{over} over budget · {ceiling} over the hard ceiling{debt}", source=SIZES),
        Cell(f"{files} files · {budgets} with a recorded budget", SIZES, unpinned=True),
    )


# --- fact 5: examples ----------------------------------------------------------------------
#: The sweep, and the document it writes: `--json` is the same run, so the page reads counts and
#: the tree they were measured on instead of transcribing the tool's stdout (two runs on one tree
#: gave 3 disagreed in 49 s and 1 in 15 s — a tail is not an artefact).
EXAMPLES = "uv run python scripts/check_examples.py"
EXAMPLES_JSON = "examples.json"
#: Every key the page needs; a document missing one is NOT MEASURED, never a partial sentence.
_EXAMPLE_KEYS = ("examples", "ran", "skipped", "disagreed", "unrunnable", "seconds", "at", "sha")


def examples(root: Path) -> Cell:
    """Read from the captured artefact: the sweep is 50 s, well past what one page may spend."""
    return _captured_json(root, EXAMPLES_JSON, EXAMPLES, _example_text)


def _example_text(document: dict[str, Any]) -> str | None:
    """The page's sentence, from the counts the tool wrote — every number the run produced."""
    if any(key not in document for key in _EXAMPLE_KEYS):
        return None
    masked = document.get("make-masked")
    return (
        f"{document['examples']} examples · {document['ran']} ran · "
        f"{document['skipped']} skipped · {document['disagreed']} disagreed"
        + (f" ({masked} make-masked)" if masked is not None else "")
        + f" · {document['seconds']} s"
    )


# --- fact 6: the gate census ---------------------------------------------------------------
# `--map`: the default page carries the target drift but not the *named* line ("N of N name the
# decision they change"), and this fact is both numbers. It read the default until the default
# became the brief, and then reported `the tool refused: exit 0` — a page that answers is not a
# page that answers this question.
CENSUS = "uv run python scripts/explain.py --map"
_TARGETS = re.compile(r"# (?P<gates>\d+) gates catalogued; (?P<targets>\d+) make targets")
_NAMED = re.compile(r"# (?P<named>\d+) of (?P<total>\d+) name the decision they change")


def gates_with_a_decision(run: Runner) -> tuple[Cell, ...]:
    """`make explain ARGS=--map`'s own census: the page asks the owner, it does not count the
    catalogue. Two cells, two owners: "N of N name the decision they change" is the catalogue
    audit a commit pins and `--check` compares. The target count is drift — a landing that adds a
    target moves it and `scripts/tests/test_explain_targets.py` already gates the catalogue
    against the Makefile — so it is `unpinned`: stamped with the tree, never compared.
    """
    result = run(_argv(CENSUS))
    targets, named = _TARGETS.search(result.stdout), _NAMED.search(result.stdout)
    if not targets or not named:
        return (_refused(result, CENSUS),)
    unclassified = re.search(r"(\d+) unclassified", result.stdout)
    audit = f"{named['named']} of {named['total']} gates name the decision they change"
    drift = (
        f"{targets['targets']} make targets, "
        f"{unclassified[1] if unclassified else '?'} unclassified"
    )
    return (Cell(audit, CENSUS), Cell(drift, CENSUS, unpinned=True))


# --- fact 7: unscored channels -------------------------------------------------------------
MTTC = "uv run python harness/bin/observe mttc"
#: The tool's own legend: 0 measured, 3 UNKNOWN, 2 measured nothing, 1 a broken lake. **3 is a
#: measurement** — "insufficient history" is the finding, and rendering it as NOT MEASURED would
#: hide it behind the harness's own wording. **2 is not**: a page that turns "measured nothing"
#: into a value is the zero this page exists to refuse.
_MTTC_MEASURED = frozenset({0, 3})


def mttc(run: Runner, root: Path) -> Cell:
    """The harness's own number, by its own four codes — never by whether the exit was zero.

    An `unpinned` fact: it reads the visibility lake, which grows with use, so two trees at one
    commit disagree and no commit can pin the value. `--check` never compares it; the row that
    taught the rule.
    """
    result = run(_argv(MTTC))
    said = [line.strip() for line in (result.stderr + result.stdout).splitlines() if line.strip()]
    last = _relative(said[-1], root) if said else "no output"
    if result.code not in _MTTC_MEASURED:
        legend = "measured nothing" if result.code == 2 else f"exit {result.code}"
        return _not_measured(MTTC, f"{legend} — {last}")
    line = next((one for one in reversed(said) if "MTTC" in one), "")
    if not line:
        return _refused(result, MTTC)
    return Cell(
        text=_relative(line.replace("observer error: ", "").strip(), root),
        source=MTTC,
        unpinned=True,
    )


def _relative(line: str, root: Path) -> str:
    """A tool's line with this checkout's absolute path made relative.

    Two trees that measure the same thing must render the same page, and a temp-directory path in
    a committed page leaks where it was built and reads as content to the drift check.
    """
    here = str(root.resolve())
    return line.replace(f"{here}/", "").replace(here, ".")


def s2_specificity(root: Path) -> Cell:
    """The study's own verdict, captured from its RESULT.md (which is untracked)."""
    return _captured(
        root,
        "s2-specificity.txt",
        "harness-local/.../studies/s2-specificity/RESULT.md",
        lambda line: line,
    )


def s4_discovery(root: Path) -> Cell:
    """No owner: S4's status is prose in STUDIES.md and nothing writes it as data. A finding."""
    return _captured(root, "s4-discovery.txt", "docs/harness/STUDIES.md", lambda line: line)


# --- captured artefacts --------------------------------------------------------------------
def _captured(root: Path, name: str, display: str, summarise: Callable[[str], str | None]) -> Cell:
    """One captured artefact: a header naming its command, sha and date, then the tool's own line.

    The header is what makes the number checkable later: a stranger can re-run the command at the
    sha and compare. A file without the header is not an artefact this page will read, because a
    bare number in a file is exactly the transcription this page exists to prevent.
    """
    path = root / SOURCES / name
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return _not_measured(
            f"{SOURCES}/{name}",
            f"is missing — `make report ARGS=--capture` re-takes it with `{display}`",
            live=False,
        )
    header: dict[str, str] = {}
    body: list[str] = []
    for line in text.splitlines():
        if line.startswith("# ") and ":" in line and not body:
            key, _, value = line[2:].partition(":")
            header[key.strip()] = value.strip()
        elif line.strip():
            body.append(line.strip())
    if not body:
        return _not_measured(f"{SOURCES}/{name}", "holds no output line", live=False)
    missing = [key for key in ("via", "sha", "at") if not header.get(key)]
    if missing:
        return _not_measured(
            f"{SOURCES}/{name}",
            f"has no {'/'.join(missing)} header — a number without the command "
            "or page that produced it is a transcription, not an artefact",
            live=False,
        )
    summary = summarise(body[-1])
    if summary is None:
        return _not_measured(
            f"{SOURCES}/{name}",
            f"its line is not the shape `{display}` prints: {body[-1][:80]}",
            live=False,
        )
    return Cell(
        text=summary,
        source=f"{SOURCES}/{name} — `{header['via']}` at {header['sha']} ({header['at']})",
        live=False,
    )


def _captured_json(
    root: Path, name: str, display: str, summarise: Callable[[dict[str, Any]], str | None]
) -> Cell:
    """One captured artefact whose body is a document, not a tool's line.

    The same rule as `_captured`, with the stamp inside the document: `sha` and `at` are written by
    the tool that measured, so a stranger can go back to that tree and re-run it. An artefact
    without them is a transcription, not evidence, and is refused by name here too.
    """
    where = f"{SOURCES}/{name}"
    document = _read_json(root / SOURCES / name)
    if isinstance(document, _Unreadable):
        return _not_measured(
            where,
            f"{document.why} — `make report ARGS=--capture` re-takes it with `{display} --json`",
            live=False,
        )
    if not isinstance(document, dict):
        return _not_measured(where, "is not a JSON object, so it is not a run", live=False)
    missing = [key for key in ("sha", "at") if not document.get(key)]
    if missing:
        return _not_measured(
            where,
            f"has no {'/'.join(missing)} — a number without the tree that produced it is a "
            "transcription, not an artefact",
            live=False,
        )
    summary = summarise(document)
    if summary is None:
        return _not_measured(
            where,
            f"its document is not the shape `{display} --json` writes: {sorted(document)}",
            live=False,
        )
    return Cell(
        text=summary,
        source=f"{where} — `{display} --json` at {document['sha']} ({document['at']})",
        live=False,
    )


# --- capturing the slow facts --------------------------------------------------------------
def _header(via: str, root: Path) -> str:
    """Who produced the line, and where: `via` is a command, or the page a study verdict lives on.

    `sha` and `at` are the tree it was taken at, so a stranger can go back to it. They come from
    git, never from the clock, so a re-capture that changes nothing cannot change the page.
    """
    sha = proc.run(["git", "rev-parse", "--short", "HEAD"], cwd=root).stdout.strip()
    date = proc.run(["git", "log", "-1", "--format=%cs"], cwd=root).stdout.strip()
    return f"# via: {via}\n# sha: {sha or 'unknown'}\n# at: {date or 'unknown'}\n"


def _capture_examples(root: Path) -> str:
    """Re-take the sweep's own document; `""` means it is on disk, else why it is not.

    The file is removed first: a crashed sweep that left the previous run's JSON in place would
    be an artefact claiming a tree it never measured, which is worse than a missing one.
    """
    target = root / SOURCES / EXAMPLES_JSON
    target.unlink(missing_ok=True)
    result = proc.run([*_argv(EXAMPLES), "--json", str(target)], cwd=root, timeout=600)
    if target.is_file():
        return ""
    return f"exit {result.code} — {_first(result.stderr) or 'no output'}"


def _capture_studies(root: Path) -> dict[str, tuple[str, str]]:
    """S2's verdict from its RESULT.md, S4's status from the study table — as those pages say it.

    Neither has a command behind it, and that is the finding this row exists to show: a study
    verdict is evidence with a protocol (`STUDIES.md` §"How a study is run"), not an instrument
    output, so the artefact names the page it was read from instead of inventing a command.
    """
    taken: dict[str, tuple[str, str]] = {}
    result = root / "harness-local/agent-workflow/evidence/studies/s2-specificity/RESULT.md"
    try:
        said = result.read_text(encoding="utf-8", errors="replace")
        taken["s2-specificity.txt"] = (
            "harness-local/agent-workflow/evidence/studies/s2-specificity/RESULT.md",
            _sentence(said, "UNSCORABLE"),
        )
    except OSError:
        taken["s2-specificity.txt"] = ("no RESULT.md on this tree", "the study has no result file")
    studies = root / "docs/harness/STUDIES.md"
    try:
        said = studies.read_text(encoding="utf-8", errors="replace")
        taken["s4-discovery.txt"] = (
            "docs/harness/STUDIES.md",
            next(
                (
                    line.split("|")[3].strip().replace("**", "").replace("[[", "").replace("]]", "")
                    for line in said.splitlines()
                    if line.startswith("**S4 discovery**")
                ),
                "no S4 row in the study table",
            ),
        )
    except OSError:
        taken["s4-discovery.txt"] = ("no STUDIES.md on this tree", "the study has no status page")
    return taken


def _sentence(text: str, word: str) -> str:
    """The sentence carrying `word`, whitespace-collapsed.

    A written page wraps its lines, so "the line containing UNSCORABLE" cuts a verdict in half and
    reads as a different claim. The sentence is the smallest unit that survives reflowing.
    """
    flat = " ".join(text.split())
    found = next(
        (part for part in re.split(r"(?<=[.;])\s+", flat) if word in part),
        f"no sentence on this page says {word}",
    )
    return found.replace("**", "").strip()


def capture(root: Path = ROOT, out: Any = sys.stdout) -> int:
    """Re-take every slow artefact, each from the command its header names."""
    sources = root / SOURCES
    sources.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    refused = _capture_examples(root)
    if refused:
        print(f"capture: {EXAMPLES_JSON} was not written — {refused}", file=out)
    else:
        written.append(EXAMPLES_JSON)
    for name, (via, line) in _capture_studies(root).items():
        (sources / name).write_text(_header(via, root) + f"{line}\n", encoding="utf-8")
        written.append(name)
    copied, legacy = _copy_kill_maps(root, sources)
    written += copied
    print(f"capture: {len(written)} artefact(s) under {SOURCES}/ — " + ", ".join(written), file=out)
    if legacy:
        print(
            f"capture: read {len(legacy)} stem-keyed map(s) once — "
            + ", ".join(legacy)
            + "; a map written now sits at its module's own path, so it can say which module it",
            file=out,
        )
    if not copied:
        print(
            "capture: no kill map to copy. A mutation probe is minutes per module:\n"
            '  make mutation-score MODULE=<file> ARGS="--max 12 '
            '--keep-kills .cache/tdt-visibility/test-value/kill-map"',
            file=out,
        )
    return 0


def _copy_kill_maps(root: Path, sources: Path) -> tuple[list[str], list[str]]:
    """Copy the probe's own JSON: the artefact, not a summary of it, at the path it was written.

    The nesting is kept because it *is* the key: `kill-map/backend/app/.../plan.py` says which of
    the three `plan.py` modules the percentage belongs to. `kill_map.maps` chooses the files (one
    per module); a stem-keyed map it hands back has no path-keyed replacement, so it is read once
    and named in the second return value rather than silently renamed into looking current.
    """
    copied: list[str] = []
    legacy: list[str] = []
    cache = root / ".cache/tdt-visibility/test-value/kill-map"
    for path in kill_map.maps(cache):
        document = _read_json(path)
        if not isinstance(document, dict) or not kill_map.is_kill_map(document):
            continue
        shown = path.relative_to(cache)
        target = sources / "kill-map" / shown
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
        copied.append(f"kill-map/{shown.as_posix()}")
        if kill_map.is_legacy(cache, path, document):
            legacy.append(shown.as_posix())
    return copied, legacy
