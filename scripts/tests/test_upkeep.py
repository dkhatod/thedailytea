"""`make upkeep` ranks maintainability from measured inputs and prints the arithmetic.

Every test here names the accident it prevents:

- **no git history** — the tool must refuse (exit 2, one line) instead of printing zeros, because
  churn, owners and the forecast are all git facts and a ranking without them is a horoscope;
- **the formula** — a row's `risk` must equal the product it prints, recomputed here by hand, or the
  page is a number with no owner;
- **the forecast** — fewer than three commits, or a file that shrinks, must say `no trend`; the
  accident is a slope invented from one datapoint, read as a deadline;
- **test contact** — fresh/stale/none/unknown are decided by `test_coverage` x `run_blobs` blobs in
  a real lake, never by a filename; `unknown` must never be counted as `none`, because that is how
  a module with no coverage data becomes an "orphan" somebody deletes;
- **orphans** — a proposal with its last-touch date, and nothing deleted;
- **`--json`** — parses with nothing but `json`, and its rows re-multiply to the printed risk.

Fixtures are real git repositories in `tmp_path` (`scripts/` is a size scope, so an 80-line module
there is measured); the lake is a scratch `VISIBILITY_HOME`, so the shared lake is never read
into a test's answer or written by one.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # `harness.core.proc`

import upkeep  # pyrefly: ignore[missing-import]
from harness.core import proc  # pyrefly: ignore[missing-import]

DAY = 86400


def _git(root: Path, *args: str, when: int | None = None, author: str = "A Dev") -> None:
    env = {
        "GIT_AUTHOR_NAME": author,
        "GIT_COMMITTER_NAME": author,
        "GIT_AUTHOR_EMAIL": "dev@example.test",
        "GIT_COMMITTER_EMAIL": "dev@example.test",
    }
    if when is not None:
        stamp = f"{when} +0000"
        env["GIT_AUTHOR_DATE"] = stamp
        env["GIT_COMMITTER_DATE"] = stamp
    ran = proc.run(["git", *args], cwd=root, env={**os.environ, **env})
    assert ran.ok, f"git {args[0]} failed in the fixture: {ran.stderr}"


def module(lines: int) -> str:
    return "\n".join(f"CONST_{index} = {index}" for index in range(lines)) + "\n"


def repo(tmp_path: Path, files: dict[str, str], commits: int = 0, now: int | None = None) -> Path:
    """A real repository with `commits` commits inside the window, each rewriting the files."""
    now = int(time.time()) if now is None else now
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "scripts").mkdir()
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "seed", when=now - commits * 5 * DAY)
    for step in range(commits):
        for rel in files:
            path = root / rel
            path.write_text(path.read_text() + f"\nMORE_{step} = {step}\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", f"edit {step}", when=now - (commits - step) * 5 * DAY)
    return root


def no_graph(monkeypatch: pytest.MonkeyPatch, counts: dict[str, int] | None = None) -> None:
    """The concept index, as a fixture: `counts` is importer count per path (0 if absent)."""
    monkeypatch.setattr(upkeep, "fan_in", lambda root: (counts or {}, "test graph"))


def no_lake(
    monkeypatch: pytest.MonkeyPatch, status: dict[str, tuple[str, int]] | None = None
) -> None:
    monkeypatch.setattr(
        upkeep,
        "lake_contact",
        lambda root, paths: (
            {path: (status or {}).get(path, ("unknown", 0)) for path in paths},
            {"lake": None, "blob_rows": 0, "coverage_runs": 0, "status": upkeep.CONTACT_UNKNOWN},
        ),
    )


# --- it refuses rather than ranking on nothing ------------------------------------------------


def test_no_git_history_refuses_with_exit_2_and_one_line(tmp_path, capsys):
    root = tmp_path / "bare"
    root.mkdir()
    _git(root, "init", "-q")
    assert upkeep.main(["--root", str(root)]) == 2
    err = capsys.readouterr().err
    assert "no git history" in err
    assert err.count("\n") == 1, "a refusal is one line, not a traceback"


def test_a_directory_that_is_not_a_repository_also_refuses(tmp_path, capsys):
    root = tmp_path / "plain"
    root.mkdir()
    assert upkeep.main(["--root", str(root)]) == 2
    assert "no git history" in capsys.readouterr().err


# --- the formula is the page ---------------------------------------------------------------


def test_risk_is_the_product_the_page_prints(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/hot.py": module(60)}, commits=4)
    no_graph(monkeypatch, {"scripts/hot.py": 3})
    no_lake(monkeypatch, {"scripts/hot.py": ("fresh", 2)})
    page = upkeep.build(root, "90 days ago")
    row = next(one for one in page["rows"] if one["path"] == "scripts/hot.py")
    assert row["churn"] == 5, "one seed commit plus four edits"
    hand = (5 / 10) * (row["lines"] / 700) * (1 + 3 / 10) * 0.5
    assert row["risk"] == pytest.approx(round(min(1.0, hand), 4))
    assert row["contact"] == "fresh" and row["tests"] == 2
    assert page["formula"] == upkeep.FORMULA and "churn/10" in upkeep.FORMULA


def test_an_untested_module_costs_twice_a_tested_one(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/a.py": module(60), "scripts/b.py": module(60)}, commits=4)
    no_graph(monkeypatch, {"scripts/a.py": 0, "scripts/b.py": 0})
    no_lake(monkeypatch, {"scripts/a.py": ("fresh", 1), "scripts/b.py": ("none", 0)})
    rows = {row["path"]: row for row in upkeep.build(root, "90 days ago")["rows"]}
    assert rows["scripts/b.py"]["risk"] == pytest.approx(2 * rows["scripts/a.py"]["risk"])


# --- the forecast is a slope or nothing ----------------------------------------------------


def test_two_commits_print_no_trend_not_a_slope(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/thin.py": module(60)}, commits=1)
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    row = next(
        one for one in upkeep.build(root, "90 days ago")["rows"] if one["path"] == "scripts/thin.py"
    )
    assert row["churn"] == 2
    assert row["forecast"]["kind"] == "no trend"
    assert "need 3" in row["forecast"]["why"]
    assert row["forecast"]["weeks"] is None


def test_four_growing_commits_give_a_weeks_number(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/fat.py": module(60)}, commits=4)
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    row = next(
        one for one in upkeep.build(root, "90 days ago")["rows"] if one["path"] == "scripts/fat.py"
    )
    forecast = row["forecast"]
    assert forecast["kind"] == "budget"
    # Everything in the file arrived inside the window (the seed plus four appends), so the net
    # lines per commit is the file's size over its commits - the pace a forecast counts down at.
    assert forecast["net_per_commit"] == pytest.approx(row["lines"] / row["churn"], rel=0.02)
    per_week = forecast["net_per_commit"] * (row["churn"] / (row["window_days"] / 7))
    assert forecast["weeks"] == pytest.approx((700 - row["lines"]) / per_week, rel=0.02)


def test_a_shrinking_file_has_no_trend(tmp_path, monkeypatch):
    root = tmp_path / "shrink"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "scripts").mkdir()
    path = root / "scripts" / "shrink.py"
    now = int(time.time())
    path.write_text(module(120))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "seed", when=now - 45 * DAY)
    for step in range(3):
        path.write_text(module(120 - 10 * (step + 1)))
        _git(root, "commit", "-q", "-am", f"cut {step}", when=now - (20 - 5 * step) * DAY)
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    row = next(
        one
        for one in upkeep.build(root, "30 days ago")["rows"]
        if one["path"] == "scripts/shrink.py"
    )
    assert row["churn"] == 3, "the seed is outside this window by construction"
    assert row["forecast"]["kind"] == "no trend"
    assert "shrinking" in row["forecast"]["why"]


def test_an_afternoon_of_commits_is_a_burst_not_a_rate(tmp_path, monkeypatch):
    """Four commits in one day would extrapolate to a quarter; the page says `no trend` instead."""
    root = tmp_path / "burst"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "scripts").mkdir()
    path = root / "scripts" / "burst.py"
    now = int(time.time())
    path.write_text(module(60))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "seed", when=now - 3600 * 4)
    for step in range(3):
        path.write_text(path.read_text() + f"BURST_{step} = {step}\n")
        _git(root, "commit", "-q", "-am", f"burst {step}", when=now - 3600 * (3 - step))
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    row = next(
        one
        for one in upkeep.build(root, "90 days ago")["rows"]
        if one["path"] == "scripts/burst.py"
    )
    assert row["churn"] == 4
    assert row["forecast"]["kind"] == "no trend"
    assert "burst is not a rate" in row["forecast"]["why"]


def test_a_one_day_window_cannot_inherit_a_90_day_rate(tmp_path, monkeypatch):
    """`--since 1 day` sees almost nothing, so the page must say so instead of a stale pace."""
    root = repo(tmp_path, {"scripts/fat.py": module(60)}, commits=4)
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    row = next(
        one for one in upkeep.build(root, "1 day ago")["rows"] if one["path"] == "scripts/fat.py"
    )
    assert row["churn"] == 0
    assert row["forecast"]["kind"] == "no trend"


# --- test contact is the lake, never a filename --------------------------------------------


@pytest.fixture()
def scratch_lake(tmp_path, monkeypatch):
    """A private lake, written through a short-lived connection (duckdb is single-writer)."""
    runs = tmp_path / "runs"
    runs.mkdir()
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    sys.path.insert(0, str(Path(upkeep.__file__).resolve().parents[1] / "harness" / "bin"))
    from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

    def write(sql: str, params: list | None = None) -> None:
        conn = lake.connect()
        try:
            conn.execute(sql, params or [])
        finally:
            conn.close()

    with lake.connect():  # ensure the schema once; the file must exist before a read-only open
        pass
    return lake, write


def test_contact_is_fresh_stale_none_and_unknown_from_blobs(tmp_path, monkeypatch, scratch_lake):
    _lake, write = scratch_lake
    root = repo(tmp_path, {f"scripts/m{index}.py": module(60) for index in range(4)}, commits=1)
    blobs = upkeep.current_blobs(root)
    write("INSERT INTO coverage_runs (run_id, ok, runner) VALUES ('r1', true, 'pytest')")
    for index, path in enumerate(["scripts/m0.py", "scripts/m1.py"]):
        write(
            "INSERT INTO test_coverage (run_id, nodeid, source_file) VALUES ('r1', ?, ?)",
            [f"t{index}::one", path],
        )
    # m0's recorded blob is today's -> fresh; m1's is an older spelling -> stale; m3 was covered
    # by a run that recorded no blob for it -> unknown, not "untested"; m2 was never covered ->
    # none, measurable because blob-recording runs exist.
    write(
        "INSERT INTO run_blobs (run_id, path, blob) VALUES ('r1', 'scripts/m0.py', ?)",
        [blobs["scripts/m0.py"]],
    )
    write("INSERT INTO run_blobs (run_id, path, blob) VALUES ('r1', 'scripts/m1.py', 'deadbeef')")
    write(
        "INSERT INTO test_coverage (run_id, nodeid, source_file) VALUES ('r1', 't3::one', "
        "'scripts/m3.py')"
    )
    contact, info = upkeep.lake_contact(root, [f"scripts/m{index}.py" for index in range(4)])
    assert info["blob_rows"] == 2
    assert contact["scripts/m0.py"] == ("fresh", 1)
    assert contact["scripts/m1.py"] == ("stale", 0)
    assert contact["scripts/m2.py"] == ("none", 0), "no coverage row and blobs exist: a measurement"
    assert contact["scripts/m3.py"] == ("unknown", 0), "coverage with no blob is not coverage"


def test_a_lake_without_blob_rows_says_unknown_not_untested(tmp_path, monkeypatch, scratch_lake):
    _lake = scratch_lake
    root = repo(tmp_path, {"scripts/m.py": module(60)}, commits=1)
    contact, info = upkeep.lake_contact(root, ["scripts/m.py"])
    assert contact["scripts/m.py"] == ("unknown", 0)
    assert info["status"] == upkeep.CONTACT_UNKNOWN
    assert "no lake run recorded a blob" in upkeep.CONTACT_UNKNOWN


# --- orphans are proposals -----------------------------------------------------------------


def test_an_orphan_needs_all_three_facts_and_carries_its_last_touch(tmp_path, monkeypatch):
    root = repo(
        tmp_path, {"scripts/lonely.py": module(60), "scripts/read.py": module(60)}, commits=1
    )
    no_graph(monkeypatch, {"scripts/lonely.py": 0, "scripts/read.py": 3})
    no_lake(monkeypatch, {"scripts/lonely.py": ("none", 0), "scripts/read.py": ("none", 0)})
    page = upkeep.build(root, "90 days ago")
    assert [one["path"] for one in page["orphans"]] == ["scripts/lonely.py"]
    assert len(page["orphans"][0]["last_touch"]) == 10, "an ISO date, not a commit count"
    assert page["audit_candidates"] == [], "contact was measured here, so no candidate is needed"
    assert "proposals, never deletions" in upkeep.render(page)
    assert not any("delete" in json.dumps(one).lower() for one in page["orphans"])


def test_unknown_contact_makes_a_candidate_not_an_orphan(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/lonely.py": module(60)}, commits=1)
    no_graph(monkeypatch, {"scripts/lonely.py": 0})
    no_lake(monkeypatch)
    page = upkeep.build(root, "90 days ago")
    assert page["orphans"] == []
    assert [one["path"] for one in page["audit_candidates"]] == ["scripts/lonely.py"]
    assert page["counts"]["contact_unknown"] == 1


def test_owned_or_read_files_are_neither(tmp_path, monkeypatch):
    root = tmp_path / "owned"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "scripts").mkdir()
    for rel in ("scripts/owned.py", "scripts/read.py"):
        (root / rel).write_text(module(60))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "seed", when=1_800_000_000 - 30 * DAY)
    for step in range(3):
        (root / "scripts/owned.py").write_text(
            module(60) + "\n".join(f"X_{step}_{i} = {i}" for i in range(5))
        )
        _git(root, "commit", "-q", "-am", f"own {step}", when=1_800_000_000 - (20 - step) * DAY)
    no_graph(monkeypatch, {"scripts/owned.py": 0, "scripts/read.py": 2})
    no_lake(monkeypatch, {"scripts/owned.py": ("none", 0), "scripts/read.py": ("none", 0)})
    page = upkeep.build(root, "90 days ago")
    assert page["orphans"] == [] and page["audit_candidates"] == []


# --- the machine-readable page -------------------------------------------------------------


def test_json_parses_and_every_row_multiplies_to_its_own_risk(tmp_path, monkeypatch, capsys):
    root = repo(tmp_path, {"scripts/a.py": module(80), "scripts/b.py": module(60)}, commits=4)
    no_graph(monkeypatch, {"scripts/a.py": 5, "scripts/b.py": 0})
    no_lake(monkeypatch, {"scripts/a.py": ("fresh", 3)})
    assert upkeep.main(["--root", str(root), "--json"]) == 0
    page = json.loads(capsys.readouterr().out)
    assert page["counts"]["measured"] == 2
    for row in page["rows"]:
        hand = (
            (row["churn"] / 10)
            * row["fill"]
            * (1 + (row["fan_in"] or 0) / 10)
            * (0.5 if row["contact"] == "fresh" else 1.0)
        )
        assert row["raw"] == pytest.approx(hand, abs=1e-4)
        assert row["risk"] == pytest.approx(min(1.0, hand), abs=1e-4)


def test_the_page_prints_the_formula_before_any_score(tmp_path, monkeypatch):
    root = repo(tmp_path, {"scripts/a.py": module(80)}, commits=4)
    no_graph(monkeypatch)
    no_lake(monkeypatch)
    text = upkeep.render(upkeep.build(root, "90 days ago"))
    first = text.splitlines()[0]
    second = text.splitlines()[1]
    assert first.startswith("upkeep:")
    assert second.startswith("formula  ") and "churn/10" in second
    assert "decomposition" in text
