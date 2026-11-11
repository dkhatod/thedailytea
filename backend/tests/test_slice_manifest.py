"""The record must not claim more than it measured — written for the failure class.

One class per fix, because a test for the instance is not a test for the class
(`evidence-discipline`; the brief's class list):

* **8 · absent is not empty** — a record whose evidence was never read reported `closes: null`,
  `findings: []`, and produced `main() → 0` with a gate page. Three states now, two of which
  block; and a rebuild that raises may not leave the previous gate standing.
* **7 · duplication** — the balance reduced both sides to sets, so the same complete block
  printed twice closed. Counts are counts of occurrences; a block's own `part` record says how
  many fragments to expect, so a legitimate split still closes.
* **2 · unbound claim** — the phone's plan was compared with the a4's ledger, and a cause was
  named from one voice plus one silence. Each shape is compared with its own ledger, and a cause
  needs a continuation and a reason on every content page.

The three original faces stay proved here too: phone findings reaching the record, the page's
sums being held to the source, and `continuation.capacity-break` not naming a cause it did not
measure (`harness-local/slice/out/manifest.json` carries `findings: []` on all four phone rows
beside `contract-phone.json`'s 3 to 22 findings).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import build_intent, slice_report, surface_plan

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json"
SURFACE = ROOT / "scripts" / "slice" / "surface"


def claims() -> Any:
    """Imported inside the tests below: each one may be red while its comparison is missing."""
    from app.composition.intent import claims as module

    return module


def load_manifest() -> Any:
    """`scripts/slice/manifest.py` is a script, not a package module: load it by path."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "slice_manifest_record_under_test", ROOT / "scripts" / "slice" / "manifest.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def manifest_under_test(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Path]:
    """The record builder, writing only inside `tmp_path`: a test must not touch the repo.

    `ROOT` moves with it because every path the manifest publishes is relative to the repository
    it was written in.
    """
    module = load_manifest()
    out = tmp_path / "out"
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "OUT", out)
    monkeypatch.setattr(module, "DOC", tmp_path / "numbers.md")
    monkeypatch.setattr(module, "SHOTS", tmp_path / "shots")
    monkeypatch.setattr(module, "SNAPSHOTS", ("probe",))
    (out / "probe").mkdir(parents=True, exist_ok=True)
    return module, out


CLOSED = {"lede": {"source": 2, "printed": 2, "excluded": 0}}


def write_plan(out: Path, shape: str, *, accounting: dict, blocks: Any) -> None:
    """`blocks` is a list of block numbers, or of `(block, part)` rows for a split paragraph."""
    (out / "probe").mkdir(parents=True, exist_ok=True)
    rows = [
        {"block": row, "kind": "paragraph"}
        if isinstance(row, int)
        else {"block": row[0], "kind": "paragraph", "part": row[1]}
        for row in blocks
    ]
    plan = {
        "pages": [
            {
                "number": 1,
                "role": "front",
                "reason": {"kind": "break", "code": "break.picture-deferred"},
                "regions": [{"blocks": {"body": rows}}],
            }
        ],
        "accounting": accounting,
    }
    (out / "probe" / f"plan-{shape}.json").write_text(json.dumps(plan))


def write_contract(out: Path, shape: str, codes: Any) -> None:
    """`codes` is a list of finding codes, or a whole payload for a contract that is malformed."""
    (out / "probe").mkdir(parents=True, exist_ok=True)
    payload = codes if isinstance(codes, dict) else {
        "findings": [{"code": code, "params": {}} for code in codes]
    }
    (out / "probe" / f"contract-{shape}.json").write_text(json.dumps(payload))


def write_ledger(
    out: Path, shape: str, reading: list[int], excluded: list[int] | None = None
) -> None:
    (out / "probe").mkdir(parents=True, exist_ok=True)
    ledger = {
        "reading": [{"block": block, "kind": "paragraph"} for block in reading],
        "excluded": [{"block": block, "kind": "paragraph"} for block in excluded or ()],
    }
    (out / "probe" / f"ledger-{shape}.json").write_text(json.dumps(ledger))


