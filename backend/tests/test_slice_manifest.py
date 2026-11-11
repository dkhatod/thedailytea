"""The record must not claim more than it measured.

Three faces of one defect, each proved from an artifact rather than from an opinion:

1. **A phone record carried no findings.** `findings_for` read `contract-a4.json` and kept seven
   codes, so a phone record said "no findings" about a page that had some. The on-disk record
   proves it: `harness-local/slice/out/manifest.json` carries `findings: []` on every phone row
   while `contract-phone.json` beside it carries `page.folded` and `pagination.front-short`.
2. **The page's sums were never held to the source's.** `accounting` promises
   "printed + excluded = source, by check" and no check existed, so a lost or a duplicated block
   left the record short and the manifest filed a number nothing had compared. The four bound
   artifacts close today; the injected loss below is what proves nothing was checking.
3. **A cause code named a cause it did not measure.** The structure device's `continuation`
   reason is derived from `len(pages) > 1`, so it says "capacity" on the tracked fixture's phone
   edition, whose pages state `break.picture-deferred` and `break.balanced`.

A record is a claim about measurement, not a summary of intent: no claim here without the
comparison that produced it, and an absent measurement is marked absent, never zero.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import build_intent, surface_plan


def claims() -> Any:
    """Imported inside the tests below: each one may be red while its comparison is missing."""
    from app.composition.intent import claims as module

    return module

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json"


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
    return module, out


def write_plan(out: Path, shape: str, *, accounting: dict, blocks: list[int]) -> None:
    (out / "probe").mkdir(parents=True, exist_ok=True)
    plan = {
        "pages": [
            {
                "number": 1,
                "role": "front",
                "reason": {"kind": "break", "code": "break.picture-deferred"},
                "regions": [
                    {
                        "blocks": {
                            "body": [{"block": block, "kind": "paragraph"} for block in blocks]
                        }
                    }
                ],
            }
        ],
        "accounting": accounting,
    }
    (out / "probe" / f"plan-{shape}.json").write_text(json.dumps(plan))


def write_contract(out: Path, shape: str, codes: list[str]) -> None:
    (out / "probe").mkdir(parents=True, exist_ok=True)
    contract = {"findings": [{"code": code, "params": {}} for code in codes]}
    (out / "probe" / f"contract-{shape}.json").write_text(json.dumps(contract))


def write_ledger(out: Path, reading: list[int], excluded: list[int] | None = None) -> None:
    (out / "probe").mkdir(parents=True, exist_ok=True)
    ledger = {
        "reading": [{"block": block, "kind": "paragraph"} for block in reading],
        "excluded": [{"block": block, "kind": "paragraph"} for block in excluded or ()],
    }
    (out / "probe" / "ledger.json").write_text(json.dumps(ledger))


CLOSED = {"lede": {"source": 2, "printed": 2, "excluded": 0}}


# 1 · the findings a page had reach the record, per shape, bound to the file they came from
def test_a_phone_record_carries_the_findings_its_page_had(
    manifest_under_test: tuple[Any, Path],
) -> None:
    module, out = manifest_under_test
    write_plan(out, "a4", accounting=CLOSED, blocks=[0, 1])
    write_plan(out, "phone", accounting=CLOSED, blocks=[0, 1])
    write_ledger(out, reading=[0, 1])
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
    write_plan(out, "a4", accounting=CLOSED, blocks=[0, 1])
    write_plan(out, "phone", accounting=CLOSED, blocks=[0, 1])
    write_ledger(out, reading=[0, 1])
    write_contract(out, "a4", [])
    records = {(row["snapshot"], row["shape"]): row for row in module.build()["records"]}
    phone = records[("probe", "phone")]
    assert phone["findings"] is None
    assert phone["findings_from"] is None
    assert records[("probe", "a4")]["findings"] == []


# 2 · the page's sums are compared with the source ledger, and a gap is named, not filed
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
    gaps = claims().accounting_gaps(plan, ledger)
    assert {"what": "source", "kind": None, "record": 3, "measured": 3, "blocks": []} not in gaps
    lost = [gap for gap in gaps if gap["blocks"] == [2]]
    assert lost, f"block 2 is in the ledger and on no page; the comparison said {gaps}"
    assert any(gap["what"] == "printed+excluded" and gap["kind"] == "lede" for gap in gaps)


def test_an_accounting_that_does_not_close_refuses_the_gate_page(
    manifest_under_test: tuple[Any, Path],
) -> None:
    module, out = manifest_under_test
    unclosed = {"lede": {"source": 3, "printed": 2, "excluded": 0}}
    write_plan(out, "a4", accounting=unclosed, blocks=[0, 1])
    write_plan(out, "phone", accounting=CLOSED, blocks=[0, 1])
    write_ledger(out, reading=[0, 1, 2])
    write_contract(out, "a4", [])
    write_contract(out, "phone", [])
    manifest = module.build()
    record = next(row for row in manifest["records"] if row["shape"] == "a4")
    assert record["accounting"]["closes"] is False
    assert [gap["blocks"] for gap in record["accounting"]["gaps"] if gap["blocks"]] == [[2]]
    assert module.main() == 1, "a record that does not close must not file its numbers"
    assert not (out / "gate.html").exists()


# 3 · a cause is named only when the pages state it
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
