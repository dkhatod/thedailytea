"""`make view`: one read verb, two views byte-identical to the pages they stand in for.

The verb's contract is byte-identity while a page exists (`docs/projection-layer-design.md` §5):
the census brief is `explain`'s brief, the census `--full` is `explain --map`, the walls page is
`tip-audit`'s page. A view that drifts by one byte has quietly changed a page a parser reads, so
each test compares the *printed bytes* of the two commands and pins the recorded baseline
(`evidence/projection/census.json`), and a temp edit to the output reds here instead of in a lane
that pasted an old count.

The refusals are the other half: an unknown view and an empty store exit 2 with the absence named,
never an empty table with exit 0.
"""

from __future__ import annotations

import json
import os
import re
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple, cast

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
for _path in (str(SCRIPTS), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import escapes  # noqa: E402  # pyrefly: ignore[missing-import]
import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_brief  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import view  # noqa: E402  # pyrefly: ignore[missing-import]
from git_fixtures import head_tree  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

CENSUS = ROOT / "evidence" / "projection" / "census.json"


def _baselines() -> dict[str, Any]:
    """The recorded page bytes, loaded the way `test_projection_census.py` loads them."""
    loaded = json.loads(CENSUS.read_text(encoding="utf-8"))
    return cast(dict[str, Any], loaded["byte_baselines"])


_READ_ENV = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}


def _run(script: str, *args: str, cwd: Path = ROOT, env: dict[str, str] | None = None) -> proc.Ran:
    """One real command, so the bytes compared are the bytes a lane's `make view` prints."""
    return proc.run([sys.executable, script, *args], cwd=cwd, env=env, timeout=180)


_RECORDER = """
import atexit, json, os, runpy, sys
out = os.environ["TD_VIEW_IMPORT_PROBE"]
def dump():
    names = sorted({name.partition(".")[0] for name in sys.modules})
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(names, fh)
atexit.register(dump)
script = sys.argv[1]
sys.path[0] = os.path.dirname(os.path.abspath(script))
sys.argv = [script, *sys.argv[2:]]
runpy.run_path(script, run_name="__main__")
"""


def _recorded_run(
    probe: Path, script: str, *args: str, cwd: Path = ROOT
) -> tuple[proc.Ran, list[str]]:
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    env["TD_VIEW_IMPORT_PROBE"] = str(probe)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    ran = proc.run(
        [sys.executable, "-B", "-c", _RECORDER, script, *args], cwd=cwd, env=env, timeout=180
    )
    assert probe.is_file(), (ran.code, ran.stdout, ran.stderr, "the import recorder wrote no names")
    return ran, cast(list[str], json.loads(probe.read_text(encoding="utf-8")))


def _clean_tip_audit_page(stdout: str) -> bool:
    """True for the clean-tree, fresh-certificate reading the recorded `tip-audit` baseline pins."""
    head = stdout.splitlines()[0] if stdout else ""
    return bool(
        head.startswith("tip-audit: ")
        and "· 0 red · 0 of 4 wall(s) STALE · staleness checked ·" in head
        and head.endswith("· tree clean")
    )


class CensusBrief(NamedTuple):
    """Real `view census` (recorded, with its imports) and `explain`'s brief."""

    got: proc.Ran
    loaded: list[str]
    want: proc.Ran


class CensusFull(NamedTuple):
    """Real `view census --full` and `explain --map`."""

    got: proc.Ran
    want: proc.Ran


class CleanWalls(NamedTuple):
    """Real `view walls` (recorded), `tip_audit`, and `view walls --json` on one unchanged tree."""

    page: proc.Ran
    loaded: list[str]
    tip: proc.Ran
    rows: proc.Ran


@pytest.fixture(scope="module")
def census_brief(tmp_path_factory: pytest.TempPathFactory) -> CensusBrief:
    probe = tmp_path_factory.mktemp("view-census") / "census.json"
    got, loaded = _recorded_run(probe, "scripts/view.py", "census")
    return CensusBrief(got, loaded, _run("scripts/explain.py"))


@pytest.fixture(scope="module")
def census_full() -> CensusFull:
    return CensusFull(
        _run("scripts/view.py", "census", "--full"), _run("scripts/explain.py", "--map")
    )


