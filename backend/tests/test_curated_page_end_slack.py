"""A page's slack record follows the final page-end furniture, not the old pour."""

from tests.curated_fixture.semantic import page_identities, slack_mismatches
from tests.test_curated_page_end import STYLE, _closes, _closing_paper, _line


def test_page_end_records_its_final_slack() -> None:
    mark = _line(x_px=414, y_px=200, w_px=306, h_px=200, group="body:4", mark=True)
    other = _line(x_px=74, y_px=440, w_px=306, h_px=60, group="body:2")
    plan = _closes(_closing_paper(mark, other))
    assert page_identities(plan)["body#1"].role == "body"
    assert not slack_mismatches(plan, STYLE, tolerance=0, air=True, last=True)
