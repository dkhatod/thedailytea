"""The escape-rate proof: one recorded selection judged by a `land-suite` run moves the number.

Split from `parameter_inputs_pages.py` when that module reached its 700-line ceiling: that module
owns the census pages' fixtures, this one lake fixture had no room left beside them.
`scripts/parameter_proofs.py` merges each module's `PROOFS`, so a registry row names one function.
Like every proof here it proves the number **moves with its input**, never that the number is
right: an empty lake is NOT MEASURED, a clean `land-suite` truth run at the selection's sha gives
0 escapes, one unselected test failing in it gives 1 escaped of 1 not-selected pair, and flipping
it back restores 0.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from parameter_inputs import ProofFailed  # noqa: E402  # pyrefly: ignore[missing-import]
from parameter_inputs_pages import _module  # noqa: E402  # pyrefly: ignore[missing-import]

ESCAPE_RATE = ROOT / "scripts" / "escape_rate.py"


def _escape_rate_numbers(path: Path) -> tuple[int, int, int]:
    """`make escape-rate --from <lake>`'s headline: (selections, judged, escaped)."""
    page = io.StringIO()
    with contextlib.redirect_stdout(page):
        code = _module(ESCAPE_RATE).main(["--from", str(path), "--json"])
    if code != 0:
        raise ProofFailed(f"`escape-rate --from` exited {code}, not 0: no rate to prove")
    report = json.loads(page.getvalue())["report"]
    if report is None:
        raise ProofFailed("`escape-rate --from` refused the fixture lake: no report")
    return report["selections"], report["judged"], report["escaped"]


def a_recorded_selection_moves_the_escape_rate() -> str:
    """`scripts/escape_rate.py`: one recorded selection + one red `land-suite` truth run is one
    escaped failure pair, not a typed number.

    The fixture is a temp lake: empty reads `NOT MEASURED` (0 judged), one selection judged by a
    green `land-suite` run at its sha reads 0 escapes, flipping one unselected test in that run to
    failed reads 1 escaped of 1 not-selected pair, and flipping it back gives 0 escaped again.
    """
    import duckdb  # a project dependency, imported here like the other page fixtures
    from tools.test_visibility import schema  # pyrefly: ignore[missing-import]

    # Nodeids, not citations: the `.py` + double-colon shape is assembled rather than written out
    # so the doc-citation sweep (which reads every `.py` outside `tests/` for a file-then-symbol
    # citation) cannot read this lake fixture as one.
    sel_node = "t/test_sel" + ".py::test_sel"
    blind_node = "t/test_blind" + ".py::test_blind"
    head = "a" * 40
    where = datetime(2026, 12, 16, 12, 0, 0)
    with tempfile.TemporaryDirectory(prefix="parameter-escape-rate-") as tmp:
        path = Path(tmp) / "visibility.duckdb"
        conn = duckdb.connect(str(path))
        try:
            for statement in schema.statements():
                conn.execute(statement)
        finally:
            conn.close()
        empty = _escape_rate_numbers(path)
        if empty != (0, 0, 0):
            raise ProofFailed(f"an empty lake read {empty}, not NOT MEASURED (0, 0, 0)")

        conn = duckdb.connect(str(path))
        try:
            conn.execute(
                "INSERT INTO selection_runs (run_id, pr, base_sha, head_sha, selected_nodeids,"
                " reasons, changed_files, mode, created_at)"
                " VALUES ('sel-proof', '7', ?, ?, ?, ['direct'], ['t/x.py'], 'coverage', ?)",
                ["b" * 40, head, [sel_node], where],
            )
            conn.execute(
                "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
                " passed, failed, skipped, xfail, host)"
                " VALUES ('landing-proof', ?, ?, 'land-suite', 0, 'green', 1, 0, 0, 0, 'proof')",
                [where, where],
            )
            conn.execute(
                "INSERT INTO git_snapshots (run_id, sha, branch, dirty, subject, committed_at)"
                " VALUES ('landing-proof', ?, 'main', false, 'proof', ?)",
                [head, where],
            )
            for nodeid, outcome in ((sel_node, "passed"), (blind_node, "passed")):
                conn.execute(
                    "INSERT INTO test_results (run_id, nodeid, file, line, outcome, attempt)"
                    " VALUES ('landing-proof', ?, ?, 1, ?, 1)",
                    [nodeid, nodeid.split("::")[0], outcome],
                )
        finally:
            conn.close()
        unproven = _escape_rate_numbers(path)
        if unproven != (1, 0, 0):
            raise ProofFailed(f"a green truth run read {unproven}, not UNPROVEN (1, 0, 0)")

        def flip(outcome: str, verdict: str, exit_code: int) -> tuple[int, int, int]:
            conn = duckdb.connect(str(path))
            try:
                conn.execute(
                    "UPDATE test_results SET outcome = ?, signature = ?"
                    " WHERE run_id = 'landing-proof' AND nodeid = ?",
                    [outcome, None if outcome == "passed" else "sig-proof", blind_node],
                )
                conn.execute(
                    "UPDATE runs SET verdict = ?, exit_code = ? WHERE run_id = 'landing-proof'",
                    [verdict, exit_code],
                )
            finally:
                conn.close()
            return _escape_rate_numbers(path)

        escaped = flip("failed", "red", 1)
        if escaped != (1, 1, 1):
            raise ProofFailed(f"a blind failure read {escaped}, not 1 escaped of 1 pair")
        back = flip("passed", "green", 0)
        if back != unproven:
            raise ProofFailed(f"reverting the failure read {back}, not {unproven}")
    return (
        f"selections/judged/escaped 0/0/0 → {unproven[0]}/{unproven[1]}/{unproven[2]} → "
        f"{escaped[0]}/{escaped[1]}/{escaped[2]} → {back[0]}/{back[1]}/{back[2]} restored"
    )


#: The proofs this module owns, by the name a row's `proof` field uses.
PROOFS: dict[str, Callable[[], str]] = {
    "a_recorded_selection_moves_the_escape_rate": a_recorded_selection_moves_the_escape_rate,
}