@pytest.fixture(scope="module")
def clean_walls(tmp_path_factory: pytest.TempPathFactory) -> CleanWalls:
    probe = tmp_path_factory.mktemp("view-walls") / "walls.json"
    with ThreadPoolExecutor(max_workers=3) as pool:
        page_job = pool.submit(_recorded_run, probe, "scripts/view.py", "walls")
        tip_job = pool.submit(_run, "scripts/tip_audit.py", env=_READ_ENV)
        rows_job = pool.submit(_run, "scripts/view.py", "walls", "--json", env=_READ_ENV)
        page, loaded = page_job.result()
        tip, rows = tip_job.result(), rows_job.result()
    return CleanWalls(page, loaded, tip, rows)


# --- the census view: explain's brief and map, byte for byte --------------------------------


def test_census_brief_is_explain_brief_byte_for_byte(census_brief: CensusBrief) -> None:
    """`make view ARGS=census` is `make explain`'s default page, down to the last byte."""
    got, want = census_brief.got, census_brief.want
    assert got.code == want.code == 0, (got.stderr, want.stderr)
    assert got.stdout == want.stdout


def test_census_full_is_explain_map_byte_for_byte(census_full: CensusFull) -> None:
    """`make view ARGS="census --full"` is `make explain ARGS=--map`, byte for byte."""
    got, want = census_full.got, census_full.want
    assert got.code == want.code == 0, (got.stderr, want.stderr)
    assert got.stdout == want.stdout


def test_census_cli_does_not_load_walls_or_failures_owners(census_brief: CensusBrief) -> None:
    ran, loaded = census_brief.got, census_brief.loaded
    assert ran.code == 0, ran.stderr
    assert ran.stdout != ""
    assert ran.stderr == ""
    assert "explain" in loaded
    assert "tip_audit" not in loaded
    assert "escapes" not in loaded


def test_map_and_brief_spellings_are_accepted_aliases(
    census_brief: CensusBrief, census_full: CensusFull
) -> None:
    """`--map` is `--full`'s alias and `--brief` is the default's no-op spelling (design §5)."""
    brief, full = census_brief.want, census_full.want
    assert _run("scripts/view.py", "census", "--brief").stdout == brief.stdout
    assert _run("scripts/view.py", "census", "--map").stdout == full.stdout


def test_census_bytes_equal_the_recorded_baselines(
    census_brief: CensusBrief, census_full: CensusFull
) -> None:
    """The brief and the map are pinned to `evidence/projection/census.json`, re-derived live."""
    base = _baselines()
    brief = census_brief.got.stdout.encode("utf-8")
    full = census_full.got.stdout.encode("utf-8")
    row = view.BY_NAME["census"]
    assert len(brief) == base["explain brief"], "census brief drifted from the census baseline"
    assert len(full) == base["explain map"] == row.full_budget_bytes, (
        "census --full drifted from the census baseline / its own full_budget_bytes"
    )
    assert len(brief) <= view.BRIEF_BUDGET_BYTES, "brief over the 512 B budget"


def test_a_drifted_page_reds_the_byte_comparison(monkeypatch: pytest.MonkeyPatch) -> None:
    """The red-before proof: a one-space edit to the brief's output is caught by the pins."""
    base = _baselines()
    _code, census = explain.render_census()
    drifted = explain_brief.render_brief(census) + " "
    monkeypatch.setattr(explain_brief, "render_brief", lambda _c: drifted)
    got = view._census_brief()
    assert len(got.text.encode("utf-8")) != base["explain brief"], (
        "a drifted brief must not equal the recorded baseline"
    )


# --- the walls view: tip-audit's page, byte for byte ------------------------------------------


def test_walls_page_is_tip_audit_page_byte_for_byte(clean_walls: CleanWalls) -> None:
    """`make view ARGS=walls` is `make tip-audit`'s page and exit code, whatever the tree state."""
    got, loaded, want = clean_walls.page, clean_walls.loaded, clean_walls.tip
    assert "tip_audit" in loaded
    assert got.stdout == want.stdout
    assert got.code == want.code


