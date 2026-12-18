"""The guards that let the reader and showcase tests skip on missing private material.

`harness-local/` is untracked, so a fresh clone holds none of it; a worktree can hold the corpus
and the showcase definitions without the warmed picture cache. Review fresh-clone-corpus-red-1,
followup 2 measured 7 tests (2 test_page_shots + 5 test_showcase_vocabulary) red with ENOENT
instead of skipping when only `harness-local/cache/edition-reel-pictures` was absent. Each guard
names the path it needs; these assertions use tmp fixtures, so they hold in a fresh clone too.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import private_material as pm  # pyrefly: ignore[missing-import]

CACHE = Path("cache/edition-reel-pictures")
SHOWCASES = (
    ("cover-a.json", "2026-11-28"),
    ("cover-duotone.json", "2026-11-28"),
    ("atelier.json", "2026-12-01"),
)


def _material(tmp_path: Path, *, cache: bool) -> dict[str, Path]:
    corpus = tmp_path / "corpus"
    (corpus / "measured").mkdir(parents=True)
    showcases = tmp_path / "showcases"
    showcases.mkdir()
    for name, base in SHOWCASES:
        (showcases / name).write_text(json.dumps({"base": base}), encoding="utf-8")
        (corpus / "measured" / f"{base}.json").write_text("{}", encoding="utf-8")
    cache_dir = tmp_path / CACHE
    if cache:
        cache_dir.mkdir(parents=True)
    return {"corpus": corpus, "showcases": showcases, "cache": cache_dir}


def _page_png(material: dict[str, Path]) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        CORPUS=material["corpus"],
        PICTURE_CACHE=material["cache"],
        resolve_day=lambda day: None,
    )


def test_missing_day_skips_on_an_absent_picture_cache_and_names_it(tmp_path: Path) -> None:
    material = _material(tmp_path, cache=False)
    reason = pm.missing_day(_page_png(material), "2026-11-28")
    assert reason is not None and str(CACHE) in reason, (
        f"the reader's shots red ENOENT without the cache instead of skipping: {reason}"
    )


def test_missing_showcase_skips_on_an_absent_picture_cache_and_names_it(tmp_path: Path) -> None:
    material = _material(tmp_path, cache=False)
    reason = pm.missing_showcase(material["showcases"], material["corpus"])
    assert reason is not None and str(CACHE) in reason, (
        f"the showcase shots red ENOENT without the cache instead of skipping: {reason}"
    )


def test_a_fresh_clone_still_names_the_corpus_and_the_definitions_first(tmp_path: Path) -> None:
    """The fresh-clone behaviour is unchanged: with no `harness-local/` at all the reason names the
    corpus or the showcase definition, never the cache that a fresh clone never had either."""
    material = _material(tmp_path, cache=False)
    empty = {
        "corpus": tmp_path / "absent-corpus",
        "showcases": material["showcases"],
        "cache": material["cache"],
    }
    day_reason = pm.missing_day(_page_png(empty), "2026-11-28")
    assert day_reason is not None and "private corpus" in day_reason, day_reason
    showcase_reason = pm.missing_showcase(tmp_path / "absent-showcases", material["corpus"])
    assert showcase_reason is not None and "showcase definition" in showcase_reason, showcase_reason


def test_the_guards_are_quiet_when_the_material_is_there(tmp_path: Path) -> None:
    material = _material(tmp_path, cache=True)
    assert pm.missing_file(material["showcases"] / "cover-a.json") is None
    assert pm.missing_day(_page_png(material), "2026-11-28") is None
    assert pm.missing_showcase(material["showcases"], material["corpus"]) is None
