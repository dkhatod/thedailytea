"""The refusal diagnosis, its minimal reproduction, and the omission accounting.

The private snapshot would not compose: three editorial profiles refused with zero
pages. This file holds the reduced cases, so the reasoning is testable without the
private material.

Two findings, both reproduced here:

1. **A story whose last block is a subheading made the edition unprintable.** The
   "never end a page on a subheading" rule exists so a heading is not stranded from
   the text it introduces. At the end of an item there is no following text, so
   nothing can be stranded — but the rule fired anyway and every shape reported
   "printed nothing" for the tail. The scope is now `stranded_heading`: text must
   follow. A heading *with* text after it still refuses.
2. **An omitted-whole-item record defaults to the entire body.** When an experiment
   both prints a story and records it as wholly omitted, the coverage check counts
   every block twice and reports `repeated [...]`. That is an accounting mismatch,
   not a duplicated source block, and it is worth seeing fail on purpose.
"""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench.experiments import editorial_candidates as editorial
from composition_workbench.model import load_scenario
from composition_workbench.results import ExperimentResult, Omission, coverage_problems


def _scenario(tmp_path: Path, tail: str):
    para = lambda text: {"kind": "paragraph", "text": text}  # noqa: E731
    heading = lambda text: {"kind": "heading", "text": text}  # noqa: E731
    body = [para("The only paragraph of this story.")]
    if tail == "heading-only":
        body.append(heading("Where it ends"))
    elif tail == "heading-then-text":
        body.extend([heading("Where it turns"), para("And the text it introduces.")])
    data = {
        "schema": 1,
        "name": f"tail-{tail}",
        "blurb": "A refusal candidate.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["a", "b"]}],
            }
        ],
        "items": [
            {
                "id": "a",
                "title": "A short lead",
                "source": "X",
                "deck": "d",
                "byline": "b",
                "kind": "article",
                "body": [para("First paragraph of the lead."), para("Second paragraph.")],
            },
            {
                "id": "b",
                "title": "A story with a tail",
                "source": "X",
                "deck": "d",
                "byline": "b",
                "kind": "article",
                "body": body,
            },
        ],
    }
    path = tmp_path / f"{tail}.json"
    path.write_text(json.dumps(data))
    return load_scenario(path)


def test_a_story_ending_on_a_subheading_composes(tmp_path: Path) -> None:
    """Nothing can be stranded at the end of the source, so the edition prints."""
    scenario = _scenario(tmp_path, "heading-only")
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    assert result.status != "refused", result.warnings
    assert result.pages, "the edition must print"
    printed = [
        (segment.item_id, segment.block_start, segment.block_end)
        for page in result.pages
        for segment in page.segments
    ]
    assert any(item == "b" and end == 1 for item, _start, end in printed), (
        f"the final subheading must print with its story: {printed}"
    )


def test_a_subheading_with_text_after_it_still_refuses(tmp_path: Path) -> None:
    """The rule keeps its scope: a heading that introduces text is never stranded."""
    scenario = _scenario(tmp_path, "heading-then-text")
    profile = next(p for p in editorial.PROFILES if p.name == "editorial-calm")
    result = editorial.compose(scenario, profile)
    # Either it prints both blocks together, or it refuses and says why. What it must
    # never do is print the heading as the last block of a placement.
    if result.status == "refused":
        assert "No measured candidate can safely place the next source unit" in " ".join(
            result.warnings
        )
    else:
        for page in result.pages:
            for segment in page.segments:
                if segment.item_id == "b":
                    body = scenario.item("b").body
                    assert not editorial.stranded_heading(scenario.item("b"), segment.block_end), (
                        f"page {page.number} ends on a stranded heading"
                    )
                    assert len(body) > segment.block_end


def test_stranded_heading_is_about_text_that_follows() -> None:
    """The scope, stated directly: a heading is stranded only if the source continues."""
    para = {"kind": "paragraph", "text": "text"}
    heading = {"kind": "heading", "text": "subhead"}

    class FakeItem:
        body = (para, heading, heading, para)

    assert not editorial.stranded_heading(FakeItem, 0), "a paragraph is never stranded"
    assert editorial.stranded_heading(FakeItem, 1), "a heading with text after it is"
    assert editorial.stranded_heading(FakeItem, 2), "the next block is a heading, not text"
    assert not editorial.stranded_heading(FakeItem, 3), "the last block strands nothing"
    assert not editorial.stranded_heading(FakeItem, 99), "out of range is not a claim"


def test_a_whole_item_omission_defaults_to_the_whole_body() -> None:
    """The accounting fact behind `repeated [...]`: a whole-item omission is 0..N."""
    omission = Omission(item_id="x", code="cut_moved_for_space", detail="whole item")
    assert omission.indices(5) == [0, 1, 2, 3, 4]


def test_printing_a_story_and_omitting_it_wholly_is_reported(tmp_path: Path) -> None:
    """Not a duplicated source block: the same blocks counted twice by the checker."""
    scenario = _scenario(tmp_path, "heading-only")

    class Segment:
        item_id = "a"
        block_start = 0
        block_end = 1
        summary = False

    class Page:
        segments = (Segment(),)

    result = ExperimentResult(
        name="accounting",
        label="Accounting",
        caveat="A caveat.",
        pages=(Page(),),
        omissions=(Omission(item_id="a", code="cut_moved_for_space"),),
        warnings=(),
    )
    problems = coverage_problems(result, scenario)
    assert any("repeated [0, 1]" in problem for problem in problems), problems
    assert any("does not cover" in problem for problem in problems), problems
