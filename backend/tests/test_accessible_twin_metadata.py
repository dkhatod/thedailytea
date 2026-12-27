"""Accessibility metadata when a picture URL is rejected and no image renders."""

from __future__ import annotations

from app.services.accessible_twin_epub import linear_edition_epub
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import drawn_picture
from tests.test_accessible_twin import _epub_member, _meta, _opf, by_id, entry_of, plan_for


def test_rejected_scheme_picture_fallback_has_alternative_text_not_no_pictures() -> None:
    rejected = facts("rejected", title="Rejected scheme story", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="javascript:alert(1)",
                label="Rejected picture label",
                credit="Photo credit",
            )
        }
    )
    plan = plan_for([entry_of("rejected")])
    epub = linear_edition_epub(plan, by_id(rejected))
    content = _epub_member(epub, "OEBPS/edition.xhtml").decode("utf-8")
    assert "<img" not in content
    assert 'data-picture-state="unavailable"' in content
    assert 'role="img"' in content and 'aria-label="Rejected picture label"' in content
    assert "javascript:" not in content
    root = _opf(epub)
    assert _meta(root, "schema:accessMode") == ["textual"]
    assert _meta(root, "schema:accessibilityFeature") == [
        "structuralNavigation",
        "tableOfContents",
        "readingOrder",
        "alternativeText",
    ]
    assert _meta(root, "schema:accessibilityHazard") == ["none"]
    summary = " ".join(_meta(root, "schema:accessibilitySummary"))
    assert "unavailable pictures are described in text" in summary
    assert "no pictures" not in summary.lower()
