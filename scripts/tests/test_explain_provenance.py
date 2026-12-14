"""`make explain`'s provenance fields: declared numbers a reader can check, not a story.

The bar in `MANAGER.md` says a target stays only if it computes a fact, refuses something, or writes
a record — *and* names a second reader and an invoker. `PROVENANCE` declares those three facts per
target; this file re-derives the two that a tree can be asked about (`invoker`, and whether the
target even exists) so a declared `ci:verify.yml` on a target no workflow names is a red here rather
than a sentence in a report. `readers` stays declared: counting a reader mechanically would count
prose, and a count that includes prose is the lie this field exists to prevent.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import explain_targets as et  # noqa: E402  # pyrefly: ignore[missing-import]


def tree_targets() -> set[str]:
    return set(et.makefile_targets(et.MAKEFILE.read_text()))


def make_calls_in(text: str) -> set[str]:
    """The target names a blob of Makefile/CI text *invokes*: `make x`, never a path or a prose word.

    The `make` requirement is the whole test's teeth: `scripts/concepts.py` appears in another
    target's recipe and in no `make` call, and counting paths as invokers is a green bought by
    noise. Measured on this tree: 18 targets are named this way across two workflows.
    """
    found: set[str] = set()
    for line in text.splitlines():
        for match in re.finditer(r"(?i)\bmake\b([^|;&\n]*)", line):
            for word in match.group(1).split():
                clean = word.strip('\"-\'`,;:()\\')
                if clean.isascii() and clean.replace("-", "").replace(".", "").isalnum():
                    found.add(clean)
    return found


def workflows() -> dict[str, str]:
    return {path.name: path.read_text() for path in sorted((REPO / ".github/workflows").glob("*.y*ml"))}


def ci_called() -> dict[str, set[str]]:
    """target -> the workflows whose `run:` lines invoke it with `make`."""
    known = tree_targets()
    called: dict[str, set[str]] = {}
    for name, text in workflows().items():
        for target in make_calls_in(text) & known:
            called.setdefault(target, set()).add(name)
    return called


def test_every_target_has_one_row_and_no_row_is_a_ghost() -> None:
    declared = [row.target for row in et.PROVENANCE]
    assert len(declared) == len(set(declared)), "a target declared twice has two answers"
    assert set(declared) == tree_targets(), (
        "PROVENANCE and the Makefile disagree: "
        f"{set(declared) ^ tree_targets()}"
    )


def test_a_manual_claim_is_true_the_tree_does_not_run_or_call_it() -> None:
    """The one direction that matters: a target the tree invokes may not be declared manual."""
    called = set(ci_called())
    liars = [
        row.target
        for row in et.PROVENANCE
        if row.invoker == "manual" and row.target in called
    ]
    assert not liars, f"declared manual, but the tree runs them: {sorted(liars)}"


def test_a_named_workflow_exists() -> None:
    """`ci:<workflow>` names a file in `.github/workflows`: a typo there is an invented invoker.

    Not `make X` in CI, deliberately: `verify.yml:145` *spells out* the Python half of
    `make verify-fast` ("the list must stay identical to verify-fast"), so a literal-`make` test
    would call the strongest gate in the tree uninvoked. Invocation is therefore declared, and the
    one thing re-derived is the file it names.
    """
    names = set(workflows())
    broken = [
        f"{row.target} -> {row.invoker}"
        for row in et.PROVENANCE
        if row.invoker.startswith("ci:") and row.invoker.partition(":")[2] not in names
    ]
    assert not broken, broken


def test_the_queue_is_exactly_manual_with_no_reader() -> None:
    queue = {row.target for row in et.deletion_queue()}
    assert queue == {row.target for row in et.PROVENANCE if row.invoker == "manual" and not row.readers}
    assert queue, (
        "an empty deletion queue on a 58-target Makefile would mean every target has a reader: "
        "measure that claim before asserting it"
    )


def test_the_queue_is_printed_by_the_census() -> None:
    """A list nobody prints is a list nobody retires: the census line carries the count."""
    import explain  # pyrefly: ignore[missing-import]

    code, text = explain.render_census()
    queue = et.deletion_queue()
    assert f"DELETION QUEUE ({len(queue)})" in text
    assert all(row.target in text for row in queue)
    assert code == 0


def test_a_gate_is_never_in_the_queue() -> None:
    """A gate is invoked by definition; one that leaked into the queue would be a false deletion."""
    gates = {row.target for row in et.PROVENANCE if row.invoker.startswith(("ci:", "gate:"))}
    assert not gates & {row.target for row in et.deletion_queue()}