def write_closed_record(out: Path) -> None:
    """Both shapes: two blocks, two printed, one ledger each, and a contract each."""
    for shape in ("a4", "phone"):
        write_plan(out, shape, accounting=CLOSED, blocks=[0, 1])
        write_ledger(out, shape, reading=[0, 1])
        write_contract(out, shape, [])


# 8 · absent is not empty: a finding nobody read is not "no findings"
def test_a_phone_record_carries_the_findings_its_page_had(
    manifest_under_test: tuple[Any, Path],
) -> None:
    module, out = manifest_under_test
    write_closed_record(out)
    write_contract(out, "a4", ["pagination.front-short"])
    write_contract(out, "phone", ["page.folded", "pagination.front-short"])
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    phone = records[("probe", "phone")]
    assert [row["code"] for row in phone["findings"]] == [
        "page.folded",
        "pagination.front-short",
    ], "the phone record dropped the findings its own page carried"
    assert [row["code"] for row in records[("probe", "a4")]["findings"]] == [
        "pagination.front-short"
    ], "the a4 record read the phone's contract, or the other way round"
    assert phone["findings_from"]["path"] == "out/probe/contract-phone.json"


def test_a_finding_nobody_read_is_absent_and_not_zero(
    manifest_under_test: tuple[Any, Path],
) -> None:
    """No contract is not "no findings": the record says the measurement did not happen."""
    module, out = manifest_under_test
    write_closed_record(out)
    (out / "probe" / "contract-phone.json").unlink()
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    phone = records[("probe", "phone")]
    assert phone["findings"] is None
    assert phone["findings_from"] is None
    assert records[("probe", "a4")]["findings"] == []
    assert phone["not_compared"] == [
        {"what": "findings", "why": "no contract-phone.json"}
    ], "an unread contract must say so, in the record, by name"


@pytest.mark.parametrize("payload", [{"schema": 1}, {"findings": None}], ids=["missing", "null"])
def test_a_contract_without_a_readable_findings_field_is_not_zero(
    manifest_under_test: tuple[Any, Path], payload: dict
) -> None:
    """A present contract whose field cannot be read is not a claim that the page had none."""
    module, out = manifest_under_test
    write_closed_record(out)
    write_contract(out, "phone", payload)
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    phone = records[("probe", "phone")]
    assert phone["findings"] is None, "a missing field was read as an empty list"
    assert phone["not_compared"] == [
        {"what": "findings", "why": "contract-phone.json carries no findings list"}
    ]


def test_a_record_with_no_evidence_blocks_the_gate(
    manifest_under_test: tuple[Any, Path],
) -> None:
    """The headline: no ledger and no contract printed `main() → 0` and wrote a gate page."""
    module, out = manifest_under_test
    write_plan(out, "a4", accounting=CLOSED, blocks=[0, 1])
    write_plan(out, "phone", accounting=CLOSED, blocks=[0, 1])
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    assert set(records[("probe", "phone")]["not_compared"][0]) == {"what", "why"}
    assert [row["what"] for row in records[("probe", "phone")]["not_compared"]] == [
        "accounting",
        "findings",
    ]
    assert module.build()["not_compared"], "an unmeasured record is not a passed record"
    (out / "gate.html").write_text("a verdict from the last run")
    assert module.main() == 1, "a record with no evidence must not publish a gate page"
    assert not (out / "gate.html").exists()


# 8 · a failed rebuild may not leave the previous gate standing
def test_a_failed_rebuild_leaves_no_gate_standing(
    manifest_under_test: tuple[Any, Path],
) -> None:
    module, out = manifest_under_test
    write_closed_record(out)
    (out / "gate.html").write_text("a verdict from the last run")
    (out / "manifest.json").write_text("{}")
    (out / "probe" / "plan-phone.json").write_text("{ not json")
    with pytest.raises(json.JSONDecodeError):
        module.main()
    assert not (out / "gate.html").exists(), "the previous verdict outlived the build that failed"
    assert not (out / "manifest.json").exists()


