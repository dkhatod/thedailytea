"""The fan-out seam and its deterministic collection: a fake executor drives the walk.

Tests never spawn a real pool. `PlainExecutor` runs a batch's tasks in reverse order and
places each result back at its input index, so a caller that depended on which child ran
first would red here; the walk must choose the same step, the same paper and the same caps
as the serial executor.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from app.curated import fanout
from app.curated.flow import arrange, search, settle_ends
from app.curated.flow.book import compose as compose_book
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact


class PlainExecutor:
    """A fake executor: runs every task (last first) and returns values in input order."""

    def __init__(self, width: int = 4) -> None:
        self.width = width
        self.batches: list[int] = []

    def map(self, tasks):
        tasks = list(tasks)
        self.batches.append(len(tasks))
        values = [None] * len(tasks)
        for index in reversed(range(len(tasks))):
            values[index] = tasks[index]()
        return values


def test_the_scale_walk_batches_steps_and_keeps_the_styles_order() -> None:
    steps = (0.0, 0.5, -0.5)
    made: list[float] = []

    def compose_at(style, candidate, facts, cuts, frame, step):
        made.append(step)
        return step  # the "paper" is the step that made it

    def cost(paper, step, style, frame):
        return abs(step - 0.5)  # 0.5 fills best

    fake = PlainExecutor()
    serial = search.best_at(
        None, None, {}, {}, None, steps, object(), compose_at, cost
    )  # type: ignore[arg-type]
    made.clear()

    def batch(style, candidate, facts, cuts, frame, step_list, cost_fn):
        chunks = [list(step_list)]
        def measure(chunk):
            out = []
            for step in chunk:
                paper = compose_at(style, candidate, facts, cuts, frame, step)
                out.append((step, paper, cost_fn(paper, step, style, frame)))
            return out

        measured = fake.map([(lambda chunk=chunk: measure(chunk)) for chunk in chunks])[0]
        charges = [(step, charged) for step, _paper, charged in measured]
        chosen = measured[0]
        for row in measured:
            if row[2] < chosen[2]:
                chosen = row
        return charges, chosen[1], chosen[0], chosen[2]

    setattr(compose_at, "batch", batch)
    batched = search.best_at(
        None, None, {}, {}, None, steps, object(), compose_at, cost
    )  # type: ignore[arg-type]
    assert serial == batched == (0.5, 0.5)
    assert fake.batches == [1], "one batch carried every step"
    assert sorted(made) == sorted(steps), "every step was composed once"


def test_a_composed_frame_is_byte_identical_through_the_fan_out_seam() -> None:
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    serial = compose_book(
        style=style, plan=plan, facts=facts, frame_id="a4", judge=None, strict=True
    )
    fake = PlainExecutor(width=4)
    batched = compose_book(
        style=style,
        plan=plan,
        facts=facts,
        frame_id="a4",
        judge=None,
        strict=True,
        executor=fake,
    )
    assert batched.model_dump_json() == serial.model_dump_json()
    assert fake.batches, "the walk's scale steps took the batch seam"


def test_the_fill_ladder_keeps_the_serial_early_cut_and_the_same_caps(monkeypatch) -> None:
    plans: dict[int, PagePlanStub] = {}

    class PagePlanStub:
        def __init__(self, size: int) -> None:
            self.size = size

    @dataclasses.dataclass
    class Dummy:
        printed_bodies: dict[str, Any] = dataclasses.field(default_factory=dict)

    def openings(style, paper, tried):
        return {} if tried else {"body": [1, 2, 3, 4]}

    shares = {1: 0.40, 2: 0.95, 3: 0.99, 4: 0.99}

    def kept(plan, before, after, moves, style):
        return shares[after.size]

    monkeypatch.setattr(settle_ends, "_fill_openings", openings)
    monkeypatch.setattr(settle_ends, "_fill_kept", kept)
    caps_out: dict[str, int] = {}

    def run(executor) -> tuple[int, list[int], list[int]]:
        caps_out.clear()
        called: list[int] = []

        def again(caps):
            end = int(caps["body"])
            called.append(end)
            return PagePlanStub(end)  # type: ignore[return-value]

        caps, paper = settle_ends._fill_settled(
            None,  # type: ignore[arg-type]
            None,  # type: ignore[arg-type]
            {"body": 0},
            Dummy({"body": object()}),  # type: ignore[arg-type]
            again,
            set(),
            executor=executor,
        )
        caps_out.update(caps)
        return paper.size, called, [caps["body"]]  # type: ignore[attr-defined]

    serial = run(fanout.SerialExecutor())
    fake_one = run(PlainExecutor(width=1))
    fake_two = run(PlainExecutor(width=2))
    norm = lambda out: (out[0], sorted(out[1]), out[2])
    assert norm(serial) == norm(fake_one) == norm(fake_two), "the width cannot move the ladder"
    chosen, called, caps = fake_two
    assert chosen == caps[0] == 2, "the rung that first reached the target won"
    assert sorted(called) == [1, 2], "the window after the target rung is never composed"


def test_the_width_is_the_configured_rung_and_serial_at_one(monkeypatch) -> None:
    monkeypatch.setenv(fanout.ENV, "3")
    assert fanout.resolve_width() == 3
    monkeypatch.setenv(fanout.ENV, "99")
    assert fanout.resolve_width() == fanout.MAX_WORKERS
    assert fanout.resolve_width(1) == 1
    monkeypatch.setenv(fanout.ENV, "1")
    assert isinstance(fanout.executor(), fanout.SerialExecutor)
    # A single task never forks, even under a wide executor.
    wide = fanout.ProcessExecutor(width=4)
    assert wide.map([lambda: 7]) == [7]
    assert isinstance(fanout.SerialExecutor().map([lambda: 1, lambda: 2]), list)


def test_arrange_identity_is_asked_once_per_request(monkeypatch) -> None:
    from app.curated.flow import memo as memo_mod
    from app.curated.flow.choices import Candidate

    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    calls: list[int] = []
    real = Candidate.identity

    def counting(self):  # type: ignore[no-untyped-def]
        calls.append(1)
        return real(self)

    monkeypatch.setattr(Candidate, "identity", counting)
    first = Candidate({}, {}, {}, plan)
    second = Candidate({"news": "brief_band"}, {}, {}, plan)
    with memo_mod.use_memo() as memo:
        one = memo.identity_for(first)
        assert memo.identity_for(first) == one
        assert memo.identity_for(second) != one
        assert len(calls) == 2
