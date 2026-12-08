"""One source address and one title identify the same story across feeds."""

from app.curated.editor.dedup import without_repeats
from app.curated.flow.book import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_editor_dedup import _printed


def _item(item_id: str, source: str, title: str, url: str):
    return facts(item_id, source=source, title=title, kind="video", picture=True).model_copy(
        update={"url": url}
    )


def test_the_same_video_from_two_feeds_has_one_editorial_identity():
    first = _item("a", "channel", "A video", "https://example.test/watch/1")
    second = _item("b", "playlist", "A video", "https://example.test/watch/1")
    kept, merged = without_repeats([first, second])
    assert [item.item_id for item in kept] == ["a"]
    assert merged == {"b": "a"}
    plan = edit(
        edition(first, second, source_desks={"channel": "watching", "playlist": "watching"})
    )
    assert _printed(plan).count("a") == 1
    assert "b" not in _printed(plan)
    reason = next(
        reason for desk in plan.desks for reason in desk.reasons if reason.code == "duplicate"
    )
    assert reason.params["rule"] == "url+title_key"
    assert reason.params["kept"] == "a"
    paper = compose(style=load_style(), plan=plan, facts={"a": first, "b": second})
    editorial = [
        part
        for page in paper.pages
        for part in page.primitives
        if part.item_id in {"a", "b"}
        and (part.group_id or "").split(":", 1)[0] not in {"cover", "contents", "more"}
    ]
    assert any("a" in page.feats for page in paper.pages)
    assert all("b" not in page.feats for page in paper.pages)
    assert all(part.item_id != "b" for part in editorial)


def test_equal_titles_or_shared_homepages_alone_do_not_merge_distinct_stories():
    items = [
        _item("a", "channel", "A video", "https://example.test/watch/1"),
        _item("b", "playlist", "A video", "https://example.test/watch/2"),
        _item("c", "feed", "A different video", "https://example.test/watch/1"),
    ]
    kept, merged = without_repeats(items)
    assert [item.item_id for item in kept] == ["a", "b", "c"]
    assert not merged


def test_an_article_can_use_the_same_identity_rule_without_a_plugin_branch():
    first = _item("a", "one", "A report", "https://example.test/report").model_copy(
        update={"kind": "article"}
    )
    second = _item("b", "two", "A report", "https://example.test/report").model_copy(
        update={"kind": "article"}
    )
    assert without_repeats([first, second])[1] == {"b": "a"}


def test_identity_chains_merge_even_when_the_link_arrives_last():
    # A and B share a source and summary. C and D share another source and summary.
    # B and D share an address. D joins both groups even though C arrived first.
    a = _item("a", "one", "Title", "https://example.test/one").model_copy(
        update={"brief": "First summary"}
    )
    b = _item("b", "one", "Title", "https://example.test/two").model_copy(
        update={"brief": "First summary"}
    )
    c = _item("c", "two", "Title", "https://example.test/three").model_copy(
        update={"brief": "Second summary"}
    )
    d = _item("d", "two", "Title", "https://example.test/two").model_copy(
        update={"brief": "Second summary"}
    )
    kept, merged = without_repeats([a, b, c, d])
    assert [item.item_id for item in kept] == ["a"]
    assert merged == {"b": "a", "c": "a", "d": "a"}