# 7 · duplication: counts are counts of occurrences, and a split is one block
def test_a_record_that_lost_a_block_does_not_close() -> None:
    plan = {
        "pages": [
            {
                "role": "front",
                "regions": [{"blocks": {"body": [{"block": 0}, {"block": 1}]}}],
            }
        ],
        "accounting": {"lede": {"source": 3, "printed": 2, "excluded": 0}},
    }
    ledger = {"reading": [{"block": 0}, {"block": 1}, {"block": 2}], "excluded": []}
    gaps = claims().accounting_balance(plan, ledger)["gaps"]
    lost = [gap for gap in gaps if gap["blocks"] == [2]]
    assert lost, f"block 2 is in the ledger and on no page; the comparison said {gaps}"
    assert any(gap["what"] == "printed+excluded" and gap["kind"] == "lede" for gap in gaps)


def test_a_block_printed_twice_does_not_close() -> None:
    """The same complete block on two pages is the same material counted twice (class 7)."""
    plan = {
        "pages": [
            {"role": "front", "regions": [{"blocks": {"body": [{"block": 0}, {"block": 1}]}}]},
            {"role": "reading", "regions": [{"blocks": {"body": [{"block": 1}]}}]},
        ],
        "accounting": {"lede": {"source": 2, "printed": 2, "excluded": 0}},
    }
    ledger = {"reading": [{"block": 0}, {"block": 1}], "excluded": []}
    gaps = claims().accounting_balance(plan, ledger)["gaps"]
    assert [gap["what"] for gap in gaps] == ["duplicated-block"], gaps
    assert gaps[0]["blocks"] == [1]
    assert gaps[0]["record"] == 2 and gaps[0]["measured"] == 1


def test_a_split_paragraph_is_one_block() -> None:
    """Two fragments of one block print twice and count once: the row's own `part` says so."""
    plan = {
        "pages": [
            {
                "role": "front",
                "regions": [
                    {"blocks": {"body": [{"block": 0, "part": {"index": 1, "of": 2}}]}}
                ],
            },
            {
                "role": "reading",
                "regions": [
                    {"blocks": {"body": [{"block": 0, "part": {"index": 2, "of": 2}}]}}
                ],
            },
        ],
        "accounting": {"lede": {"source": 1, "printed": 1, "excluded": 0}},
    }
    ledger = {"reading": [{"block": 0}], "excluded": []}
    balance = claims().accounting_balance(plan, ledger)
    assert balance["closes"] is True, balance["gaps"]


def test_a_second_fragment_without_its_first_is_named() -> None:
    plan = {
        "pages": [
            {"role": "front", "regions": [{"blocks": {"body": [{"block": 0}]}}]},
            {"role": "reading", "regions": [{"blocks": {"body": [{"block": 1}]}}]},
        ],
        "accounting": {"lede": {"source": 2, "printed": 2, "excluded": 0}},
    }
    ledger = {"reading": [{"block": 0}, {"block": 1}], "excluded": []}
    assert claims().accounting_balance(plan, ledger)["closes"] is True


def test_an_accounting_that_does_not_close_refuses_the_gate_page(
    manifest_under_test: tuple[Any, Path],
) -> None:
    module, out = manifest_under_test
    unclosed = {"lede": {"source": 3, "printed": 2, "excluded": 0}}
    write_plan(out, "a4", accounting=unclosed, blocks=[0, 1])
    write_plan(out, "phone", accounting=CLOSED, blocks=[0, 1])
    for shape in ("a4", "phone"):
        write_ledger(out, shape, reading=[0, 1, 2])
        write_contract(out, shape, [])
    record = next(row for row in module.build()["records"] if row["shape"] == "a4")
    assert record["accounting"]["closes"] is False
    assert [gap["blocks"] for gap in record["accounting"]["gaps"] if gap["blocks"]] == [[2]]
    assert module.main() == 1, "a record that does not close must not file its numbers"
    assert not (out / "gate.html").exists()


