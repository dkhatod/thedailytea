"""The tip-audit checks pin is derived live from the sabotage catalogue, not hand-bumped."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def test_a_new_catalogue_row_moves_the_derived_tip_audit_pin(tmp_path: Path) -> None:
    """A row added in another lane moves the walls denominator; the writer derives the new pin."""
    from git_fixtures import head_tree  # pyrefly: ignore[missing-import]
    from harness.core import proc  # pyrefly: ignore[missing-import]

    census_json = REPO / "evidence" / "projection" / "census.json"
    before = json.loads(census_json.read_text(encoding="utf-8"))["byte_baselines"]
    assert isinstance(before["tip-audit checks"], int)
    with head_tree(tmp_path) as tree:
        catalogue = tree / "scripts" / "sabotage_catalogue.py"
        text = catalogue.read_text(encoding="utf-8")
        marker = "ENTRIES: tuple[Entry, ...] = (*ENTRIES, *GATE_ENTRIES)"
        assert marker in text, "the catalogue tail moved; update this writer test's marker"
        fake = (
            marker + "\nENTRIES = (\n    *ENTRIES,\n    Entry(\n"
            '        name="auto-pin-fake-probe",\n'
            '        guard="scripts/sabotage.py::test_never_run",\n'
            '        target="missing-auto-pin-probe.txt",\n'
            '        create="# one extra catalogue row\\n",\n'
            '        gate="true",\n'
            '        expect="probe",\n'
            '        note="moves the walls denominator by one",\n'
            "    ),\n)"
        )
        catalogue.write_text(text.replace(marker, fake, 1), encoding="utf-8")
        ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=tree, timeout=300)
        assert ran.code == 0, ran.stderr
        out = json.loads(
            (tree / "evidence" / "projection" / "census.json").read_text(encoding="utf-8")
        )
        after = out["byte_baselines"]["tip-audit checks"]
        assert after == before["tip-audit checks"] + 1, (
            f"a new sabotage row must move the derived pin: {before} -> {after}"
        )
        quoted = proc.run(
            [sys.executable, "scripts/projection_quotes.py", "--write"], cwd=tree, timeout=120
        )
        assert quoted.code == 0, quoted.stderr
        doc = (tree / "docs" / "projection-layer-design.md").read_text(encoding="utf-8")
        assert f"{after} checks" in doc, "projection_quotes did not re-quote the moved pin"
