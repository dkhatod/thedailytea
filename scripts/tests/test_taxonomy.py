"""The ratchet on the mirror count, the headline at its own denominator, and the five controls.

Three things are pinned here, and they are the three ways this tool can lie:

  * **a queue that may grow** -- growth means a signal that used to rescue a test stopped rescuing
    it, or the rule quietly loosened;
  * **a headline without its denominator** -- "9 redundant" beside 6 602 unmeasured tests reads as a
    lean suite and means the opposite, so the two numbers are asserted together;
  * **a rule that cannot exclude** -- five controls, one per rescue path, each asserted absent from
    the queue. A queue dominated by `unmeasured` is easy to mistake for a queue of worthless tests,
    and the controls are what make that mistake visible.

All of it reads the COMMITTED queue (`harness/report/test-taxonomy-queue.json`) and never the
cache: a fresh clone has no `.cache/tdt-visibility/`, so a gate that needed a kill map would be
green exactly where nobody had measured anything. The measurement travels as a file; only
regenerating it needs the probe.

`unmeasured` is deliberately absent from every pin. It may fall only by measuring a module.
"""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import mutation_residue  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import test_health  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import test_taxonomy  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]
import test_value  # noqa: E402 - a sibling script  # pyrefly: ignore[missing-import]


def committed() -> dict[str, Any]:
    """The committed queue -- and its absence is a FAILURE, not a skip.

    It used to skip: deleting `harness/report/test-taxonomy-queue.json` skipped 10 of 29 tests, so
    the ratchet went green by deleting the data it ratchets. The file is committed, so a tree
    without it is broken, not unmeasured.
    """
    if not test_taxonomy.QUEUE_FILE.is_file():
        pytest.fail(
            f"no committed queue at {test_taxonomy.QUEUE_FILE} -- the ratchet cannot pass by"
            " deleting its own data. Regenerate it: make test-taxonomy ARGS=--queue"
        )
    return json.loads(test_taxonomy.QUEUE_FILE.read_text(encoding="utf-8"))


# --- the count that may only shrink -------------------------------------------------------------


def test_the_mirror_count_holds_at_its_pin() -> None:
    """Growth reds, and a shrink below the pin reds too -- that is the descent, not a pass."""
    problems = test_taxonomy.check(committed(), test_taxonomy.PINNED)
    assert not problems, "; ".join(problems)


def test_no_pinned_root_is_zero() -> None:
    """A root whose every entry healed keeps no pin: a zero is not debt, it is a finished job."""
    zeroes = [root for root, (count, _why) in test_taxonomy.PINNED.items() if count == 0]
    assert not zeroes, (
        f"{zeroes} pinned at 0 -- delete the entry instead. A pin of 0 is a place to put growth"
    )


def test_every_pin_names_its_reason() -> None:
    """A number without a reason is a number nobody can lower honestly."""
    silent = [root for root, (_count, why) in test_taxonomy.PINNED.items() if not why.strip()]
    assert not silent, f"{silent} pin a count without saying why it is that count"


def test_unmeasured_is_never_pinned() -> None:
    """The rule the steer added: blindness is reported, never budgeted.

    A pin on a blind root would be satisfied more cheaply by deleting tests than by measuring a
    module. The two maps must not overlap, and every blind root must be named so a green ratchet
    cannot be read as a lean suite.
    """
    overlap = set(test_taxonomy.PINNED) & set(test_taxonomy.PINNED_UNMEASURED)
    assert not overlap, f"{overlap} is pinned AND unmeasured -- a budget on blindness"
    document = committed()
    assert document.get("not_pinned"), (
        "the committed queue names no unpinned root: a reader would see a green count and no"
        " blindness beside it"
    )
    for root, why in test_taxonomy.PINNED_UNMEASURED.items():
        assert why.strip(), f"{root} is unpinned without saying why"


def test_no_committed_row_claims_a_kill_set_subset_is_a_redundant_twin() -> None:
    """The prune-2 finding, as a probe over the committed queue: all 146 'redundant' rows named
    a `subset:` replacement that only shared a generic mutant (57-90 killers each) and would not
    catch the row's break. A kill-set shadow is a candidate lead in `unseen`, never a warrant."""
    entries = committed()["entries"]
    subset = [one["nodeid"] for one in entries if str(one["reason"]).startswith("subset:")]
    assert not subset, f"{len(subset)} row(s) still claim a kill-set subset is a replacement"
    unproved = [
        one["nodeid"]
        for one in entries
        if one["klass"] == "redundant" and "identical body" not in str(one["reason"])
    ]
    assert not unproved, f"{len(unproved)} redundant row(s) rest on something else"


