"""A measured snapshot is evidence only while a manifest binds it to plan and surface.

`harness-local/slice/out/` is rebuilt by other processes while tests read it. A test that
trusts the file takes heights from one plan under another plan's material: it goes red for a
reason that is not the code, and the red is dismissed as noise. These tests are the falsifiers
for the binder: a stale copy is refused with the mismatch named, a current copy is accepted,
and an absent input is named rather than passed.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from app.composition.intent import gate, report
from tests._artifacts import ROOT, SURFACE, block_heights, drawn_document

SNAPSHOT = "tiny"
SHAPE = "a4"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot_dir(tmp_path: Path, *, status: str = gate.CURRENT) -> Path:
    """A whole artifact tree, consistent: the state a rebuilt snapshot is in when it is right."""
    out = tmp_path / "out"
    (out / SNAPSHOT).mkdir(parents=True)
    plan = out / SNAPSHOT / "plan-a4.json"
    plan.write_bytes(b'{"pages": []}\n')
    drawn = out / SNAPSHOT / "dom-1440.json"
    surface = report.surface_revision(SURFACE)
    drawn.write_text(
        json.dumps(
            {
                "plan_sha256": _sha(plan.read_bytes()),
                "surface_sha256": surface,
                "pages": [{"blocks": [{"block": 0, "height": 100.0, "cost": 114.0}]}],
            }
        )
    )
    record = {
        "snapshot": SNAPSHOT,
        "shape": SHAPE,
        "width": 1440,
        "status": status,
        "plan": {"path": str(plan), "sha256": _sha(plan.read_bytes())},
        "dom": {"path": str(drawn), "sha256": _sha(drawn.read_bytes())},
        "plan_sha256": _sha(plan.read_bytes()),
        "dom_plan_sha256": _sha(plan.read_bytes()),
        "surface_sha256": surface,
        "dom_surface_sha256": surface,
    }
    (out / "manifest.json").write_text(
        json.dumps({"schema": 1, "surface_sha256": surface, "records": [record]})
    )
    return out


def test_a_current_snapshot_is_accepted_and_its_heights_are_read(tmp_path):
    out = snapshot_dir(tmp_path)
    drawn = drawn_document(SNAPSHOT, SHAPE, out=out, surface=SURFACE)
    assert drawn["pages"][0]["blocks"][0]["block"] == 0, "the accepted file is the one read"
    assert block_heights(drawn) == {0: 114.0}, "a block costs the page its `cost`, not its height"


def test_a_plan_that_moved_under_its_snapshot_is_refused_by_digest(tmp_path):
    out = snapshot_dir(tmp_path)
    (out / SNAPSHOT / "plan-a4.json").write_bytes(b'{"pages": [{"number": 1}]}\n')
    with pytest.raises(pytest.skip.Exception, match=r"plan_sha256 .* != dom_plan_sha256"):
        drawn_document(SNAPSHOT, SHAPE, out=out, surface=SURFACE)


def test_a_snapshot_rewritten_under_the_same_plan_is_refused_by_digest(tmp_path):
    """The mid-rebuild case: a re-measure wrote new pages and the manifest is not rewritten yet."""
    out = snapshot_dir(tmp_path)
    drawn = out / SNAPSHOT / "dom-1440.json"
    binding = json.loads(drawn.read_text())
    binding["pages"] = []
    drawn.write_text(json.dumps(binding))
    with pytest.raises(pytest.skip.Exception, match=r"dom.sha256 .* != record.dom.sha256"):
        drawn_document(SNAPSHOT, SHAPE, out=out, surface=SURFACE)


def test_a_record_that_is_not_current_is_refused_by_name(tmp_path):
    out = snapshot_dir(tmp_path, status="stale-plan")
    with pytest.raises(pytest.skip.Exception, match="status=stale-plan"):
        drawn_document(SNAPSHOT, SHAPE, out=out, surface=SURFACE)


def test_an_absent_manifest_is_named_not_passed(tmp_path):
    with pytest.raises(pytest.skip.Exception, match="no artifact manifest at"):
        drawn_document(SNAPSHOT, SHAPE, out=tmp_path / "out", surface=SURFACE)


def test_an_absent_snapshot_file_is_named_not_passed(tmp_path):
    out = snapshot_dir(tmp_path)
    (out / SNAPSHOT / "dom-1440.json").unlink()
    missing = f"no {SNAPSHOT} {SHAPE} drawn page at"
    with pytest.raises(pytest.skip.Exception, match=re.escape(missing)):
        drawn_document(SNAPSHOT, SHAPE, out=out, surface=SURFACE)


def test_the_repo_snapshot_is_read_by_the_same_rule():
    """In the repo itself the binder either skips with a reason or returns a bound document."""
    out = ROOT / "harness-local" / "slice" / "out"
    if not (out / "manifest.json").exists():
        pytest.skip("no harness-local artifacts in this tree")
    drawn = drawn_document("long-read", "a4")
    assert drawn["pages"], "a bound document carries the pages the browser drew"