def test_walls_clean_page_equals_the_recorded_baseline(clean_walls: CleanWalls) -> None:
    """Clean tree with fresh certificates: the pinned 413 B and the derived check count."""
    base = _baselines()
    got = clean_walls.page
    checks = int(base["tip-audit checks"])
    # The page's denominator is the recorded clean-tree count plus one `sha` red per wall whose
    # certificate is not ok (`certs`), so the pin is checked on *any* tree, a lane's dirty one
    # included. It used to be checked only where the page reads `tree clean` -- and 8 catalogue
    # rows merged under it then moved the denominator from 70 to 78 unseen until the clean-tree CI
    # job read the page.
    found = re.search(
        r"tip-audit: (\d+)/(\d+) check\(s\) pass · \d+ red · (\d+) of \d+ wall\(s\) STALE"
        r"(?: · (\d+) hand-signed \(no verdict\))?",
        got.stdout,
    )
    assert found, f"the walls page has no verdict line: {got.stdout.splitlines()[:1]}"
    total, stale, hand = int(found.group(2)), int(found.group(3)), int(found.group(4) or 0)
    assert total == checks + stale + hand, (
        f"the walls page runs {total} checks; the recorded pin is {checks} plus {stale} STALE and"
        f" {hand} hand-signed wall(s): re-derive it from the checks with"
        f" `uv run python scripts/rederive.py` (census.py derives `tip-audit checks`)"
    )
    if not _clean_tip_audit_page(got.stdout):
        pytest.skip("tree is dirty or a wall certificate is stale: the baseline is the clean read")
    assert f"tip-audit: {checks}/{checks} check(s) pass" in got.stdout
    size = len(got.stdout.encode("utf-8"))
    assert size == base["tip-audit"] == view.BY_NAME["walls"].full_budget_bytes
    assert size <= view.BRIEF_BUDGET_BYTES, "walls brief over the 512 B budget"


# --- rows as data -----------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(view.BY_NAME))
def test_json_is_valid_jsonl_one_object_per_row(name: str, request: pytest.FixtureRequest) -> None:
    """`--json` prints the rows as data: one parseable object per line, stable keys."""
    # Only `walls` stands in for tip-audit and carries its exit code; `census` and `failures`
    # exit 0 when they can read their rows, whatever reds the audit itself reports (a stale
    # receipt must not make this row test un-greenable, or `land-suite` could never write one).
    if name == "walls":
        clean = cast(CleanWalls, request.getfixturevalue("clean_walls"))
        ran, want = clean.rows, clean.tip.code
    else:
        ran, want = _run("scripts/view.py", name, "--json"), 0
    assert ran.code == want, ran.stderr
    lines = ran.stdout.splitlines()
    assert lines, f"view {name} --json printed no rows"
    rows = [json.loads(line) for line in lines]
    assert all(isinstance(row, dict) for row in rows)
    expected = {
        "census": {"kind", "id"},
        "walls": {"wall", "number", "sha", "state"},
        "failures": {"kind", "id", "escape", "existed", "guard", "gap"},
        "claims": {"kind", "id", "lane", "confidence", "verdict", "resolved"},
    }[name]
    for row in rows:
        assert expected <= set(row), f"view {name} --json row lost {expected - set(row)}"
    assert len(rows) == len(view.BY_NAME[name].query())
    assert len(rows) == len({json.dumps(row, sort_keys=True) for row in rows}), "duplicate rows"


def test_census_rows_are_the_whole_explain_catalogue() -> None:
    """Every gate, alias and declared non-gate is one row; nothing is silently dropped."""
    rows = view.BY_NAME["census"].query()
    kinds = {str(row["kind"]) for row in rows}
    assert kinds == {"gate", "alias", "non-gate"}
    assert len(rows) == (
        len(explain_gates.GATES) + len(explain_targets.ALIASES) + len(explain_targets.NON_GATES)
    )


def test_walls_rows_are_the_four_walls(clean_walls: CleanWalls) -> None:
    rows = [json.loads(line) for line in clean_walls.rows.stdout.splitlines()]
    assert len(rows) == 4
    assert {str(row["wall"]) for row in rows} == {
        "sabotage",
        "parameter-proofs",
        "scenarios",
        "parity",
    }