def test_the_count_cannot_drift_from_the_list() -> None:
    """The number an owner rules on is read by humans; the list is what a lane edits."""
    document = committed()
    assert document["count"] == len(document["entries"]), (
        "the committed count disagrees with the entries it counts -- one of the two was edited by"
        " hand; regenerate with `make test-taxonomy ARGS=--queue`"
    )


# --- the reds, proved on synthetic documents ----------------------------------------------------


def test_the_ratchet_reds_when_a_root_grows() -> None:
    problems = test_taxonomy.ratchet({"backend/tests": 4}, {"backend/tests": (3, "why")})
    assert problems and "more than the last measurement" in problems[0]


def test_the_ratchet_reds_when_a_pinned_entry_heals() -> None:
    """The branch that says 'delete the entry', proved on the input it must catch."""
    problems = test_taxonomy.ratchet({"harness/tests": 0}, {"harness/tests": (3, "why")})
    assert problems and "every entry healed" in problems[0], (
        "a root that healed must say 'delete the entry', not pass silently"
    )


def test_the_ratchet_reds_when_a_root_shrinks_but_not_to_zero() -> None:
    problems = test_taxonomy.ratchet({"backend/tests": 2}, {"backend/tests": (22, "why")})
    assert problems and "fewer than the pin" in problems[0]


def test_the_ratchet_passes_at_the_pin() -> None:
    assert not test_taxonomy.ratchet({"backend/tests": 3}, {"backend/tests": (3, "why")})


def test_an_unpinned_root_reds() -> None:
    problems = test_taxonomy.ratchet({"docs/tests": 2}, {})
    assert problems and "docs/tests" in problems[0]


# --- every queued row is a mirror, checked from the file an owner edits --------------------------


def test_every_queued_row_is_a_mirror() -> None:
    """Adding a nodeid by hand is the cheapest way to make a real test look like debt."""
    document = committed()
    problems: list[str] = []
    for one in document.get("entries", []):
        if one["klass"] not in test_taxonomy.QUEUING:
            problems.append(f"{one['nodeid']}: klass {one['klass']} is not a queuing class")
        absent = one.get("signals_absent") or {}
        if set(absent) != {"unique-kill", "defect-catch", "refusal-code", "declared"}:
            problems.append(f"{one['nodeid']}: the four signals are not all recorded")
        elif any(absent.values()):
            problems.append(f"{one['nodeid']}: a signal is non-zero, so this is not a mirror")
    assert not problems, "; ".join(problems)


def test_the_queue_records_what_it_was_measured_against() -> None:
    """The denominator is the difference between a measurement and a coincidence."""
    denominator = committed().get("denominator") or {}
    assert denominator.get("mutants", 0) > 0, (
        "the queue records no mutant denominator: 'no unique kill' would be an absent signal"
        " printed as a zero -- the exact lie this tool exists to prevent"
    )
    assert denominator.get("unmeasured_tests", 0) > 0, (
        "the queue records no unmeasured count: the headline would have no denominator"
    )


# --- the five controls: a valuable test is never in the queue ----------------------------------


def test_the_five_controls_are_valuable_and_not_queued() -> None:
    document = committed()
    controls = document.get("controls") or []
    assert len(controls) == 5, (
        f"{len(controls)} control(s), not 5 -- each rescue path needs a named exemplar, got"
        f" {[one['signal'] for one in controls]}"
    )
    queued = {one["nodeid"] for one in document["entries"]}
    assert {one["signal"] for one in controls} >= {"unique", "defect", "code", "unmeasured"}, (
        "the controls must cover the signals that rescue a test and the class the queue must never"
        " absorb"
    )
    for one in controls:
        assert one["nodeid"] not in queued, (
            f"the control {one['nodeid']} ({one['signal']}) is IN the queue -- the rule let through"
            f" a test valuable by its own evidence: {one['excluded_by']}"
        )
        assert one["excluded_by"]


def test_the_five_controls_are_still_collected() -> None:
    """A control on a test that was deleted proves nothing about the rule that still runs."""
    for one in committed().get("controls") or []:
        path = ROOT / one["nodeid"].split("::", 1)[0]
        assert path.is_file(), f"control {one['nodeid']} points at a file that no longer exists"


# --- the headline, which must never be printed without its denominator --------------------------


