"""A page's slack record follows the final page-end furniture, not the old pour."""

from tests.test_curated_page_end import FOOT, _closes, _closing_paper, _line


def test_page_end_records_its_final_slack() -> None:
    mark = _line(x_px=414, y_px=200, w_px=306, h_px=200, group="body:4", mark=True)
    other = _line(x_px=74, y_px=440, w_px=306, h_px=60, group="body:2")
    page = _closes(_closing_paper(mark, other)).pages[0]
    deepest = max(p.y_px + p.h_px for p in page.primitives if p.role not in ("folio", "masthead"))
    assert page.slack_px == max(0, FOOT - deepest)
