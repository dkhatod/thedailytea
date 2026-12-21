"""Corpus stage coverage and fail-closed receipt refusal.

The stage must select every test file that references private corpus material, refuse
NOT MEASURED when its list is missing one, and refuse a missing or invalid acceptance
receipt wherever the private corpus is present.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_corpus  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import land_suite_config  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = Path(__file__).resolve().parents[2]
GUARD_SOURCE = (
    "from pathlib import Path\n"
    "import pytest\n"
    "CORPUS = Path('harness-local/corpus/real')\n"
    "pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason='the private corpus is absent')\n"
    "def test_guard():\n"
    "    assert True\n"
)


def _guard(root: Path, rel: str = "backend/tests/test_new_corpus_guard.py") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(GUARD_SOURCE, encoding="utf-8")
    return path


def test_corpus_quality_covers_every_corpus_reference_site() -> None:
    sites = land_suite_config.corpus_reference_sites(ROOT)
    files = set(sites)
    assert len(files) >= 49
    assert sum(len(lines) for lines in sites.values()) >= 79
    for one in (
        "backend/tests/test_curated_covers.py",
        "backend/tests/test_curated_cover_promise.py",
        "backend/tests/test_curated_desk_paper_truth.py",
        "backend/tests/test_curated_compose_settle.py",
        "backend/tests/test_corpus_env_parameter.py",
        "backend/tests/test_curated_coverage_followups.py",
    ):
        assert one in files, one
    assert set(land_suite_config.CORPUS_QUALITY_FILES) == files
    assert land_suite_config.corpus_coverage_gaps(ROOT) == ()
    for one in files:
        assert (ROOT / one).is_file(), one


def test_corpus_stage_fails_closed_when_a_corpus_guard_is_unlisted(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    path = _guard(root)
    rel = str(path.relative_to(root))
    assert land_suite_config.corpus_coverage_gaps(root) == (rel,)
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)

    def never(*_args, **_kwargs):
        raise AssertionError("an uncovered corpus stage must not run pytest")

    code, detail = land_corpus.corpus_step(root=root, run=never, python="py")
    assert code == 2, detail
    assert "NOT MEASURED" in detail and rel in detail, detail


def test_missing_corpus_receipt_refuses_when_the_corpus_is_present(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why, "a missing acceptance receipt must not pass a gate on a corpus tree"
    assert "NOT MEASURED" in why and land_rows.CORPUS_RECEIPT in why and "make land-corpus" in why


def test_missing_corpus_receipt_is_allowed_where_the_corpus_is_absent(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    assert land_rows.corpus_receipt_refusal(root, "digest") == ""


@pytest.mark.parametrize(
    "payload",
    (
        "{",
        "{}",
        json.dumps(
            {
                "sha": "abc123456789",
                "digest": "digest",
                "hermeticity": {"present": []},
            }
        ),
        json.dumps(
            {
                "sha": "abc123456789",
                "digest": "other",
                "hermeticity": {"present": [str(land_suite_config.CORPUS_DIR)]},
            }
        ),
    ),
)
def test_invalid_corpus_receipts_refuse_with_not_measured(tmp_path: Path, payload: str) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    path = root / land_rows.CORPUS_RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why and "NOT MEASURED" in why and "make land-corpus" in why, why


def _valid_corpus_receipt(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "sha": "abc123456789",
        "digest": "digest",
        "hermeticity": {"present": [str(land_suite_config.CORPUS_DIR)]},
        "passed": 2,
        "failed": 0,
        "skipped": 0,
    }
    payload.update(overrides)
    return payload


def test_corpus_receipt_with_zero_non_xfail_skips_is_accepted(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    path = root / land_rows.CORPUS_RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_valid_corpus_receipt()), encoding="utf-8")
    assert land_rows.corpus_receipt_refusal(root, "digest") == ""


@pytest.mark.parametrize("skipped", (1, -1, True, "0", None))
def test_corpus_receipt_with_nonzero_or_invalid_skipped_refuses(
    tmp_path: Path, skipped: object
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    payload = _valid_corpus_receipt()
    if skipped is None:
        payload.pop("skipped")
    else:
        payload["skipped"] = skipped
    path = root / land_rows.CORPUS_RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why and "NOT MEASURED" in why and "skipped" in why, why


@pytest.mark.parametrize(
    "source",
    (
        "import app.curated.probes.review as review\n"
        "def test_alias():\n    review.one_day_edition(None)\n",
        "import tests.curated_real_nights\ndef test_import():\n    assert True\n",
        "from app.curated.probes import review\n"
        "def test_package():\n    assert review is not None\n",
        "from tests import compose_cache\ndef test_package_import():\n    assert True\n",
    ),
)
def test_corpus_oracle_detects_import_alias_and_package_import_forms(
    tmp_path: Path, source: str
) -> None:
    root = tmp_path / "repo"
    path = root / "backend" / "tests" / "test_alias.py"
    path.parent.mkdir(parents=True)
    path.write_text(source, encoding="utf-8")
    sites = land_suite_config.corpus_reference_sites(root)
    assert "backend/tests/test_alias.py" in sites
    assert sites["backend/tests/test_alias.py"]


def test_corpus_oracle_fails_closed_on_a_malformed_test_file(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    path = root / "backend" / "tests" / "test_bad.py"
    path.parent.mkdir(parents=True)
    path.write_text("def broken(:\n", encoding="utf-8")
    rel = "backend/tests/test_bad.py"
    with pytest.raises(land_suite_config.CorpusScanError):
        land_suite_config.corpus_reference_sites(root)
    assert rel in land_suite_config.corpus_coverage_gaps(root)
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)

    def never(*_args, **_kwargs):
        raise AssertionError("a malformed corpus test file must refuse before pytest")

    code, detail = land_corpus.corpus_step(root=root, run=never, python="py")
    assert code == 2, detail
    assert "NOT MEASURED" in detail and rel in detail, detail


def test_corpus_oracle_fails_closed_on_an_unreadable_path(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    path = root / "backend" / "tests" / "test_unreadable.py"
    path.mkdir(parents=True)
    rel = "backend/tests/test_unreadable.py"
    with pytest.raises(land_suite_config.CorpusScanError):
        land_suite_config.corpus_reference_sites(root)
    assert rel in land_suite_config.corpus_coverage_gaps(root)


@pytest.mark.parametrize("with_corpus", (False, True))
def test_existing_directory_at_corpus_receipt_path_refuses(
    tmp_path: Path, with_corpus: bool
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    if with_corpus:
        (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    path = root / land_rows.CORPUS_RECEIPT
    path.mkdir(parents=True)
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why and "NOT MEASURED" in why and land_rows.CORPUS_RECEIPT in why, why
    assert "not a regular file" in why, why


def test_unreadable_corpus_receipt_file_refuses_even_without_corpus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    path = root / land_rows.CORPUS_RECEIPT
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    original = Path.read_text

    def deny(self: Path, *args, **kwargs):
        if self == path:
            raise PermissionError("denied")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", deny)
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why and "NOT MEASURED" in why, why


def test_dangling_corpus_receipt_symlink_refuses_even_without_corpus(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    path = root / land_rows.CORPUS_RECEIPT
    path.parent.mkdir(parents=True)
    path.symlink_to(root / "missing.json")
    why = land_rows.corpus_receipt_refusal(root, "digest")
    assert why and "NOT MEASURED" in why, why


def test_corpus_wall_flag_marks_only_runs_over_600_seconds() -> None:
    assert land_corpus.wall_flag(0.0) is False
    assert land_corpus.wall_flag(600.0) is False
    assert land_corpus.wall_flag(600.1) is True


def test_corpus_receipt_records_the_wall_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / land_suite_config.CORPUS_DIR).mkdir(parents=True)
    monkeypatch.setattr(land_suite_config, "CORPUS_QUALITY_FILES", ("backend/tests/test_x.py",))
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)
    clock = iter((100.0, 750.0))
    monkeypatch.setattr(land_corpus.time, "monotonic", lambda: next(clock, 750.0))

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        junit = next(Path(a.split("=", 1)[1]) for a in argv if a.startswith("--junitxml="))
        junit.parent.mkdir(parents=True, exist_ok=True)
        junit.write_text(
            '<testsuite tests="1" failures="0" errors="0" skipped="0">'
            '<testcase classname="backend.tests.test_x" name="test_a"/>'
            "</testsuite>",
            encoding="utf-8",
        )
        return Ran(0, "1 passed\n", "", argv)

    assert land_corpus.run_corpus(root=root, run=fake, python="py") == 0
    receipt = json.loads((root / land_corpus.CORPUS_RECEIPT).read_text(encoding="utf-8"))
    assert receipt["seconds"] == 650.0
    assert receipt["wall_flag"] is True
    assert "600" in capsys.readouterr().out
