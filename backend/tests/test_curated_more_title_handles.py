"""The actual More page carries actionable story titles, not anonymous body ink."""

from app.curated.flow.book import compose
from tests.test_curated_more import STYLE, _busy_plan


def test_more_story_titles_reach_the_page_with_identity_and_semantics():
    plan, facts = _busy_plan(per_source=3, sources=2)
    paper = compose(style=STYLE, plan=plan, facts=facts)
    handles = [
        part
        for page in paper.pages
        for part in page.primitives
        if (part.group_id or "").startswith("more:desk:")
        and part.type == "text"
        and part.role == "title"
        and part.item_id in facts
    ]
    assert handles
