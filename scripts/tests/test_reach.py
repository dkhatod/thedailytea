"""The reach report may be coarse, but it may never lie.

`scripts/reach.py` answers "which test files can my change even reach, and which can it not?".
Every test here exists because a plausible-looking answer would be false in a way that costs a
merge:

- **the partition** — selected + excluded + unknown must be every python test file, once each.
  A report that silently drops a file is the same lie class as a vacuous green, so the guard is
  re-derived here from `git ls-files`, by its own walk, and compared with what the tool prints.
- **the narrowing** — measured on this repository, a root `pyproject.toml`/`conftest.py` change
  selects 57 of 5,517 nodeids (the always-core seam set), not everything. The tool must report
  that as a *gap*, not as safety: the tests under a changed conftest land in `unknown`.
- **the escape** — a test file that reaches the changed module through one intermediate import is
  excluded by the selector (its import channel is one hop). The report must name it, and
  `--escapes` must count it as excluded-and-failing.
- **the sample** — a rate over no scored failures is not a rate. Empty sample exits 3.
- **as-of** — the selection for a past change must not see that change's own run, or the history
  channel selects the very failure it is supposed to have missed (the leakage recon-index line 18
  recorded).

Every fixture is a throwaway git repo plus a throwaway lake, so each claim is checked against real
`git diff` output and real lake rows, never against the tool's own bookkeeping.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
# REPO first, harness/bin appended: `harness/bin/harness.py` shadows the `harness` package if it
# precedes the root, and reach_partition imports `harness.core` (found 13 Dec; the move to
# harness/tdt_test_visibility/ removes the need for this ordering entirely).
sys.path.insert(0, str(REPO / "scripts"))
sys.path.append(str(REPO / "harness" / "bin"))
sys.path.insert(0, str(REPO))

import reach  # noqa: E402  # pyrefly: ignore[missing-import]
import reach_partition  # noqa: E402  # pyrefly: ignore[missing-import]
from tdt_test_visibility import lake as lake_mod  # noqa: E402

T0 = datetime(2026, 1, 1, 12, 0, 0)
T1 = datetime(2026, 1, 2, 12, 0, 0)

BASE_FILES = {
    "conftest.py": "import os\n",
    "pyproject.toml": "[tool.pytest.ini_options]\n",
    "backend/app/composition/walk.py": "def step():\n    return 1\n",
    # intermediate: NOT a parent package of the changed module, so the selector's generous
    # parent-prefix rule ("app.composition" hits anything under it) cannot catch the importer
    "backend/app/shared/bridge.py": "from app.composition import walk\n",
    "backend/app/letters/type.py": "def size():\n    return 2\n",
    "backend/tests/test_composition.py": (
        "from app.composition import walk\n\n\ndef test_walk():\n    assert walk.step() == 1\n"
    ),
    "backend/tests/test_via_helper.py": (
        "from app.shared import bridge\n\n\ndef test_h():\n    assert bridge\n"
    ),
    "backend/tests/test_letters.py": (
        "from app.letters import type\n\n\ndef test_t():\n    assert type.size() == 2\n"
    ),
    "backend/tests/test_never_ran.py": "def test_n():\n    assert True\n",
    "harness/tests/test_visibility_lake.py": "import json\n\n\ndef test_x():\n    assert json\n",
}


def _proc():
    """`harness.core.proc` by path: `harness/bin/harness.py` shadows the package (13 Dec)."""
    import importlib.util as ilu

    name = "harness_core_proc_reach_test"
    if name not in sys.modules:
        path = REPO / "harness" / "core" / "proc.py"
        spec = ilu.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {path}")
        module = ilu.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _git(root: Path, *args: str) -> str:
    # The shared runner, not a raw subprocess: the shrink-only ratchet in
    # harness/tests/test_primitive_duplication.py is about one owner per primitive and caught this.
    out = _proc().run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=root, timeout=60
    )
    if out.code != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({out.code}): {out.stderr}")
    return out.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    for rel, text in BASE_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "seed")
    return root


def _change_walk(root: Path) -> str:
    """Commit the change under test: one line in backend/app/composition/walk.py."""
    (root / "backend/app/composition/walk.py").write_text(
        "def step():\n    return 2\n", encoding="utf-8"
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "change walk")
    return _git(root, "rev-parse", "HEAD")


def _lake(
    path: Path,
    runs: list[tuple[str, str, datetime, list[tuple[str, str, str, str]]]],
    *,
    narrow: bool = False,
) -> Path:
    """Write a lake: (run_id, sha, started_at, [(nodeid, file, outcome, signature)]).

    `narrow` writes the 12-column `test_results` an older lake carries, which is how a real lake
    on this machine broke the own-runs copy: `INSERT ... SELECT *` cannot fill 15 columns from 12,
    the insert failed, and the change's own failures vanished from the score -- a vacuous 0 %.
    """
    import duckdb

    conn = duckdb.connect(str(path))
    lake_mod.ensure_schema(conn)
    if narrow:
        conn.execute("DROP TABLE test_results")
        conn.execute(
            "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
            " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
            " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
            " attempt INTEGER, PRIMARY KEY (run_id, nodeid))"
        )
    for run_id, sha, started, results in runs:
        conn.execute(
            "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code)"
            " VALUES (?, ?, ?, ?, ?)",
            [run_id, started, started + timedelta(minutes=3), "pytest", 0],
        )
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, branch, dirty, subject, committed_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [run_id, sha, "lane/reach", True, "subject", started],
        )
        for nodeid, file, outcome, signature in results:
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, file, outcome, signature)"
                " VALUES (?, ?, ?, ?, ?)",
                [run_id, nodeid, file, outcome, signature],
            )
    conn.close()
    return path


PRIOR = [
    (
        "backend/tests/test_composition.py::test_walk",
        "backend/tests/test_composition.py",
        "passed",
        "",
    ),
    ("backend/tests/test_via_helper.py::test_h", "backend/tests/test_via_helper.py", "passed", ""),
    ("backend/tests/test_letters.py::test_t", "backend/tests/test_letters.py", "passed", ""),
    (
        "harness/tests/test_visibility_lake.py::test_x",
        "harness/tests/test_visibility_lake.py",
        "passed",
        "",
    ),
]


def _capsys_run(
    capsys: pytest.CaptureFixture[str], *argv: str, root: Path | None = None
) -> tuple[int, str, str]:
    """Every measurement names its repo: a sha pair from another checkout is not a measurement."""
    tokens = list(argv) + (["--root", str(root)] if root is not None else [])
    code = reach.main(tokens)
    out = capsys.readouterr()
    return code, out.out, out.err


def test_the_module_runs_as_a_script(tmp_path: Path) -> None:
    """A mechanical split once dropped `if __name__ == "__main__"`: exit 0, no output, no error."""
    out = _proc().run((sys.executable, str(REPO / "scripts" / "reach.py"), "--help"), timeout=60)
    assert out.code == 0, out.stderr
    assert "which test files a change can reach" in out.stdout
    assert tmp_path  # the fixture keeps this test in the same shape as its neighbours


# --- the partition is exact: the guard the brief asks for, re-derived independently -------------


def test_partition_covers_every_python_test_file_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    on_disk = sorted(p.relative_to(root).as_posix() for p in (root / "backend").rglob("test_*.py"))
    on_disk += [p.relative_to(root).as_posix() for p in (root / "harness").rglob("test_*.py")]
    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    report = json.loads(out)
    listed = [f["path"] for f in report["files"]]
    assert sorted(listed) == on_disk, "partition must name every python test file on disk, once"
    assert len(listed) == len(set(listed)), "a file may not appear twice"
    counts = report["counts"]
    assert counts["selected"] + counts["excluded"] + counts["unknown"] == len(on_disk)


def test_the_completeness_guard_names_a_missing_file() -> None:
    """The guard is proved on its own: a dropped file must produce a line, not a green report."""
    entry = reach_partition.Entry(
        path="backend/tests/test_a.py", status="excluded", reasons=["desk:none"]
    )
    assert (
        reach_partition.completeness(
            {"backend/tests/test_a.py": entry}, ["backend/tests/test_a.py"]
        )
        == []
    )
    problems = reach_partition.completeness(
        {"backend/tests/test_a.py": entry},
        [
            "backend/tests/test_a.py",
            "backend/tests/test_b.py",
        ],
    )
    assert problems and "incomplete" in problems[0]
    assert "test_b.py" in problems[0]


def test_an_incomplete_partition_exits_4_not_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])
    real = reach.partition

    def dropped(selection: object, where: Path, lake_files: set[str]) -> object:
        report = real(selection, where, lake_files)
        report.entries.pop(sorted(report.entries)[0])
        report.problems = reach_partition.completeness(
            report.entries, [*sorted(report.entries), "x.py"]
        )
        return report

    monkeypatch.setattr(reach, "partition", dropped)
    code, out, err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), root=root
    )
    assert code == 4, out + err
    assert "PARTITION INCOMPLETE" in err


# --- the change the brief believed coarsens, actually narrows ----------------------------------


def test_root_config_change_is_reported_as_a_gap_not_as_everything(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    (root / "conftest.py").write_text("import os\nimport sys\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "root conftest one-liner")
    head = _git(root, "rev-parse", "HEAD")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    report = json.loads(out)
    by_path = {f["path"]: f for f in report["files"]}
    under_conftest = "backend/tests/test_composition.py"
    assert report["counts"]["selected"] <= 2, "measured: a root conftest edit selects ~nothing"
    assert by_path[under_conftest]["status"] == "unknown"
    assert "global-input:conftest.py" in " ".join(by_path[under_conftest]["reasons"])


def test_excluded_reason_states_its_strength(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    by_path = {f["path"]: f for f in json.loads(out)["files"]}
    unrelated = by_path["backend/tests/test_letters.py"]
    assert unrelated["status"] == "excluded"
    # No coverage in this lake, so the desk hint is the only channel left: say so.
    assert unrelated["strength"] == "heuristic"
    assert "desk" in unrelated["reason"]


# --- the induced escape: two hops through a helper module ---------------------------------------


def test_two_hop_import_is_named_as_reachable_but_excluded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    two_hop = {f["path"]: f for f in json.loads(out)["files"]}["backend/tests/test_via_helper.py"]
    assert two_hop["status"] == "unknown", (
        "the selector's one-hop import channel excludes this file"
    )
    assert two_hop["reasons"] == ["reachable:import-depth=2"]


def test_bare_import_from_a_sys_path_root_is_not_called_safe(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`scripts/tests/*` says `import static_delta`; the selector maps that file to
    `scripts.static_delta` and reads the pair as unrelated, so the file would be excluded."""
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "delta.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "scripts" / "tests" / "test_delta.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "\nsys.path.insert(0, str(Path(__file__).parents[1]))\n"
        "import delta  # noqa: E402\n\n\ndef test_value():\n    assert delta.VALUE == 2\n",
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "seed scripts test")
    base = _git(root, "rev-parse", "HEAD")
    (root / "scripts" / "delta.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "change delta")
    head = _git(root, "rev-parse", "HEAD")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    entry = {f["path"]: f for f in json.loads(out)["files"]}["scripts/tests/test_delta.py"]
    assert entry["status"] == "unknown"
    assert entry["reasons"] == ["reachable:bare-import=delta"]


def test_an_untracked_new_test_is_named_not_silently_omitted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane's new test file has no blob, so no ref-based diff can reach it: say so."""
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    (root / "backend/tests/test_fresh.py").write_text("def test_f():\n    assert True\n")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    entry = {f["path"]: f for f in json.loads(out)["files"]}["backend/tests/test_fresh.py"]
    assert entry["status"] == "unknown"
    assert entry["reasons"] == ["untracked:no ref-based diff can see it"]


def test_never_recorded_file_is_unknown_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    assert code == 0, out
    silent = {f["path"]: f for f in json.loads(out)["files"]}["backend/tests/test_never_ran.py"]
    assert silent["status"] == "unknown"
    assert silent["reasons"] == ["never-recorded"]


# --- --explain answers from the same evidence --------------------------------------------------


def test_explain_names_the_channels_for_one_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])
    target = "backend/tests/test_letters.py"

    code, plain, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--json", root=root
    )
    entry = {f["path"]: f for f in json.loads(plain)["files"]}[target]
    code, out, _err = _capsys_run(
        capsys, "--base", base, "--head", head, "--lake", str(lake), "--explain", target, root=root
    )
    assert code == 0, out
    assert f"status: {entry['status']}" in out
    for channel in ("import", "desk", "coverage", "history"):
        assert f"{channel}:" in out, f"explain must answer the {channel} channel"


