"""The board asks the owner; the verdict comes back as data.

The board is the instrument the overhaul is judged by, so its own two promises are
tested here: it writes a page that opens every candidate at the page the critic
blames, and it reads a verdict back only when the owner actually gave one. A board
that silently drops an empty verdict is right; a board that invents one is not.
"""

import json
from pathlib import Path

import pytest
from composition_workbench.experimental import board, critique, designers, look
from composition_workbench.model import load_scenario

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
LOOKS = Path(__file__).resolve().parents[1] / "looks"


@pytest.fixture(scope="module")
def cards(tmp_path_factory):
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    out = tmp_path_factory.mktemp("board")
    built = board.assemble(
        scenario,
        out,
        artists=(look.load(LOOKS / "book-quiet.toml"),),
        stances=(designers.of("daily"),),
    )
    return out, built, scenario


def test_a_card_opens_at_the_page_the_critic_blames(cards) -> None:
    out, built, _scenario = cards
    assert built, "the harbour issue should compose at least one candidate"
    card = built[0]
    assert card.worst is not None
    assert card.accused == card.worst.pages[0]
    assert (out / card.page_dir / f"read-{card.accused}.html").is_file()


def test_the_board_names_the_story_it_blames(cards) -> None:
    _out, built, scenario = cards
    card = built[0]
    assert card.verdict.faults, "a composed paper should earn at least one claim"
    titles = {item.title for item in scenario.items.values()}
    naming = [fault for fault in card.verdict.faults if any(t in fault.sentence for t in titles)]
    assert naming, [fault.sentence for fault in card.verdict.faults]


def test_the_board_writes_a_page_and_a_verdict_stub(cards) -> None:
    out, built, _scenario = cards
    board_file = board.render(built, out, title="test board", corpus="harbour-issue")
    assert board_file.is_file()
    page = board_file.read_text()
    assert "the critic says" in page
    assert f"{built[0].page_dir}/read-{built[0].accused}.html" in page
    stub = next(out.glob("verdicts-*.json"))
    data = json.loads(stub.read_text())
    assert set(data["candidates"]) == {card.name for card in built}
    assert all(value["verdict"] == "" for value in data["candidates"].values())


def test_an_empty_verdict_is_not_a_verdict(tmp_path) -> None:
    path = tmp_path / "verdicts.json"
    path.write_text(
        json.dumps(
            {
                "candidates": {
                    "a": {"verdict": "keep", "note": "the close works", "candidate": "a"},
                    "b": {"verdict": "", "note": "not sure yet", "candidate": "b"},
                }
            }
        )
    )
    verdicts = board.read_verdicts(path)
    assert verdicts == {"a": {"verdict": "keep", "note": "the close works"}}


def test_the_rank_order_is_the_readers_order(cards) -> None:
    _out, built, _scenario = cards
    ranked = critique.rank(tuple(card.verdict for card in built))
    assert list(ranked) == sorted(ranked, key=lambda c: (-c.score, c.name))


def test_the_slug_is_a_filename(tmp_path) -> None:
    assert board.slug("book-quiet/daily") == "book-quiet-daily"
    assert "/" not in board.slug("a/b c")
    assert board.slug("Ünder Hand") == "nder-hand"