# 2 · unbound claim: each shape against its own ledger
def test_each_shape_is_compared_with_its_own_ledger(
    manifest_under_test: tuple[Any, Path],
) -> None:
    """The phone's plan with the a4's ledger closed, whatever the phone's own ledger says."""
    module, out = manifest_under_test
    for shape in ("a4", "phone"):
        write_plan(out, shape, accounting=CLOSED, blocks=[0, 1])
        write_contract(out, shape, [])
    write_ledger(out, "a4", reading=[0, 1])
    write_ledger(out, "phone", reading=[0, 1, 2, 3])
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    assert records[("probe", "a4")]["accounting"]["closes"] is True
    phone = records[("probe", "phone")]["accounting"]
    assert phone["closes"] is False, "the phone's plan closed only against the a4's ledger"
    assert phone["ledger"]["printed"] == 4


def test_the_build_writes_a_ledger_per_shape(tmp_path: Path) -> None:
    """The record cannot bind a per-shape ledger the build never wrote (class 2)."""
    material = json.loads(FIXTURE.read_text())
    slice_report(
        material,
        snapshot="probe",
        origin="",
        out_dir=tmp_path,
        surface_dir=SURFACE,
        write=True,
    )
    for shape in ("a4", "phone"):
        path = tmp_path / "probe" / f"ledger-{shape}.json"
        assert path.exists(), f"no {path.name}: both shapes would share one ledger"
        assert json.loads(path.read_text())["reading"], "an empty ledger proves nothing"


# 2 and 8 · the continuation cause, from its pages
def test_the_continuation_record_names_the_reason_the_pages_state() -> None:
    material = json.loads(FIXTURE.read_text())
    for shape in ("a4", "phone"):
        plan = surface_plan(build_intent(material, shape=shape), shape=shape)
        record = claims().continuation_cause(plan["pages"])
        assert record["breaks"], "the plan's pages carry no reason, so nothing was measured"
        assert "continuation.capacity-break" not in json.dumps(record), (
            "the record named a cause its own pages do not state"
        )
    phone = claims().continuation_cause(
        surface_plan(build_intent(material, shape="phone"), shape="phone")["pages"]
    )
    assert phone["breaks"].get("break.picture-deferred") == 1
    assert phone["cause"] is None, "three reasons are not one cause"


def test_one_reason_is_named_as_the_page_states_it() -> None:
    pages = [
        {"role": "front", "reason": {"kind": "break", "code": "break.picture-deferred"}},
        {"role": "reading", "reason": {"kind": "break", "code": "break.picture-deferred"}},
        {"role": "close", "reason": {"kind": "page", "code": "page.close"}},
    ]
    record = claims().continuation_cause(pages)
    assert record["cause"] == "break.picture-deferred"
    assert record["pages"] == 2, "the close page is not a content page"


def test_a_cause_is_not_claimed_from_silence() -> None:
    """One voice and one absence is not agreement (class 8)."""
    pages = [
        {"role": "front", "reason": {"kind": "break", "code": "break.folded"}},
        {"role": "reading"},
    ]
    record = claims().continuation_cause(pages)
    assert record["cause"] is None, "a page with no reason was counted as agreeing"
    assert record["unreasoned"] == 1
    assert record["breaks"] == {"break.folded": 1}


def test_a_single_page_has_no_continuation_to_explain() -> None:
    pages = [{"role": "front", "reason": {"kind": "break", "code": "break.folded"}}]
    record = claims().continuation_cause(pages)
    assert record["cause"] is None
    assert record["pages"] == 1


