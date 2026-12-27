"""The curated corpus witnesses are looked up by test title, not brittle line numbers."""

from __future__ import annotations

from scripts import e2e_observation_class as obs
from scripts import e2e_observation_rules as rules

REVIEW = "frontend/tests/curated-review.e2e.ts"
EDITION = "frontend/src/routes/papers/edition.curated.e2e.ts"


def _one_test(path: str, title: str):
    matched = [t for t in rules.parse_tests(path) if t.title == title]
    assert len(matched) == 1, f"{path}: test title {title!r} matched {len(matched)}"
    return matched[0]


def _one_row(rows, path: str, title: str):
    matched = [r for r in rows if r.test.file == path and r.test.title == title]
    assert len(matched) == 1, f"{path}: row title {title!r} matched {len(matched)}"
    return matched[0]


def test_corpus_overrun_witnesses_by_title() -> None:
    for path, title in (
        (REVIEW, "a real day composes, and its pictures draw the image the plan names"),
        (EDITION, "the reader draws the style's own faces, not a system fallback"),
    ):
        assert _one_test(path, title).sound
    rows = obs.collect()
    obs.mark_candidates(rows)
    for path, title in (
        (REVIEW, "no drawn picture stands outside the box the plan gave it"),
        (REVIEW, "the owner answers each feature with one tap, and the answer survives a reload"),
        (REVIEW, "a refused compose is shown as its reason, never as a blank page"),
        (REVIEW, "on a 390 \u00d7 844 screen one page is drawn, and it turns"),
        (EDITION, "the first sheet loads its pictures eagerly, later sheets lazily"),
        (EDITION, "an edition without a plan shows the reading-order fallback, not curated sheets"),
        (EDITION, "print draws the plan, one sheet per page, in the print palette"),
        (
            EDITION,
            "the edition back page links to the static print route, "
            "which draws every sheet on screen and paper",
        ),
        (
            EDITION,
            "the home zine route says an edition has no A4 print output instead of falling back",
        ),
        (EDITION, "the static print route keeps a phone viewport free of sideways scroll"),
    ):
        assert not _one_row(rows, path, title).delete_candidate