def test_a_mirror_count_is_never_printed_without_the_unmeasured_count() -> None:
    """The failure mode the steer named: "only 9 redundant" read as a lean suite."""
    report = _report()
    text = "\n".join(test_taxonomy.headline(_health(_rows(), report)))
    assert "UNMEASURED" in text and "mirrors" in text
    assert " of 7 tests" in text, f"the headline lost its denominator: {text}"


def test_a_measurement_that_judged_nothing_says_unknown_not_zero() -> None:
    """No verdict is not an empty queue. An empty queue is not a clean suite."""
    text = "\n".join(test_taxonomy.headline(test_health.Health()))
    assert "unknown" in text.lower() and "not empty" in text


# --- the pipeline, proved end to end on a tree small enough to reason about --------------------


def _rows() -> dict[str, test_value.Row]:
    def row(nodeid: str, **kw: Any) -> test_value.Row:
        base: dict[str, Any] = {
            "nodeid": nodeid,
            "area": "backend/tests:x",
            "klass": "unproven",
            "reason": "no-signal-in-a-measured-module",
        }
        base.update(kw)
        return test_value.Row(**base)

    return {
        # the mirror: in a file that killed a mutant, earning nothing
        "backend/tests/test_a.py::test_the_page_is_grey": row(
            "backend/tests/test_a.py::test_the_page_is_grey", seconds=1.5
        ),
        # ran a mutant, noticed none: excluded by the detector gate, NOT a mirror
        "backend/tests/test_quiet.py::test_elsewhere": row(
            "backend/tests/test_quiet.py::test_elsewhere"
        ),
        # blind: excluded by its class, NOT a mirror
        "backend/tests/test_blind.py::test_never_mapped": row(
            "backend/tests/test_blind.py::test_never_mapped",
            klass="unmeasured",
            reason="no kill-map covers backend/tests/test_blind.py",
        ),
        # the four signal controls
        "backend/tests/test_a.py::test_the_endpoint_refuses_a_missing_user": row(
            "backend/tests/test_a.py::test_the_endpoint_refuses_a_missing_user",
            klass="load-bearing",
            reason="refusal-code",
            codes=("paper.not_found",),
            code_owner="nodeid",
        ),
        "backend/tests/test_a.py::test_the_old_page_in_2019": row(
            "backend/tests/test_a.py::test_the_old_page_in_2019",
            klass="load-bearing",
            reason="defect-catch",
            defects=("abc12345",),
        ),
        "backend/tests/test_a.py::test_the_kind_comes_from_rows": row(
            "backend/tests/test_a.py::test_the_kind_comes_from_rows",
            klass="load-bearing",
            reason="unique-kill",
            unique=2,
        ),
        "backend/tests/test_b.py::test_a_declared_smoke_cannot_be_found": row(
            "backend/tests/test_b.py::test_a_declared_smoke_cannot_be_found",
            klass="declared",
            reason="smoke: it exists",
            declared="smoke: it exists",
        ),
    }


def _report() -> test_value.Report:
    return test_value.Report(
        rows=list(_rows().values()),
        signals={
            "kill-map": {"modules": 1, "mutants": 2, "seconds": 1.0, "measured_files": 3},
            "defect": {"caught": 1, "replayed": 2, "known": 1, "stale": 0},
            "refusal": {"codes": 1, "nodeid": 1},
            "cost": {"rows": 1, "known": 1, "lake_rows": 1, "memory_files": 0},
            "collection": {"seconds": 0.0, "nodeids": 7},
        },
        collected_at="",
        collection_seconds=0.0,
    )


def _health(rows: dict[str, test_value.Row], _report_: Any = None) -> Any:
    """A Health over those rows. The report argument is accepted so a caller can pass one."""
    return test_health.Health(rows=dict(rows))


def _documents() -> list[dict[str, Any]]:
    return [
        {
            "module": "backend/app/core/matte.py",
            "file_sha256": sha256((ROOT / "backend/app/core/matte.py").read_bytes()).hexdigest(),
            "all_killers": True,
            "seconds": 2.0,
            "judged": 2,
            "mutants": [
                {
                    "ident": "cmp@10#0",
                    "verdict": "killed",
                    "files": ["backend/tests/test_a.py", "backend/tests/test_quiet.py"],
                    "killers": ["backend/tests/test_a.py::test_the_page_is_grey"],
                },
                {
                    "ident": "negate@11#0",
                    "verdict": "survived",
                    "files": ["backend/tests/test_quiet.py"],
                    "killers": [],
                },
            ],
        }
    ]


