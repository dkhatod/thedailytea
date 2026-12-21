"""What this report is worth is what it refuses to call clean.

Each test below names a lie the report could tell and makes that lie fail: a mean called stable,
a moved symbol called present, an old corpus day called fresh, a blind module called cheap, and
an empty scan called a clean tree. The synthetic trees are the point — a test that only ran the
report over this repository would pass on whatever today's tree happens to contain.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import test_health as th  # noqa: E402  # pyrefly: ignore[missing-import]
import test_value as tv  # noqa: E402  # pyrefly: ignore[missing-import]

TODAY = date(2026, 12, 14)


def tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def scan(tmp_path: Path, files: dict[str, str], **kwargs) -> th.Health:
    root = tree(tmp_path, files)
    return th.measure(
        tests=[root / "tests"],
        today=TODAY,
        app=root / "app",
        openapi=root / "openapi.json",
        **kwargs,
    )


def sample(mean: float) -> str:
    return (
        "import pytest\n"
        "PAIRS = {('a', 'b'): 0.2, ('a', 'c'): 0.9, ('b', 'c'): 0.7, ('b', 'd'): 0.3,"
        " ('c', 'd'): 0.5}\n"
        f"MEAN = {mean}\n\n"
        "def test_pairs():\n"
        "    assert sum(PAIRS.values()) / len(PAIRS) == pytest.approx(MEAN, abs=0.0005)\n"
    )


def test_a_mean_pinned_tighter_than_its_own_sample_is_a_stale_golden(tmp_path: Path) -> None:
    found = scan(tmp_path, {"tests/test_a.py": sample(0.52)}).by("stale-golden")
    assert len(found) == 1, found
    assert found[0].nodeid == "test_a.py::test_pairs"
    assert "n=5" in found[0].detail and "band" in found[0].detail


def test_a_mean_reproducible_to_its_pin_is_left_alone(tmp_path: Path) -> None:
    tight = "D = {('a', 'b'): 0.4, ('a', 'c'): 0.4001}\nMEAN = 0.40005\n\n" + (
        "def test_m():\n    import pytest\n"
        "    assert sum(D.values()) / len(D) == pytest.approx(MEAN, abs=0.0005)\n"
    )
    assert not scan(tmp_path, {"tests/test_a.py": tight}).by("stale-golden")


def test_a_single_observation_is_a_determinism_claim_not_a_mean(tmp_path: Path) -> None:
    one = (
        "import pytest\nSHARE = 0.333333\n\n"
        "def test_share():\n    assert 0.333333 == pytest.approx(SHARE, abs=0.0005)\n"
    )
    assert not scan(tmp_path, {"tests/test_a.py": one}).by("stale-golden")


def test_a_mean_without_a_named_sample_says_it_was_recorded_once(tmp_path: Path) -> None:
    unstated = (
        "import pytest\nFIXTURE_MEAN_PAIR = 0.4437\n\n"
        "def test_pairs():\n    pairs = [0.3, 0.5, 0.6]\n"
        "    assert sum(pairs) / len(pairs) == pytest.approx(FIXTURE_MEAN_PAIR, abs=0.0005)\n"
    )
    found = scan(tmp_path, {"tests/test_a.py": unstated}).by("stale-golden")
    assert len(found) == 1 and "no n" in found[0].detail


def test_an_imported_symbol_that_no_longer_exists_is_orphaned(tmp_path: Path) -> None:
    found = scan(
        tmp_path,
        {
            "app/thing.py": "def kept() -> int:\n    return 1\n",
            "tests/test_a.py": (
                "from app.thing import kept, gone\nfrom app.vanished import other\n\n"
                "def test_use():\n    assert kept() == 1\n"
            ),
        },
    ).by("orphaned")
    assert [(one.line, one.detail) for one in found] == [
        (1, "app.thing.gone is not defined there"),
        (2, "module gone: app.vanished"),
    ]


def test_a_route_is_checked_against_openapi_and_a_dead_one_is_named(tmp_path: Path) -> None:
    found = scan(
        tmp_path,
        {
            "openapi.json": json.dumps({"paths": {"/v1/items/{item_id}": {}}}),
            "tests/test_a.py": (
                "class C:\n    def get(self, path):\n        return path\n\n"
                "def test_routes():\n    c = C()\n"
                "    assert c.get(f'/v1/items/{1}') == '/v1/items/1'\n"
                "    c.get('/v1/items/{item_id}')\n    c.get('/v1/gone')\n"
            ),
        },
    ).by("orphaned")
    assert [one.detail for one in found] == ["route not in openapi.json: /v1/gone"]


def test_a_corpus_day_past_its_lifetime_with_no_expiry_is_aged(tmp_path: Path) -> None:
    pinned = (
        "#: provenance: captured from corpus/2026-11-10\n"
        'DAYS = {"quiet-2026-11-10": 0.333, "live-2026-11-28": 0.333}\n'
    )
    found = scan(tmp_path, {"tests/test_a.py": pinned}).by("aged-fixture")
    assert len(found) == 1, found
    assert "34 d > 30 d" in found[0].detail and "lifetime absent" in found[0].detail


def test_a_stated_expiry_settles_the_pin_and_a_lapsed_one_is_named(tmp_path: Path) -> None:
    held = '#: provenance: recorded 2026-11-10\n#: expires: 2026-12-20\nDAY = "quiet-2026-11-10"\n'
    lapsed = (
        '#: provenance: recorded 2026-11-10\n#: expires: 2026-11-01\nDAY = "quiet-2026-11-10"\n'
    )
    assert not scan(tmp_path / "held", {"tests/test_a.py": held}).by("aged-fixture")
    found = scan(tmp_path / "lapsed", {"tests/test_a.py": lapsed}).by("aged-fixture")
    assert len(found) == 1 and "expires 2026-11-01 is past" in found[0].detail


def test_never_killed_is_unproven_and_not_named_by_the_lake() -> None:
    def row(nodeid: str, klass: str, flake: str = "unknown") -> tv.Row:
        return tv.Row(nodeid=nodeid, area="a", klass=klass, reason="r", seconds=1.0, flake=flake)

    found = th.never_killed(
        {
            "t/a.py::test_none": row("t/a.py::test_none", "unproven"),
            "t/a.py::test_failed": row("t/a.py::test_failed", "unproven", "1/2 failed"),
            "t/a.py::test_worth": row("t/a.py::test_worth", "load-bearing"),
            "t/a.py::test_blind": row("t/a.py::test_blind", "unmeasured"),
        }
    )
    assert [one.nodeid for one in found] == ["t/a.py::test_none"]
    assert "no failure named" in found[0].detail


def test_every_never_killed_test_named_in_the_header_appears_in_the_page() -> None:
    row = tv.Row(nodeid="t/a.py::test_n", area="a", klass="unproven", reason="r", seconds=0.4)
    health = th.Health(
        citations=th.never_killed({"t/a.py::test_n": row}), rows={"t/a.py::test_n": row}
    )
    page = th.render(health)
    assert "never-killed 1" in page
    assert "t/a.py::test_n" in page.split("NEVER-KILLED")[1]


def test_the_ranking_separates_must_update_from_delete_candidates() -> None:
    rows = {
        "t/a.py::test_keep": tv.Row(
            nodeid="t/a.py::test_keep",
            area="a",
            klass="load-bearing",
            reason="unique-kill",
            unique=1,
            seconds=2.0,
        ),
        "t/a.py::test_cheap": tv.Row(
            nodeid="t/a.py::test_cheap",
            area="a",
            klass="unproven",
            reason="r",
            seconds=0.1,
        ),
        "t/a.py::test_expensive": tv.Row(
            nodeid="t/a.py::test_expensive",
            area="a",
            klass="unproven",
            reason="r",
            seconds=9.0,
        ),
        "t/a.py::test_blind": tv.Row(
            nodeid="t/a.py::test_blind",
            area="a",
            klass="unmeasured",
            reason="r",
            seconds=99.0,
        ),
    }
    stale = th.Citation("t/a.py::test_keep", "stale-golden", "MEAN pinned as one number")
    health = th.Health(citations=[stale], rows=rows)
    updated = th.must_update(health)
    assert [(nodeid, points) for nodeid, points, _ in updated] == [("t/a.py::test_keep", 1.0)]
    assert [nodeid for nodeid, _seconds, _flags in th.delete_candidates(health)] == [
        "t/a.py::test_expensive",
        "t/a.py::test_cheap",
    ]
    page = th.render(health)
    assert "THE RULE FOR A FIXTURE" in page and "expires:" in page
    assert "test_blind" not in page.split("DELETE CANDIDATES")[1].split("STALE GOLDENS")[0]


def test_an_empty_scan_exits_2_and_a_clean_tree_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    args = [
        "--tests",
        str(empty),
        "--kill-maps",
        str(tmp_path / "maps"),
        "--lake",
        str(tmp_path / "no.duckdb"),
    ]
    assert th.main(args) == 2
    assert "nothing was measured" in capsys.readouterr().out
    tree(tmp_path, {"tests/test_ok.py": "def test_ok():\n    assert True\n"})
    args[1] = str(tmp_path / "tests")
    assert th.main(args) == 0
    assert "scanned: 1 test file(s)" in capsys.readouterr().out
