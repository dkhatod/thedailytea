"""The blind-file inventory: every non-test python file no selector rung attributes.

A blind file — no static importer, not a `conftest.py`, not a test helper in a test directory,
not a declared load site, not matched by a declared `[[visibility.data_edges]]` row — makes
`scripts/impact.py::select` fall back to the whole suite (`no importer: …`). The fallback is
honest and stays; what this file refuses is a **new** blind file arriving unnoticed.

`scripts/blind_pins.json` pins the remaining blind files with a reason each. The guard runs both
directions: a blind file not in the pins reds and names the path and the two ways out (declare a
real edge in `harness/harness.toml [[visibility.data_edges]]`, or pin it with a reason here), and
a pinned path that is no longer blind (or is gone) reds — delete the row and lower the pinned
count, because the list may only shrink.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from harness.core import proc  # pyrefly: ignore[missing-import]
from scripts import impact, verify_changed
from scripts.impact import Selection

ROOT = Path(__file__).resolve().parents[2]
PINS = ROOT / "scripts" / "blind_pins.json"

#: The blind inventory's ceiling when the lane closed (16 Dec): a number, not a recount, because a
#: pin that recomputes itself pins nothing. The count may only fall; a new blind file needs a reason
#: *and* this owner-visible bump argued in review.
BLIND_PINNED = 11


@pytest.fixture(autouse=True)
def _isolate_verify_changed_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The one test calling verify_changed.main must not see the owner-tests cap or the lake."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)


def _pins() -> dict[str, object]:
    return json.loads(PINS.read_text(encoding="utf-8"))


def _git(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _tree(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "blind@test.invalid")
    _git(root, "config", "user.name", "Blind Test")
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "tree")
    return root


def test_no_new_blind_python_file_arrives_unpinned() -> None:
    """A new blind file reds, naming the path and both ways out."""
    reasons = _pins()["reasons"]
    assert isinstance(reasons, dict)
    found = set(impact.blind_files(ROOT))
    new = sorted(found - set(reasons))
    assert not new, (
        f"{new} is blind: no importer, load site or declared edge reaches it. Two ways out: "
        "declare the real consumer in harness/harness.toml [[visibility.data_edges]] (glob, "
        "tests, why), or pin it with a reason in scripts/blind_pins.json."
    )


def test_the_pinned_inventory_may_only_shrink() -> None:
    """Pins are exact: a stale row reds until it and the count are lowered."""
    pins = _pins()
    reasons = pins["reasons"]
    assert isinstance(reasons, dict)
    assert isinstance(pins["pinned"], int)
    assert pins["pinned"] == BLIND_PINNED, (
        f"the blind inventory pins {pins['pinned']} file(s) against the reviewed ceiling "
        f"{BLIND_PINNED}: a new blind path needs the owner-visible bump (declare its consumer or "
        "delete it), and a removed row lowers this number in the same commit"
    )
    assert len(reasons) == pins["pinned"], (
        f"the blind inventory holds {len(reasons)} rows and pins {pins['pinned']}; "
        "keep the two equal and lower both when a row goes"
    )
    found = set(impact.blind_files(ROOT))
    gone = sorted(set(reasons) - found)
    assert not gone, (
        f"{gone} is no longer blind: delete its row in scripts/blind_pins.json and lower "
        f"`pinned` by {len(gone)} — the list may only shrink"
    )


def test_every_pinned_row_gives_a_reason() -> None:
    """A pin is a judgement a reader can check, never a placeholder string."""
    reasons = _pins()["reasons"]
    assert isinstance(reasons, dict)
    empty = sorted(path for path, row in reasons.items() if not str(row.get("why", "")).strip())
    assert not empty, f"pinned blind files with no reason: {empty}"


def test_the_checkout_declares_valid_edges_and_the_census_writer_edge() -> None:
    """Every row names existing tests and a real glob; `census.py` -> its guard is the point."""
    problems = impact.declared_edge_problems(ROOT)
    assert not problems, "\n".join(problems)
    rows = {edge.glob: edge.tests for edge in impact.data_edges(ROOT)}
    assert "evidence/projection/census.py" in rows, sorted(rows)
    assert "scripts/tests/test_projection_census.py" in rows["evidence/projection/census.py"]
    assert "evidence/projection/census.json" in rows, sorted(rows)
    # The census budget quote is a literal in view.py that two tests read as *text* (a regex
    # for `full_budget_bytes=`), never an import: the 19777 -> 19822 move selected neither, so
    # both are declared here and the row is what puts them back in the selection.
    assert sorted(rows["scripts/view.py"]) == [
        "scripts/tests/test_land_train_derived_docs.py",
        "scripts/tests/test_projection_quotes.py",
    ], sorted(rows)


def test_the_plugin_load_sites_and_vulture_whitelist_are_declared_edges() -> None:
    """The path-opened plugins and the argv-only whitelist have rows naming their owning tests.

    Each plugin package is opened by the host through `spec_from_file_location`, so no import
    statement names it and `verify_changed` handed the whole suite back (361-644 test files).
    The rows are the mapping: one per plugin folder, one for the fixture plugin, one for
    `backend/vulture_whitelist.py` (passed on vulture's argv, never imported).
    """
    rows = {edge.glob: edge.tests for edge in impact.data_edges(ROOT)}
    common = [
        "backend/tests/test_dk0164_kind_vocabulary.py",
        "backend/tests/test_plugin_host_repo.py",
        "backend/tests/test_plugins_catalog.py",
    ]
    expected = {
        "all_events": [
            "backend/tests/test_plugin_all_events.py",
            "backend/tests/test_plugin_all_events_live.py",
        ],
        "anilist": [
            "backend/tests/test_anilist_art_fields.py",
            "backend/tests/test_plugin_anilist.py",
        ],
        "google_news": [
            "backend/tests/test_google_news_topic_desks.py",
            "backend/tests/test_onboarding_suggestions.py",
            "backend/tests/test_plugin_google_news.py",
        ],
        "rss": [
            "backend/tests/test_onboarding_suggestions.py",
            "backend/tests/test_plugin_parse_offload.py",
            "backend/tests/test_plugin_rss.py",
            "backend/tests/test_plugin_rss_paging.py",
        ],
        "spotify": ["backend/tests/test_plugin_spotify.py"],
        "substack": [
            "backend/tests/test_onboarding_suggestions.py",
            "backend/tests/test_plugin_parse_offload.py",
            "backend/tests/test_plugin_substack.py",
            "backend/tests/test_plugin_substack_archive.py",
            "backend/tests/test_plugin_substack_login.py",
        ],
        "web_recipe": [
            "backend/tests/test_onboarding_suggestions.py",
            "backend/tests/test_plugin_web_recipe.py",
            "backend/tests/test_plugin_web_recipe_shape.py",
            "backend/tests/test_recipes_api_db.py",
        ],
        "youtube": [
            "backend/tests/test_onboarding_suggestions.py",
            "backend/tests/test_plugin_source_name.py",
            "backend/tests/test_plugin_youtube.py",
            "backend/tests/test_plugin_youtube_owed.py",
            "backend/tests/test_youtube_channel_cache.py",
        ],
    }
    for plugin, owning in expected.items():
        glob = f"plugins/{plugin}/**"
        assert glob in rows, sorted(rows)
        assert sorted(rows[glob]) == sorted(owning + common), (plugin, rows[glob])
    assert rows["backend/tests/fixtures/plugins/secretdemo/**"] == (
        "backend/tests/test_source_settings_db.py",
    ), rows["backend/tests/fixtures/plugins/secretdemo/**"]
    assert rows["backend/vulture_whitelist.py"] == (
        "scripts/tests/test_vulture_ratchet.py",
        "scripts/tests/test_static_argv_parity.py",
        "harness/tests/test_primitive_duplication.py",
    ), rows["backend/vulture_whitelist.py"]
    assert "backend/vulture_whitelist.py" not in impact.blind_files(ROOT)


def test_a_declared_edge_with_a_missing_test_is_named(tmp_path: Path) -> None:
    """The declared-but-missing test case: a row naming a nonexistent test is a problem."""
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": (
                '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
                '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.py"\n'
                'tests = ["scripts/tests/test_missing.py"]\n'
                'why = "the guard test does not exist"\n'
            ),
            "evidence__projection__census.py": "VALUE = 1\n",
        },
    )
    problems = impact.declared_edge_problems(root)
    assert any("scripts/tests/test_missing.py" in line for line in problems), problems


def test_malformed_declared_edge_rows_are_reported_not_skipped(tmp_path: Path) -> None:
    """Shape, not just semantics: `tests` as a string and a row with no glob are problems too."""
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": (
                '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
                '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.py"\n'
                'tests = "scripts/tests/test_mod.py"\nwhy = "tests is a string, not a list"\n'
                '\n[[visibility.data_edges]]\ntests = ["scripts/tests/test_mod.py"]\n'
                'why = "a row with no glob at all"\n'
            )
        },
    )
    problems = impact.declared_edge_problems(root)
    assert any("list of tests" in line for line in problems), problems
    assert any("glob" in line for line in problems), problems


def test_blind_files_names_the_unreached_and_skips_declared_imported_and_tests(
    tmp_path: Path,
) -> None:
    """The predicate itself: imported, declared and test files are not blind."""
    edge = (
        '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
        '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.py"\n'
        'tests = ["scripts/tests/test_mod.py"]\n'
        'why = "launched by path in the test; no import statement names it"\n'
    )
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": edge,
            "scripts__mod.py": "VALUE = 1\n",
            "scripts__lonely.py": "VALUE = 1\n",
            "scripts__tests__test_mod.py": (
                "from scripts.mod import VALUE\n\ndef test_value():\n    assert VALUE == 1\n"
            ),
            "evidence__projection__census.py": "VALUE = 1\n",
        },
    )
    assert impact.blind_files(root) == ["scripts/lonely.py"]


# --- the `declared` rung, in the selection and in `verify-changed`'s plan ----------------------

EDGE = (
    '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
    '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.json"\n'
    'tests = ["scripts/tests/test_mod.py"]\n'
    'why = "written by scripts/census.py and opened by path in the test; nothing imports it"\n'
)


def test_a_declared_data_file_change_selects_the_test_that_opens_it(tmp_path: Path) -> None:
    root = _tree(tmp_path, **{"harness__harness.toml": EDGE})
    _write(root, "evidence/projection/census.json", '{"counts": {}}\n')
    found = impact.select(root, "HEAD")
    assert found.changed == (), found.changed
    assert found.data == ("evidence/projection/census.json",), found.data
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule


def test_a_deleted_declared_data_file_selects_the_test_that_opens_it(tmp_path: Path) -> None:
    """A deletion is a change: `--diff-filter=ACMR` hid it and the gate read DOC_ONLY."""
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": EDGE,
            "evidence__projection__census.json": '{"counts": {}}\n',
        },
    )
    (root / "evidence/projection/census.json").unlink()
    found = impact.select(root, "HEAD")
    assert found.data == ("evidence/projection/census.json",), found.data
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule
    assert verify_changed.route(found) == verify_changed.SELECTED


def test_a_declared_python_writer_selects_its_test_instead_of_falling_back(tmp_path: Path) -> None:
    writer = EDGE.replace("census.json", "census.py")
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": writer,
            "evidence__projection__census.py": "VALUE = 1\n",
        },
    )
    _write(root, "evidence/projection/census.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("evidence/projection/census.py",), found.changed
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule


def test_the_blind_fallback_names_the_file_and_the_declared_edge_fix(tmp_path: Path) -> None:
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": (
                '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
            )
        },
    )
    _write(root, "evidence/projection/lonely.py", "VALUE = 1\n")
    found = impact.select(root, "HEAD")
    assert found.fallback.startswith("no importer:"), found.fallback
    assert "evidence/projection/lonely.py" in found.fallback, found.fallback
    assert "[[visibility.data_edges]]" in found.fallback, found.fallback
    assert "scripts/blind_pins.json" in found.fallback, found.fallback


class _Run:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(
        self, argv: tuple[str, ...], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")


def _selection(
    *,
    changed: tuple[str, ...] = ("scripts/mod.py",),
    tests: tuple[str, ...] = ("scripts/tests/test_mod.py",),
    data: tuple[str, ...] = (),
    fallback: str = "",
    rule: str = "",
) -> Selection:
    return Selection(
        base="HEAD",
        changed=changed,
        tests=tests,
        universe=2,
        importers=1,
        data=data,
        fallback=fallback,
        rule=rule,
    )


def _doc_only(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_a_declared_edge_change_is_selected_for_a_writer_and_a_data_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rule = "declared (1 changed file(s), 1 declared test(s))"
    for declared in (
        _selection(changed=("evidence/projection/census.py",), rule=rule),
        _selection(changed=(), data=("evidence/projection/census.json",), rule=rule),
    ):
        run = _Run()
        code = verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_doc_only, select=lambda _r, _b, d=declared: d
        )
        out = capsys.readouterr().out
        assert code == 0, code
        assert run.calls == [
            ("make", "verify-static-changed", "BASE=HEAD"),
            ("make", "tests", "FILES=scripts/tests/test_mod.py"),
        ], run.calls
        assert "selected by declared" in out, out
        assert "no python changed" not in out, out


def test_the_plan_on_a_declared_writer_names_its_test_and_exits_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    writer = _selection(changed=("evidence/projection/census.py",), rule="declared (1, 1)")
    assert verify_changed.print_plan(writer) == 0
    assert "scripts/tests/test_mod.py" in capsys.readouterr().out


def test_the_plan_on_a_blind_file_names_the_file_the_fix_and_exits_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    blind = _selection(
        changed=("evidence/projection/census.py",),
        tests=(),
        fallback="no importer: nothing static reaches evidence/projection/census.py — declare"
        " in [[visibility.data_edges]] or pin in scripts/blind_pins.json",
    )
    assert verify_changed.print_plan(blind) == 1
    out = capsys.readouterr().out
    assert "evidence/projection/census.py" in out, out
    assert "[[visibility.data_edges]]" in out, out
    assert "whole suite" in out, out