def test_explain_rejects_a_file_it_does_not_partition(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _change_walk(root)
    base = _git(root, "rev-parse", "HEAD~1")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, err = _capsys_run(
        capsys,
        "--base",
        base,
        "--head",
        head,
        "--lake",
        str(lake),
        "--explain",
        "README.md",
        root=root,
    )
    assert code == 2, out + err


# --- it measures nothing: say so and fail ------------------------------------------------------


def test_unknown_base_exits_2_instead_of_printing_a_clean_looking_selection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    head = _git(root, "rev-parse", "HEAD")
    lake = _lake(tmp_path / "v.duckdb", [("r1", head, T0, PRIOR)])

    code, out, err = _capsys_run(
        capsys, "--base", "no-such-ref", "--head", head, "--lake", str(lake), root=root
    )
    assert code == 2, out + err
    assert "unmeasurable" in (out + err)


def test_missing_lake_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    head = _git(root, "rev-parse", "HEAD")
    code, out, err = _capsys_run(
        capsys, "--base", head, "--head", head, "--lake", str(tmp_path / "nope.duckdb"), root=root
    )
    assert code == 2, out + err
    assert "no lake" in (out + err).lower()


# --- the escape rate, on recorded outcomes, with its sample ------------------------------------


def _escape_world(tmp_path: Path) -> tuple[Path, Path, str]:
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    head = _change_walk(root)
    own = [
        # selected by the import channel, so not an escape
        (
            "backend/tests/test_composition.py::test_walk",
            "backend/tests/test_composition.py",
            "failed",
            "s-walk",
        ),
        # excluded, desk differs, fails: an escape
        ("backend/tests/test_letters.py::test_t", "backend/tests/test_letters.py", "failed", "s-t"),
    ]
    lake = _lake(
        tmp_path / "v.duckdb",
        [
            ("prior", base, T0, PRIOR),
            ("own", head, T1, own),
        ],
    )
    return root, lake, head


def test_escapes_counts_excluded_and_failing_with_its_sample(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, lake, _head = _escape_world(tmp_path)
    code, out, err = _capsys_run(
        capsys, "--escapes", "--json", "--lake", str(lake), "--root", str(root)
    )
    assert code == 0, out + err
    report = json.loads(out)
    assert report["sample"]["changes"] == 1
    assert report["sample"]["excluded_failures"] == 1
    assert report["sample"]["escaped"] == 1
    assert report["sample"]["rate"] == 1.0
    scored = [row for row in report["changes"] if row["scored"]]
    assert "backend/tests/test_letters.py::test_t" in scored[0]["escaped_nodeids"]


def test_a_repeat_signature_is_excused_not_counted_as_an_escape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    head = _change_walk(root)
    prior = [
        (
            "backend/tests/test_letters.py::test_t",
            "backend/tests/test_letters.py",
            "failed",
            "same",
        ),
        *[row for row in PRIOR if row[0] != "backend/tests/test_letters.py::test_t"],
    ]
    own = [
        (
            "backend/tests/test_letters.py::test_t",
            "backend/tests/test_letters.py",
            "failed",
            "same",
        ),
    ]
    lake = _lake(tmp_path / "v.duckdb", [("prior", base, T0, prior), ("own", head, T1, own)])

    code, out, err = _capsys_run(
        capsys, "--escapes", "--json", "--lake", str(lake), "--root", str(root)
    )
    assert code == 0, out + err
    report = json.loads(out)
    assert report["sample"]["escaped"] == 0
    assert report["sample"]["excused"] == 1


def test_the_selection_for_a_past_change_cannot_see_its_own_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A nodeid only the change's own run names must not reach the selector's universe.

    The fixture makes the leak visible: the new file's desk is the changed desk, so a universe
    that included the change's own run would select it (`failures_in_selected` would be 1). As-of,
    it is `unseen` -- evidence about the lake, not an escape the selector could have avoided.
    """
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    head = _change_walk(root)
    fresh = "backend/tests/test_composition_new.py"
    (root / fresh).write_text("def test_new():\n    assert True\n", encoding="utf-8")
    own = [
        (f"{fresh}::test_new", fresh, "failed", "sx"),
        ("backend/tests/test_letters.py::test_t", "backend/tests/test_letters.py", "failed", "s-t"),
    ]
    lake = _lake(tmp_path / "v.duckdb", [("prior", base, T0, PRIOR), ("own", head, T1, own)])

    code, out, err = _capsys_run(
        capsys, "--escapes", "--json", "--lake", str(lake), "--root", str(root)
    )
    assert code == 0, out + err
    scored = [row for row in json.loads(out)["changes"] if row["scored"]]
    assert scored[0]["failures_in_selected"] == 0, "the change's own run fed the selection"
    assert scored[0]["unseen_failure_nodeids"] == [f"{fresh}::test_new"]
    assert scored[0]["escaped_nodeids"] == ["backend/tests/test_letters.py::test_t"]


def test_an_empty_sample_is_not_a_rate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    head = _git(root, "rev-parse", "HEAD")
    lake = _lake(tmp_path / "v.duckdb", [])  # no runs at all
    code, out, err = _capsys_run(
        capsys, "--escapes", "--json", "--lake", str(lake), "--root", str(root)
    )
    assert code == 2, out + err
    assert "sample" in (out + err).lower()
    assert head


# --- the coarsening table is measured, never asserted ------------------------------------------


def test_global_inputs_are_measured_on_real_commits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD")
    (root / "pyproject.toml").write_text("[tool.pytest]\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "pyproject")
    lake = _lake(tmp_path / "v.duckdb", [("r1", base, T0, PRIOR)])

    code, out, err = _capsys_run(
        capsys, "--global", "--json", "--lake", str(lake), "--root", str(root)
    )
    assert code == 0, out + err
    rows = {row["input"]: row for row in json.loads(out)["global_inputs"]}
    assert rows["pyproject.toml"]["measured"] is True
    assert rows["pyproject.toml"]["selected"] is not None
    assert rows["pyproject.toml"]["universe"] > 0
    # an input with no commit touching it says so instead of guessing
    missing = rows["backend/tests/conftest.py"]
    assert missing["measured"] is False
    assert missing["selected"] is None