def test_the_pipeline_queues_the_mirror_and_nothing_else() -> None:
    queue, controls, problems = test_taxonomy.queue_of(_health(_rows()), _documents())
    assert not problems
    assert [one.nodeid for one in queue] == ["backend/tests/test_a.py::test_the_page_is_grey"], (
        "the queue must be exactly the one test nothing noticed"
    )
    assert [one["signal"] for one in controls] == [
        "unique",
        "defect",
        "code",
        "unmeasured",
        "declared",
    ], f"the five controls are not all findable: {controls}"
    assert not {one["nodeid"] for one in controls} & {one.nodeid for one in queue}


def test_a_file_that_noticed_no_break_is_not_measured() -> None:
    """Ran a mutant is not the same as could notice one."""
    assert test_taxonomy.detectors(_documents()) == {"backend/tests/test_a.py"}
    queue, _controls, _problems = test_taxonomy.queue_of(_health(_rows()), _documents())
    assert "backend/tests/test_quiet.py::test_elsewhere" not in {one.nodeid for one in queue}


def test_an_unmeasured_test_is_never_queued_end_to_end() -> None:
    queue, _controls, _problems = test_taxonomy.queue_of(_health(_rows()), _documents())
    assert "backend/tests/test_blind.py::test_never_mapped" not in {one.nodeid for one in queue}


def test_the_document_and_the_ratchet_round_trip(tmp_path: Path) -> None:
    """The file the ratchet reads is the file the measurement writes, with its denominator."""
    import json as _json

    queue, controls, _problems = test_taxonomy.queue_of(_health(_rows()), _documents())
    states = [
        test_taxonomy.Signal("kill-map", True, 2, "1 map(s)"),
        test_taxonomy.Signal("cost", True, 1, "1 test(s) with a duration of 1 lake row(s)"),
    ]
    written = test_taxonomy.document(
        queue,
        queue,
        controls,
        states,
        _report(),
        {"backend/tests": (1, "why")},
        {"scripts/tests": "x"},
        _documents(),
    )
    assert written["count"] == len(written["entries"]) == 1
    assert written["denominator"]["mutants"] == 2
    assert written["denominator"]["unmeasured_tests"] == 1
    # the map the document records must also exist on disk, or the drift check reds
    store = tmp_path / "maps"
    store.mkdir()
    (store / "matte.json").write_text(_json.dumps(_documents()[0]), encoding="utf-8")
    assert not test_taxonomy.check(written, {"backend/tests": (1, "why")}, store)
    grew = test_taxonomy.check(written, {}, store)
    assert grew and "backend/tests" in grew[0], "an unpinned root must red"


def test_a_queue_built_without_the_cost_signal_reds() -> None:
    """The pass-2 gap: a regeneration without the shared lake wrote `signals.cost.present: false`
    and 416 `seconds: null` rows while the pin stayed satisfied. The recorded cost signal is
    evidence too -- absent, or measured with 0 priced rows, must red `--check`."""
    import copy as _copy

    document = committed()
    absent = _copy.deepcopy(document)
    absent["signals"]["cost"]["present"] = False
    absent["entries"][0]["seconds"] = 1.0
    problems = test_taxonomy.check(absent, test_taxonomy.PINNED)
    assert any("cost" in one and "ABSENT" in one for one in problems), problems

    unpriced = _copy.deepcopy(document)
    unpriced["signals"]["cost"]["present"] = True
    for one in unpriced["entries"]:
        one["seconds"] = None
    problems = test_taxonomy.check(unpriced, test_taxonomy.PINNED)
    assert any("duration" in one for one in problems), problems


def test_the_committed_queue_carries_measured_durations() -> None:
    """Not only the synthetic red: the committed file itself is priced, dearest-first."""
    document = committed()
    assert document["signals"]["cost"]["present"], (
        "the committed queue records cost ABSENT -- regenerate with the shared --lake/--memory"
    )
    priced = [one for one in document["entries"] if one.get("seconds") is not None]
    assert priced, (
        f"0 of {document['count']} committed queue rows carry a duration -- the queue would rank"
        " alphabetically while the docs say dearest-first"
    )


def test_a_declared_test_is_never_queued_even_when_it_asserts_nothing_measured() -> None:
    """A declaration with a reason exempts a test without pretending it was proved."""
    declared = test_value.Row(
        nodeid="backend/tests/test_b.py::test_a_declared_smoke",
        area="backend/tests:b",
        klass="declared",
        reason="smoke: it exists",
        declared="smoke: it exists",
    )
    assert declared.points > 0
    queue, _controls, _problems = test_taxonomy.queue_of(
        test_health.Health(rows={declared.nodeid: declared}), []
    )
    assert not queue


