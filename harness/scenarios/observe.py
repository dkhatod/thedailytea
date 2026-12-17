"""Read one instrument through one view of one tree: the adapter, and nothing judgemental.

Each function here calls the *shipped* entry point -- `scripts.impact`'s two report functions,
`scripts.vocab.read` plus its own `report`, `check_doc_citations.scan`,
`harness_docs.check_read_cut`, `scrub.cmd_scrub` after `env.configure` -- and hands back an
`Answer`: the emitted text, the items it named, the fallback sentence, or a counter's integer.
`run.py` owns whether the answer is good; this module owns only what the instrument said, so a wrong
verdict can be traced to one of the two.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness" / "bin")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import env  # noqa: E402  # pyrefly: ignore[missing-import] - `harness/bin` is a path root
import scrub  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import check_doc_citations, harness_docs, impact, verify_changed, vocab  # noqa: E402

from harness.scenarios.labels import Labelled  # noqa: E402

#: `report_base`'s one sentence when the graph cannot attribute the change.
FALLBACK_MARK = "→ cannot attribute this change — "
#: `report_base`'s executable answer: the exact selection, quoted.
FILES_ARG = re.compile(r'run: make tests FILES="([^"]*)"')
#: `report`'s per-test line under "tests N reached".
REACHED_TEST = re.compile(r"^  - (\S+) \(depth \d+\)$", re.M)
#: `scrub`'s finding line: `  README.md:1 [home path] ...`.
SCRUB_FINDING = re.compile(r"^  (\S+:\d+) \[([a-z ]+)\]", re.M)


@dataclass
class Answer:
    """What one instrument said about one tree, before any verdict is attached to it."""

    text: str = ""
    items: tuple[str, ...] = ()
    count: int | None = None
    fallback: str = ""
    #: What the instrument's *consumer* decided about the same answer (`verify-changed` for
    #: `impact`): an answer is only half a contract, and the other half is what runs.
    caller: str = ""
    #: Why a run could not answer at all (an exception, a refusal). A crash is a red case.
    broke: str = ""
    warnings: list[str] = field(default_factory=list)


def _capture(answer: Answer, call) -> None:
    """Run an instrument that prints its answer, keeping stdout, stderr and an exit code."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            call()
        except SystemExit as error:  # a refusal is an answer, and its line is the evidence
            answer.warnings.append(f"exit {error.code}")
        except Exception as error:  # a crash is a finding, not an abort
            answer.broke = f"{type(error).__name__}: {error}"
    answer.text = out.getvalue() + err.getvalue()


def _green(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
    """A green child's answer: `verify_changed` reads the return code and nothing else."""
    return subprocess.CompletedProcess[str]([], 0, "", "")


def _caller(tree: Path) -> str:
    """What `verify-changed` decides about the selection this tree produces -- the consumer.

    The instrument's answer is half a contract: an empty selection is safe because *this* caller
    falls back to the whole suite, not because the line says so. The runner is a stub answering
    green, so the only variable is the decision (fall back, or run a selection) -- never what make
    printed. `select` is the shipped `impact.select`, so the two renderings are one selection.
    """
    answer = Answer()
    saved = os.environ.get("VISIBILITY_HOME")
    with tempfile.TemporaryDirectory(prefix="scenario-vc-") as home:
        os.environ["VISIBILITY_HOME"] = str(Path(home) / "runs")
        try:
            _capture(
                answer,
                lambda: verify_changed.main(
                    ["--base", "HEAD"],
                    run=_green,
                    select=lambda _root, base: impact.select(tree, base),
                ),
            )
        finally:
            if saved is None:
                os.environ.pop("VISIBILITY_HOME", None)
            else:
                os.environ["VISIBILITY_HOME"] = saved
    return answer.text


def _impact(row: Labelled, tree: Path) -> Answer:
    answer = Answer()
    if row.observe.get("mode") == "file":
        rel = row.observe["file"]
        _capture(answer, lambda: impact.report(tree, rel))
        answer.items = tuple(REACHED_TEST.findall(answer.text))
        return answer
    _capture(answer, lambda: impact.report_base(tree, "HEAD"))
    match = FILES_ARG.search(answer.text)
    answer.items = tuple(match.group(1).split()) if match else ()
    for line in answer.text.splitlines():
        if line.startswith(FALLBACK_MARK):
            answer.fallback = line[len(FALLBACK_MARK) :].strip()
    answer.caller = _caller(tree)
    return answer


def _vocab(row: Labelled, tree: Path) -> Answer:
    answer = Answer()
    real, found = vocab.read(tree)
    reds = [
        claim
        for claim in found
        if claim.target not in real
        and not claim.planned
        and vocab.classify(claim.page) == "enforced"
    ]
    _capture(answer, lambda: vocab.report(tree, real, found, False))
    chosen = reds
    if row.observe.get("view") == "claims":
        page = row.observe.get("page", "")
        chosen = [claim for claim in found if claim.page == page]
    answer.items = tuple(f"{claim.page}:{claim.line}:{claim.target}" for claim in chosen)
    return answer


def _citations(row: Labelled, tree: Path) -> Answer:
    answer = Answer()
    findings = check_doc_citations.scan(tree)
    answer.items = tuple(f"{finding.doc}:{finding.line}" for finding in findings)
    answer.text = "\n".join(check_doc_citations.format(findings))
    return answer


def _read_cut(row: Labelled, tree: Path) -> Answer:
    answer = Answer()
    findings, _short, _long = harness_docs.check_read_cut(tree)
    answer.items = tuple(f"{finding.path}:{finding.line}" for finding in findings)
    answer.text = "\n".join(str(finding) for finding in findings)
    return answer


def _scrub(row: Labelled, tree: Path) -> Answer:
    answer = Answer()
    env.configure(tree)
    _capture(answer, lambda: scrub.cmd_scrub(None))
    answer.items = tuple(
        f"{where} [{label}]" for where, label in SCRUB_FINDING.findall(answer.text)
    )
    return answer


def _spawn(row: Labelled, tree: Path) -> Answer:
    from harness.tests.test_primitive_duplication import raw_spawns

    answer = Answer()
    path = tree / row.observe["file"]
    try:
        answer.count = raw_spawns(path)
    except Exception as error:  # a counter that cannot read is a red case
        answer.broke = f"{type(error).__name__}: {error}"
    return answer


_SWEEPS = {
    "impact": _impact,
    "vocab": _vocab,
    "citations": _citations,
    "readcut": _read_cut,
    "scrub": _scrub,
    "spawn": _spawn,
}


def observe(row: Labelled, tree: Path) -> Answer:
    """The answer one instrument gave for one case, or the reason it gave none."""
    sweep = row.observe.get("sweep", "")
    reader = _SWEEPS.get(sweep)
    if reader is None:
        broken = Answer()
        broken.broke = f"no such sweep: {sweep!r}"
        return broken
    try:
        return reader(row, tree)
    except SystemExit as error:  # `vocab.read` refuses a tree with no Makefile
        answer = Answer()
        answer.broke = f"refused: exit {error.code}"
        return answer