def test_walls_json_reads_once_and_keeps_verdict_with_printed_rows(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    red = tip_audit.Audit()
    red.red("reachability", "walls-probe", "red check with every wall row ok")
    red.walls = [("sabotage", "guards that bit", "111111111", "ok", "green")]
    red.staleness_checked = True
    green = tip_audit.Audit()
    green.walls = [("sabotage", "guards that bit", "222222222", "ok", "green")]
    green.staleness_checked = True
    calls: list[int] = []
    queue = [red, green, green, green]

    def next_audit() -> tip_audit.Audit:
        calls.append(1)
        return queue.pop(0)

    monkeypatch.setattr(view, "_audit", next_audit)
    assert view.main(["walls", "--json"]) == 1
    first = capsys.readouterr()
    assert len(calls) == 1
    assert [json.loads(line) for line in first.out.splitlines()] == [
        {
            "wall": "sabotage",
            "number": "guards that bit",
            "sha": "111111111",
            "state": "ok",
            "read": "green",
        }
    ]
    calls.clear()
    queue[:] = [green, red]
    assert view.main(["walls", "--json"]) == 0
    second = capsys.readouterr()
    assert len(calls) == 1
    assert [json.loads(line) for line in second.out.splitlines()] == [
        {
            "wall": "sabotage",
            "number": "guards that bit",
            "sha": "222222222",
            "state": "ok",
            "read": "green",
        }
    ]
    assert first.err == second.err == ""


def test_walls_json_unchecked_staleness_reads_once_and_stays_red(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    audit = tip_audit.Audit()
    audit.walls = [("sabotage", "guards that bit", "333333333", "ok", "green")]
    calls: list[int] = []
    monkeypatch.setattr(view, "_audit", lambda: calls.append(1) or audit)
    assert view.main(["walls", "--json"]) == 1
    out = capsys.readouterr()
    assert len(calls) == 1
    assert len(out.out.splitlines()) == 1
    assert out.err == ""


def test_walls_json_empty_rows_refuse_with_named_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    audit = tip_audit.Audit()
    audit.staleness_checked = True
    calls: list[int] = []
    monkeypatch.setattr(view, "_audit", lambda: calls.append(1) or audit)
    assert view.main(["walls", "--json"]) == 2
    out = capsys.readouterr()
    assert len(calls) == 1
    assert out.out == ""
    assert "walls has no rows to print" in out.err


# --- refusals: exit 2, absence named ----------------------------------------------------------


def test_unknown_view_refuses_with_exit_2(capsys: pytest.CaptureFixture[str]) -> None:
    code = view.main(["no-such-view"])
    out = capsys.readouterr()
    assert code == 2
    assert out.out == "", "a refusal must not print a page"
    assert "no-such-view" in out.err and "census" in out.err


def test_no_view_and_conflicting_flags_refuse_with_exit_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert view.main([]) == 2
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped:
        view.main(["census", "--full", "--json"])
    assert stopped.value.code == 2


def test_empty_store_refuses_rather_than_answering_empty(tmp_path: Path, capsys) -> None:
    """A missing store is a refusal (exit 2), not a clean-looking empty brief."""
    code = view.main(["census"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert "missing" in out.err and "Makefile" in out.err

    for rel in view.BY_NAME["census"].reads:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    code = view.main(["census"], root=tmp_path)
    out = capsys.readouterr()
    assert code == 2 and out.out == ""
    assert "empty" in out.err and "nothing to read" in out.err


@pytest.mark.parametrize("name", sorted(view.BY_NAME))
@pytest.mark.parametrize(
    "mode,flags", [("brief", ()), ("full", ("--full",)), ("json", ("--json",)), ("map", ("--map",))]
)
def test_every_mode_carries_the_tools_exit_code(
    name: str,
    mode: str,
    flags: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A red tool reds the view in every mode: brief, full, json and the map alias alike."""
    if name == "census":
        monkeypatch.setattr(explain, "render_census", lambda *a, **k: (3, "drifted"))
        expected = 3
    elif name == "failures":
        empty = escapes.Answer(
            root=view.ROOT, sha="", dirty=False, since="", until="", days=0, defects=[]
        )
        monkeypatch.setattr(escapes, "read", lambda *a, **k: empty)
        expected = 2
    elif name == "claims":
        monkeypatch.setattr(
            view, "_claims_tool", lambda *a, **k: (2, "claims: resolved 0/0 — UNKNOWN\n")
        )
        expected = 2
    else:
        audit = tip_audit.Audit()
        audit.red("anchors", "probe", f"red store probe ({mode})")
        audit.walls.append(("sabotage", "60", "0" * 12, "red", f"red probe ({mode})"))
        audit.staleness_checked = True
        monkeypatch.setattr(view, "_audit", lambda: audit)
        expected = 1
    assert view.main([name, *flags]) == expected, f"{name} {mode} dropped the tool's exit code"
    out = capsys.readouterr().out
    assert out != "" or (name in ("failures", "claims") and mode == "json"), (
        "a red answer still prints its page or rows"
    )


_CORRUPT_PROBE = """
import contextlib, io, json, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "scripts"))
import tip_audit
seen = {}
real = tip_audit.run_checks
def spy(root=None):
    audit = real() if root is None else real(root)
    seen["audit"] = audit
    return audit
tip_audit.run_checks = spy
buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    code = tip_audit.main([])
audit = seen["audit"]
rows = "".join(
    json.dumps({"wall": w, "number": n, "sha": s, "state": st, "read": r}, sort_keys=True)
    + chr(10)
    for w, n, s, st, r in audit.walls
)
with open(os.environ["TD_VIEW_CORRUPT_PROBE"], "w", encoding="utf-8") as fh:
    json.dump({"code": code, "rows": rows}, fh)
"""


def test_a_real_corrupt_certificate_gives_the_walls_view_tip_audits_own_exit_code(
    tmp_path: Path,
) -> None:
    """No mocks: a red store on disk reds `view walls` with the code `tip_audit.py` itself exits."""
    with head_tree(tmp_path) as tree:
        stamps = tree / "scripts" / "tip_stamps.json"
        stamps.write_text('{"wall": "not a certificate"}', encoding="utf-8")
        probe_path = tmp_path / "probe.json"
        env = {**_READ_ENV, "TD_VIEW_CORRUPT_PROBE": str(probe_path)}
        modes = {
            "brief": (),
            "full": ("--full",),
            "json": ("--json",),
            "map": ("--map",),
        }
        jobs: dict[str, list[str]] = {
            "tip_audit": [sys.executable, "-c", _CORRUPT_PROBE],
            **{
                mode: [sys.executable, "scripts/view.py", "walls", *flags]
                for mode, flags in modes.items()
            },
        }
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            pending: dict[str, Future[proc.Ran]] = {
                name: pool.submit(proc.run, argv, cwd=tree, env=env, timeout=180)
                for name, argv in jobs.items()
            }
            runs = {name: future.result() for name, future in pending.items()}
        probe = json.loads(probe_path.read_text(encoding="utf-8"))
        want = probe["code"]
        got = {mode: runs[mode].code for mode in modes}
        printed = runs["json"]
    assert want != 0, "a corrupt certificate must red tip_audit, or this parity proves nothing"
    assert set(got.values()) == {want}, f"view dropped tip_audit's exit {want}: {got}"
    assert runs["tip_audit"].code == 0, runs["tip_audit"].stderr
    assert printed.code == want
    assert printed.stdout == probe["rows"]


def test_an_empty_row_set_refuses_in_json_too(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """A query that answers no rows still refuses instead of printing an empty JSONL page."""
    row = view.BY_NAME["census"]
    empty = view.View(
        name=row.name,
        reads=row.reads,
        query=lambda _root: (),
        verdict=row.verdict,
        brief=row.brief,
        full=row.full,
        full_budget_bytes=row.full_budget_bytes,
    )
    monkeypatch.setitem(view.BY_NAME, "census", empty)
    assert view.main(["census", "--json"]) == 2
    assert capsys.readouterr().out == ""


# --- the table is data ------------------------------------------------------------------------


def test_views_table_declares_every_field_a_row_needs() -> None:
    names = [row.name for row in view.VIEWS]
    assert len(names) == len(set(names)), "a view name is declared twice"
    for row in view.VIEWS:
        assert row.reads, f"view {row.name} names no store"
        assert row.full_budget_bytes > 0
        assert (
            callable(row.query)
            and callable(row.verdict)
            and callable(row.brief)
            and callable(row.full)
        )
    assert set(view.BY_NAME) == set(names)