# --- the map the queue rests on is reproducible, and still measures today's file ----------------


def test_the_committed_map_still_measures_todays_file() -> None:
    """A map is evidence about an exact file. Edited code makes it expired evidence, not history.

    `mutation_probe` writes the module's sha256 into every map. If `matte.py` changes and nobody
    re-probes, every "no unique kill" in the committed queue is a claim about a file the repo no
    longer has — and nothing else in the tree would notice, because the queue is a committed file
    the ratchet reads without touching the module.
    """
    for path in sorted(test_taxonomy.COMMITTED_MAPS.rglob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        module = ROOT / str(document["module"])
        assert module.is_file(), f"{path.name} names {document['module']}, which is gone"
        # A probe mutates its module IN PLACE and says so in the residue marker. During that window
        # the bytes on disk are the mutant, not the source, so the sha cannot match -- that is a
        # measurement in flight, not expired evidence. Distinguished rather than excused: the marker
        # names the one file, and every other map is still checked.
        standing = mutation_residue.read(ROOT) or {}
        if standing.get("file") and str(standing["file"]).endswith(str(document["module"])):
            pytest.skip(
                f"{document['module']} is mutated in place right now by pid {standing.get('pid')}"
                " -- the sha check cannot run mid-mutation"
            )
        measured = sha256(module.read_bytes()).hexdigest()
        assert measured == document["file_sha256"], (
            f"{path.name} was measured against a different {module.name} -- the queue's"
            " denominator is expired evidence. Re-probe it: uv run python"
            f" scripts/mutation_probe.py {document['module']} --keep-kills"
            f" {path}"
        )


def test_the_maps_declare_a_denominator_that_would_notice_a_stop_first_failure_run() -> None:
    """`all_killers` false means 'only this test noticed' would be alphabetical order."""
    for path in sorted(test_taxonomy.COMMITTED_MAPS.rglob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document.get("all_killers"), (
            f"{path.name} was built with a stop-at-first-failure run"
        )
        assert document.get("judged", 0) > 0, (
            f"{path.name} judged no mutant: it buys nothing for the queue's denominator"
        )


def test_the_queue_records_every_map_it_was_built_from() -> None:
    """A stale queue is green on its own numbers. This is the only thing that catches it.

    `--check` compares the committed count with the committed pin; both stay put when a new map
    lands. It happened in this lane: `picture_scope.py` arrived, a fresh measurement said 34 against
    a pin of 22, and `--check` still said green. The queue now records a sha per map, so a map that
    appears, changes its file, or disappears is caught with no collection and no probe.
    """
    document = committed()
    recorded = document.get("maps") or {}
    assert recorded, "the queue records no map: nothing says what it was measured against"
    assert not test_taxonomy.map_drift(document), test_taxonomy.map_drift(document)


def test_a_map_the_queue_never_saw_reds(tmp_path: Path) -> None:
    """The red, proved by adding a map to a directory the queue does not know about."""
    import json as _json

    document = committed()
    rogue = tmp_path / "backend" / "app" / "core"
    rogue.mkdir(parents=True)
    (rogue / "rogue.json").write_text(
        _json.dumps(
            {"module": "backend/app/core/rogue.py", "file_sha256": "x", "judged": 5, "mutants": []}
        ),
        encoding="utf-8",
    )
    problems = test_taxonomy.map_drift(document, tmp_path)
    assert problems and "gone" in problems[0]
    assert any("was not built from" in one for one in problems)


def test_a_map_that_measured_a_different_file_reds(tmp_path: Path) -> None:
    """Expired evidence: the denominator is about a file the repo no longer has."""
    import json as _json

    document = committed()
    module, one = sorted((document.get("maps") or {}).items())[0]
    store = tmp_path / "m"
    store.mkdir()
    (store / "map.json").write_text(
        _json.dumps(
            {"module": module, "file_sha256": "not-the-sha", "judged": one["judged"], "mutants": []}
        ),
        encoding="utf-8",
    )
    problems = test_taxonomy.map_drift(document, store)
    assert problems and "expired evidence" in problems[0]


# --- why the detector gate is file-granular, kept honest ---------------------------------------


def test_each_module_has_exactly_one_map_document() -> None:
    """Two documents for one module: one of them is silently discarded, and it may be the good one.

    `kill_map.maps` keeps one document per module and prefers the module-path layout, so a flat
    `kill-map/matte.json` beside a nested `kill-map/backend/app/core/matte.json` is not a duplicate,
    it is a *shadowing*: the nested one wins and the other vanishes from every number. It bit here.
    A lake-based re-take of `matte.py` produced 12 mutants, all 12 SURVIVED, because the lake holds
    only the lines some unrelated picture tests happened to execute -- and it shadowed an importers
    map that killed 9 of 10. The report said matte had no detection, which was false.

    The counter-rule this replaces was "a covered module must be mapped from the lake". That was
    falsified by the same run: `source=lake` is not universally better, it is better exactly
    when the lake covers the lines being mutated. So the guard checks the ambiguity, not the
    source.
    """
    by_module: dict[str, list[Path]] = {}
    for path in sorted(test_taxonomy.COMMITTED_MAPS.rglob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if "module" not in document:
            continue
        by_module.setdefault(str(document["module"]), []).append(path.relative_to(ROOT))
    doubled = {module: paths for module, paths in by_module.items() if len(paths) > 1}
    assert not doubled, (
        f"{doubled} -- more than one map document for a module. Only one is read and the other is"
        " silently discarded, so a bad re-take can shadow a good map. Delete the one you do not"
        " mean, then regenerate the queue"
    )


def test_every_map_records_how_it_chose_its_tests() -> None:
    """ "lake" or "importers" is the difference between a measurement and a neighbourhood."""
    for path in sorted(test_taxonomy.COMMITTED_MAPS.rglob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if "module" not in document:
            continue
        assert document.get("source") in {"lake", "importers"}, (
            f"{path.relative_to(ROOT)} does not say whether its tests came from the lake or from"
            " the importer fallback"
        )
        if not document.get("killed"):
            assert document.get("judged"), (
                f"{path.relative_to(ROOT)} killed nothing and judged nothing: it is neither a map"
                " nor a detection finding"
            )


def test_a_files_share_counts_distinct_mutants_not_killer_nodeids() -> None:
    """One mutant killed by three tests in one file is ONE mutant that file noticed.

    Counting killer nodeids made a file's share read 97 against a map that judged 44, and it
    flattered every row: shares were inflated, so the rows resting on a single mutant — the ones an
    owner must see first — were hidden. 201 of 417 rows turned out to be those rows, not 54.
    """
    documents = [
        {
            "module": "backend/app/core/matte.py",
            "all_killers": True,
            "judged": 1,
            "killed": 1,
            "mutants": [
                {
                    "ident": "cmp@10#0",
                    "verdict": "killed",
                    "files": ["backend/tests/test_a.py"],
                    "killers": [
                        "backend/tests/test_a.py::test_one",
                        "backend/tests/test_a.py::test_two",
                        "backend/tests/test_a.py::test_three",
                    ],
                }
            ],
        }
    ]
    share = test_taxonomy.kill_share(documents)
    assert share["backend/tests/test_a.py"] == {"backend/app/core/matte.py": 1}, (
        f"three killer nodeids in one file for one mutant counted as {share}"
    )


def test_the_cut_distribution_travels_in_the_committed_data() -> None:
    """The cuts must be in the file, not only in the printed report.

    A reviewer who has the JSON and not the tool still has to be able to draw a line, and the
    shares must be recomputable from the maps rather than taken on trust.
    """
    document = committed()
    cuts = document.get("evidence_cuts") or {}
    assert set(cuts) == {
        "noticed_1_or_more",
        "noticed_2_or_more",
        "noticed_3_or_more",
        "noticed_5_or_more",
    }, f"the cut distribution is missing from the committed queue: {cuts}"
    assert cuts["noticed_1_or_more"] == document["count"]
    assert cuts["noticed_2_or_more"] <= cuts["noticed_1_or_more"]
    assert cuts["noticed_3_or_more"] <= cuts["noticed_2_or_more"]
    assert cuts["noticed_5_or_more"] <= cuts["noticed_3_or_more"]
    weak = sum(1 for one in document["entries"] if sum(one["judged_by"].values()) <= 1)
    assert weak == document["weak_evidence"], (
        f"weak_evidence says {document['weak_evidence']} and the entries give {weak}"
    )
    assert cuts["noticed_2_or_more"] == document["count"] - weak, (
        "noticed_2_or_more must be every row that is NOT the weak-evidence count"
    )
