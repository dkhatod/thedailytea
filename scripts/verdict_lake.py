"""The suite evidence: what the lake recorded, joined to this tree by content.

One responsibility, and it is the one that made the gate honest (ADR-0192): a run's evidence
applies to a module when the *blob* it measured equals HEAD's blob for that module's file, so a
commit that leaves a module alone leaves its evidence standing and one that touches a module
refuses that module and nothing else. The rules that read these facts live in `verdict_answer`;
the commands that produce them live in `verdict`; this module is the join, and it owns `unknown`
-- a run made from a dirty tree that recorded no content proves nothing, and no row here may turn
that absence into a pass.

`root` is passed in rather than imported, so a test can point the whole join at a scratch
repository: the same seam `check_sizes.ROOT` gives the size gate.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive

import verify_tally  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from verdict_answer import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    NO_EVIDENCE_REMEDY,
    Found,
    Gap,
    Missing,
    Ran,
)
from verdict_sources import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    LAKE_COMMAND,
    LakeRead,
    ReceiptRun,
    RunRows,
    TallyRead,
    TestRow,
    read_lake,
    read_tally,
)


def open_lake(root: Path) -> object:
    """The visibility lake, read-only: the same path and schema the observer writes."""
    sys.path.append(str(root / "harness" / "bin"))
    from tools.test_visibility import lake

    return lake.connect(read_only=True)


def needs_base(tally: TallyRead) -> bool:
    """Whether a base run is required to answer: only a red has anything to attribute.

    A tree with no red at HEAD has introduced nothing, and that is provable without a base.
    Demanding one anyway made every first use UNKNOWN until the nightly lake caught up.
    """
    return bool(tally.unattributed)


def gaps_for(
    owners: Mapping[str, Sequence[str]],
    executed: Mapping[str, Sequence[str]],
    recorded: Iterable[str] = (),
) -> tuple[Gap, ...]:
    """The modules this change touched that no *content-matching* run exercised, per module.

    Two shapes and both are named: `owners` empty (nothing could run -- a test must be written)
    and owners present with none executed (a test must be run). The second is the lane's usual
    state after it edits a module and runs only its neighbours. `executed` is per module because
    a run proves one module at a time (ADR-0192): a test file that ran against a run's stale copy
    of module X is not evidence for X, however many other modules that run does prove.

    `recorded` is the modules some run measured content equal to HEAD for. It is the difference
    between a hole and an absence (ADR-0194): no run recorded means nothing was measured, which
    is unmeasurable and never unsafe, so the gap stays and it must not block.
    """
    proved = frozenset(recorded)
    return tuple(
        Gap(module, tuple(found), tuple(executed.get(module, ())), module in proved)
        for module, found in sorted(owners.items())
        if not executed.get(module)
    )


def newest_rows(runs: Sequence[RunRows], wanted: Iterable[str]) -> tuple[TestRow, ...]:
    """The rows of the runs that measured the whole change, newest run winning per test.

    `runs` arrives newest first (the lake's own ORDER BY), so the first row seen for a nodeid is
    the newest one -- the lake's "a red a later run fixed is not red" rule, kept where it was, and
    applied only to the runs whose content equals HEAD's for every changed path.
    """
    keep = frozenset(wanted)
    seen: dict[str, TestRow] = {}
    for run in runs:
        if run.run_id in keep:
            for row in run.rows:
                seen.setdefault(row.nodeid, row)
    return tuple(seen.values())


def evidence_by_module(
    owners: Mapping[str, Sequence[str]],
    runs: Sequence[RunRows],
    proved: Mapping[str, frozenset[str]],
) -> dict[str, tuple[str, ...]]:
    """module -> the owner test files that executed against content equal to HEAD's.

    The pair, never the union: "some run proved X" and "another run executed X's test" is not
    evidence for X, which is exactly the false green the sha rule was meant to prevent.
    """
    found: dict[str, set[str]] = {}
    for run in runs:
        proofs = proved.get(run.run_id, frozenset())
        executed = set(run.files)
        for module, tests in owners.items():
            hit = executed.intersection(tests) if module in proofs else set()
            if hit:
                found.setdefault(module, set()).update(hit)
    return {module: tuple(sorted(files)) for module, files in found.items()}


#: What the verdict can ask an owner test about. A change with none of these suffixes has zero
#: modules for clause 1, so its lake question is *vacuous* rather than unanswered (ADR-0194):
#: "does every module this change touches have an executed owner test" is satisfied by there
#: being no module. Deliberately narrow -- a `.svelte`/`.ts` change stays outside it, because
#: the ownership pass reads python only and calling a frontend change "0 modules" would turn a
#: blind spot into a pass.
CODE_SUFFIXES: tuple[str, ...] = (".py", ".svelte", ".ts")


def _code_changed(changed: Sequence[str]) -> bool:
    """Whether any changed file is one the evidence question has a subject for."""
    return any(path.endswith(CODE_SUFFIXES) for path in changed)


def lake_evidence(
    head: str,
    base_full: str,
    files: Sequence[str],
    modules: Sequence[str],
    changed: Sequence[str],
    needed: Sequence[str],
    deletions: Sequence[str],
    ran: list[Ran],
    missing: list[Missing],
    debt: list[Found],
    *,
    root: Path,
) -> tuple[TallyRead, tuple[Gap, ...]]:
    """The suite, from the runs the lake recorded -- joined to the tree by content, never by sha.

    Two admissions, and they are different questions:

    * **coverage** (clause 1) reads a run for the modules whose content it measured equal to
      HEAD's, one module at a time, so a commit that lands on one file no longer discards the
      evidence for the five hundred it did not touch;
    * **the differential** (clause 2) reads only runs whose content equals HEAD's for *every*
      changed path -- the old, whole-change rule -- so a red from a partly stale run can never
      be attributed to this change. It is the conservative half on purpose.

    Two changes ask this clause nothing, and both are reported rather than answered with
    "missing" (ADR-0194): a change with **no modules** (docs, config, images) has no coverage
    question at all, and a change that only **deletes** files has no path the join can carry --
    `changed_files` filters `--diff-filter=ACMR`. An *empty* diff is not one of them: it keeps
    its missing row, because that is what a broken transplant looks like.
    """
    run_it = f"{NO_EVIDENCE_REMEDY}  (or: make verify-fast)"
    if not changed:
        return _nothing_in_scope(base_full, deletions, ran, missing)
    if not _code_changed(changed):
        # Zero modules touched: docs, config, images. The lake is not missing evidence here,
        # there is no question to answer -- the same vacuity the size gate reports, and the
        # most frequent change class in this repository (the last three commits are docs).
        ran.append(
            Ran(
                "verify-fast",
                LAKE_COMMAND,
                0,
                f"0 modules touched (docs/config only): {len(changed)} changed file(s) no owner"
                " test could name",
                vacuous=True,
            )
        )
        return TallyRead(), ()
    owners = verify_tally.owners_of(modules, files)
    shas = candidate_shas(head, root)
    read = _read_or_say(shas, base_full, files, run_it, missing, root)
    if read is None:
        # No lake to read is not "no tests ran": the gap list would be a guess, so it stays empty
        # and the Missing line above carries the whole answer.
        return TallyRead(), ()
    _name_receipts(read.receipts, ran)
    head_at = dict(blob_ids([(head, path) for path in changed], root=root).items())
    head_blob = {path: blob for (_, path), blob in head_at.items()}
    at_sha = blob_ids([(run.sha, path) for run in read.runs for path in changed], root=root)
    proved = {
        run.run_id: measured_paths(
            run, head_blob, {path: at_sha.get((run.sha, path)) for path in changed}, changed
        )
        for run in read.runs
    }
    proving = [run for run in read.runs if proved.get(run.run_id)]
    whole = {run.run_id for run in proving if proved[run.run_id] >= frozenset(changed)}
    tally = read_tally(
        newest_rows(read.runs, whole), read.there if read.has_base else None, command=LAKE_COMMAND
    )
    evidence = evidence_by_module(owners, proving, proved)
    recorded = frozenset(module for run in proving for module in proved[run.run_id])
    gaps = gaps_for(owners, evidence, recorded)
    unread = [run for run in read.runs if run.dirty and run.overlay is None]
    if unread:
        debt.append(
            Found(
                f"{len(unread)} run(s) at a candidate sha were made from a dirty tree and"
                " recorded no worktree content",
                LAKE_COMMAND,
                "so their evidence is unknown, not clean: those rows predate the blob set"
                " (ADR-0192), and running again records it",
            )
        )
    if not proving:
        why = f"no run in the lake measured content equal to {head[:8]} for any changed file"
        if read.other:
            why += f" (only {', '.join(sorted(set(read.other)))})"
        missing.append(Missing("verify-fast", run_it, why))
        return tally, gaps
    agreed = frozenset().union(*(proved[run.run_id] for run in proving))
    reaching = len({name for run in proving for name in run.files} & set(needed))
    dirty = f", {sum(1 for run in proving if run.dirty)} from a dirty tree"
    ran.append(
        Ran(
            "verify-fast",
            LAKE_COMMAND,
            1 if tally.introduced else 0,
            f"{len(proving)} run(s) matched by content of {len(shas)} candidate sha(s),"
            f" {len(agreed)}/{len(changed)} changed file(s) proved,"
            f" {reaching}/{len(needed)} test file(s) that reach this change,"
            f" {read.covered}/{len(files)} of the fast gate, {len(gaps)} module(s) uncovered"
            f"{dirty if read.runs and any(run.dirty for run in proving) else ''}",
            covered=reaching,
            expected=len(needed),
        )
    )
    if needs_base(tally):
        missing.append(
            Missing(
                "verify-fast@base",
                run_it,
                f"no run in the lake at base {base_full[:8]} to attribute the reds",
            )
        )
    return tally, gaps


def _name_receipts(receipts: Sequence[ReceiptRun], ran: list[Ran]) -> None:
    """Report the guarded runs the lake recorded: that something ran, never what passed.

    A receipt has no per-test rows, so it cannot fill a gap or decide a red. `explained=True` is
    the other half: a lane's failed selection is not an unexplained gate failure, so its exit
    code is shown and decides nothing. What this buys is the first fact a lane needs -- yes, a
    suite run happened at this sha, here is its command and what it cost.
    """
    if not receipts:
        return
    newest = receipts[0]
    took = f"{newest.seconds} s" if newest.seconds is not None else "seconds not recorded"
    peak = f"{newest.peak_mb} MB" if newest.peak_mb is not None else "peak not recorded"
    exit_said = "not recorded" if newest.code is None else str(newest.code)
    ran.append(
        Ran(
            "receipt",
            newest.command or "scripts/memguard.sh (the receipt did not record the command)",
            newest.code or 0,
            f"{len(receipts)} guarded run(s) recorded: peak {peak}, {took}, newest exit"
            f" {exit_said} — evidence that something ran, not executed-owner-test evidence",
            explained=True,
        )
    )


def _nothing_in_scope(
    base_full: str, deletions: Sequence[str], ran: list[Ran], missing: list[Missing]
) -> tuple[TallyRead, tuple[Gap, ...]]:
    """A change with no path any gate reads: vacuity, or the signature of a broken transplant.

    `check_sizes.changed_files` asks git with `--diff-filter=ACMR`, so a change that only
    deletes files arrives here as an empty list, and the size and static gates genuinely
    cannot read it. That is "nothing in scope to check": reported as a vacuous suite run and
    inherited by the verdict (ADR-0194). A tree whose diff is empty for any *other* reason is
    not that, and keeps its missing row: an empty diff is what a broken transplant looks like,
    and S2b's first pass produced eighteen confident verdicts over one.
    """
    if deletions:
        ran.append(
            Ran(
                "verify-fast",
                LAKE_COMMAND,
                0,
                f"nothing in scope: {len(deletions)} deleted file(s), which this gate does not"
                " read",
                vacuous=True,
            )
        )
        return TallyRead(), ()
    missing.append(
        Missing(
            "verify-fast",
            f"{NO_EVIDENCE_REMEDY}  (or: make verify-fast)",
            f"0 file(s) changed against {base_full[:8]} and nothing deleted: an empty change"
            " is not a pass",
        )
    )
    return TallyRead(), ()


def candidate_shas(head: str, root: Path) -> tuple[str, ...]:
    """The shas a run could be at: HEAD, then the newest shas the lake recorded.

    Which of those runs may be read is decided per module by content (`measured_paths`), so a
    candidate has to be somewhere a run *exists* and nothing more -- the per-candidate `git diff`
    that used to filter this list is now one batched `git cat-file` over every pair.
    """
    return tuple(dict.fromkeys((head, *recent_shas(head, root))))


def recent_shas(head: str, root: Path, *, limit: int = 8) -> tuple[str, ...]:
    """The shas of the newest runs the lake recorded, newest first: the candidate list above.

    Bounded because every candidate costs one batch of blob lookups: a lake holding a thousand
    runs must not turn a seconds-long gate into a minutes-long one. Newest first, because the run
    a lane just made is the one whose evidence it is asking about.
    """
    with contextlib.suppress(Exception):
        conn = open_lake(root)
        try:
            rows = conn.execute(  # type: ignore[attr-defined]
                "SELECT g.sha FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
                " WHERE g.sha <> ? GROUP BY g.sha ORDER BY max(r.started_at) DESC LIMIT ?",
                [head, limit],
            ).fetchall()
        finally:
            with contextlib.suppress(Exception):
                conn.close()  # type: ignore[attr-defined]
        return tuple(str(row[0]) for row in rows)
    return ()


def measured_paths(
    run: RunRows,
    head: Mapping[str, str | None],
    at_sha: Mapping[str, str | None],
    changed: Sequence[str],
) -> frozenset[str]:
    """The changed paths whose content this run measured the same as HEAD holds -- per module.

    The sha is a locator; the blob is the identity. Three cases, and the third is the one that
    keeps this honest:

    * a committed run proves the paths whose blob at its sha equals HEAD's;
    * a run made from a dirty tree measured its *recorded* content instead (the overlay), so the
      overlay wins where it has an entry -- that is the whole point of recording it;
    * a dirty run that recorded nothing predates ADR-0192, so it proves **nothing**: any of the
      changed paths might be the one it had edited. `unknown`, never a guess.

    `None` means "this path was not there" on either side, so a file the change adds matches a
    run that already had it absent -- and only that.
    """
    if run.dirty and run.overlay is None:
        return frozenset()
    measured = {**at_sha, **(run.overlay or {})}
    return frozenset(path for path in changed if measured.get(path) == head.get(path))


def blob_ids(pairs: Iterable[tuple[str, str]], *, root: Path) -> dict[tuple[str, str], str | None]:
    """`(sha, path) -> blob id` (``None`` when absent), answered by one git process.

    `git cat-file --batch-check` reads every `<rev>:<path>` pair from stdin and answers in order,
    so the join costs one fork instead of the 5 400 a per-path `git rev-parse` would. A pair git
    cannot parse (a newline inside a filename) answers `missing`, which means `None` and refuses
    evidence -- the safe direction. Any failure to read the batch makes every pair `None` for the
    same reason: a blob nobody could read is not a blob that matched.
    """
    wanted = list(dict.fromkeys(pairs))
    if not wanted:
        return {}
    fed = "".join(f"{sha}:{path}\n" for sha, path in wanted)
    done = proc.run(["git", "cat-file", "--batch-check"], cwd=root, input=fed)
    answers = done.stdout.splitlines()
    if done.code != 0 or len(answers) != len(wanted):
        return dict.fromkeys(wanted)
    return {
        pair: parts[0] if len(parts) == 3 and parts[1] == "blob" else None
        for pair, parts in (
            (pair, answer.split()) for pair, answer in zip(wanted, answers, strict=True)
        )
    }


def _read_or_say(
    shas: Sequence[str],
    base_full: str,
    files: Sequence[str],
    run_it: str,
    missing: list[Missing],
    root: Path,
) -> LakeRead | None:
    """The lake, or a Missing that says which failure stopped it -- never an empty pass."""
    try:
        conn = open_lake(root)
    except Exception as exc:
        missing.append(Missing("verify-fast", run_it, f"the lake could not be read: {exc}"))
        return None
    try:
        return read_lake(conn, shas, base_full, files=files)
    except Exception as exc:
        missing.append(Missing("verify-fast", run_it, f"the lake query failed: {exc}"))
        return None
    finally:
        with contextlib.suppress(Exception):
            conn.close()  # type: ignore[attr-defined]