# 1 and 2 · the item is part of the block's identity
def test_a_two_item_record_closes_on_both_shapes(
    manifest_under_test: tuple[Any, Path],
) -> None:
    """`synthetic` prints two items; block 0 of `item-01` is not block 0 of `item-00`.

    The plan covers 22 blocks of one item and 3 of another, and a block number is per item. Read
    against the lead's ledger alone, the second story's three blocks looked like three duplicates
    of the first's, so the phone (and the A4) could never close. The pair is the falsifier: every
    item's ledger, every shape, and the sums equal on both sides.
    """
    module, out = manifest_under_test
    material = json.loads(FIXTURE.read_text())
    slice_report(
        material, snapshot="probe", origin="", out_dir=out, surface_dir=SURFACE, write=True
    )
    for shape in ("a4", "phone"):
        ledgers = sorted(path.name for path in (out / "probe").glob(f"ledger-{shape}-*.json"))
        assert ledgers == [
            f"ledger-{shape}-item-00.json",
            f"ledger-{shape}-item-01.json",
        ], f"one ledger per item, or the second story is unaccounted: {ledgers}"
        plan = json.loads((out / "probe" / f"plan-{shape}.json").read_text())
        record = module.accounting_record("probe", shape, plan)
        assert record["closes"] is True, (shape, record["gaps"])
        assert record["sums"] == record["ledger"], (shape, record["sums"], record["ledger"])
        assert not [gap for gap in record["gaps"] if gap["what"] == "duplicated-block"]
        # And the defect that was: the same plan against the lead's ledger alone.
        lead = json.loads((out / "probe" / f"ledger-{shape}.json").read_text())
        assert claims().accounting_balance(plan, lead)["closes"] is False, (
            f"{shape}: one item's ledger cannot account for a two-item plan"
        )


def test_a_duplicate_inside_a_second_item_does_not_close() -> None:
    """The item in the key does not blind the check: the same block twice still fails."""
    plan = {
        "lead": {"item": "item-00"},
        "pages": [
            {
                "number": 1,
                "item": "item-00",
                "regions": [{"blocks": {"body": [{"block": 0, "kind": "paragraph"}]}}],
            },
            {
                "number": 2,
                "item": "item-01",
                "regions": [
                    {
                        "blocks": {
                            "body": [
                                {"block": 0, "kind": "paragraph"},
                                {"block": 0, "kind": "paragraph"},
                            ]
                        }
                    }
                ],
            },
        ],
        "accounting": {"lede": {"source": 2, "printed": 2, "excluded": 0}},
    }
    ledgers = [
        {"item": "item-00", "reading": [{"block": 0}], "excluded": []},
        {"item": "item-01", "reading": [{"block": 0}], "excluded": []},
    ]
    gaps = claims().accounting_balance_of(plan, ledgers)["gaps"]
    assert [gap["what"] for gap in gaps] == ["duplicated-block"], gaps
    assert gaps[0]["blocks"] == [0], "the block a reader would look for"
    assert gaps[0]["item"] == "item-01", "and the item it belongs to"


# 8 · the bound count reaches the record, with its denominator (TASK-DK0318)
def test_a_partial_measurement_is_filed_beside_the_number(
    manifest_under_test: tuple[Any, Path],
) -> None:
    """A half-measured shape names both counts in the record, not only in a log."""
    module, out = manifest_under_test
    for shape in ("a4", "phone"):
        write_plan(out, shape, accounting=CLOSED, blocks=[0, 1])
        write_ledger(out, shape, reading=[0, 1])
        write_contract(out, shape, [])
    (out / "probe" / "dom-1440.json").write_text(
        json.dumps(
            {
                "pages": [
                    {
                        "id": "page-1",
                        "blocks": [
                            {"block": 0, "height": 120.0},
                            {"block": 1, "height": None},
                        ],
                    }
                ]
            }
        )
    )
    record = next(row for row in module.build()["records"] if row["shape"] == "a4")
    assert record["measurement"] == {"drawn": 2, "bound": 1, "rows": 2}, record["measurement"]
    named = [row for row in record["not_compared"] if row["what"] == "measurement"]
    assert named, record["not_compared"]
    assert "1 of 2 blocks" in named[0]["why"], named[0]
