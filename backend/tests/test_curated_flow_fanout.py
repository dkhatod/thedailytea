"""The fan-out seam and its deterministic collection: a fake executor drives the walk.

Tests never spawn a real pool. `PlainExecutor` runs a batch's tasks in reverse order and
places each result back at its input index, so a caller that depended on which child ran
first would red here; the walk must choose the same step, the same paper and the same caps
as the serial executor.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

import pytest

from app.curated.flow import candidate_walk, fill_ladder
from app.curated.flow.book import compose as compose_book
from app.curated.runtime import fanout
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact


class PlainExecutor:
    """A fake executor: runs every task (last first) and returns values in input order."""

    def __init__(self, width: int = 4) -> None:
        self.width = width
        self.batches: list[int] = []

    def map(self, tasks: Sequence[Callable[[], Any]]) -> list[Any]:
        items = list(tasks)
        self.batches.append(len(items))
        values: list[Any] = [None] * len(items)
        for index in reversed(range(len(items))):
            values[index] = items[index]()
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
    style_any: Any = None
    frame_any: Any = None
    cand_any: Any = object()
    serial = candidate_walk.best_at(
        style_any, style_any, {}, {}, frame_any, steps, cand_any, compose_at, cost
    )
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

    cast(Any, compose_at).batch = batch
    batched = candidate_walk.best_at(
        style_any, style_any, {}, {}, frame_any, steps, cand_any, compose_at, cost
    )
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

    monkeypatch.setattr(fill_ladder, "_fill_openings", openings)
    monkeypatch.setattr(fill_ladder, "_fill_kept", kept)
    caps_out: dict[str, int] = {}
    plan_any: Any = None
    style_any: Any = None
    paper_any: Any = Dummy({"body": object()})

    def run(executor) -> tuple[int, list[int], list[int]]:
        caps_out.clear()
        called: list[int] = []

        def again(caps: Mapping[str, int] | None) -> Any:
            end = int((caps or {"body": 0})["body"])
            called.append(end)
            return PagePlanStub(end)

        result: Any = fill_ladder._fill_settled(
            plan_any, style_any, {"body": 0}, paper_any, again, set(), executor=executor
        )
        caps, paper = result
        caps_out.update(caps)
        return int(paper.size), called, [int(caps["body"])]

    serial = run(fanout.SerialExecutor())
    fake_one = run(PlainExecutor(width=1))
    fake_two = run(PlainExecutor(width=2))

    def norm(out):
        return (out[0], sorted(out[1]), out[2])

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


def _settings(**overrides: Any) -> Any:
    from app.config import MIN_SECRETS_KEY_BYTES, Settings

    base: dict[str, Any] = {
        "database_url": "postgresql://user:pw@localhost:5432/dailytea",
        "secrets_key": "k" * MIN_SECRETS_KEY_BYTES,
        "_env_file": None,
    }
    return Settings(**{**base, **overrides})


def test_the_rung_is_the_capacity_table_with_no_env_or_setting(monkeypatch) -> None:
    """The default profile composes serially for the 350 MB frame budget.

    Reverting `_capacity_width` to `parents[3]` finds no harness table and returns serial.
    """
    monkeypatch.delenv(fanout.ENV, raising=False)
    monkeypatch.delenv("TDTOBS_PROFILE", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr("app.config.load_settings", lambda: _settings(compose_workers=0))
    assert fanout.resolve_width() == 1
    assert isinstance(fanout.executor(), fanout.SerialExecutor)


def test_a_settings_value_reaches_the_executor_and_env_overrides_it(monkeypatch) -> None:
    """A `.env`/`Settings` value reaches the executor through the app layer; env wins.

    The curated engine imports no app layer, so `app.compose_families.compose_workers()` reads
    Settings and hands the width in; the engine's own env rung still overrides it.
    """
    from app.compose_families import compose_workers

    monkeypatch.delenv(fanout.ENV, raising=False)
    monkeypatch.setattr("app.config.load_settings", lambda: _settings(compose_workers=3))
    assert compose_workers() == 3
    executor = fanout.executor(compose_workers())
    assert isinstance(executor, fanout.ProcessExecutor)
    assert executor.width == 3
    monkeypatch.setenv(fanout.ENV, "1")
    assert compose_workers() == 0
    assert fanout.resolve_width(compose_workers()) == 1
    assert isinstance(fanout.executor(compose_workers()), fanout.SerialExecutor)


def test_the_walk_serial_fallback_gives_the_same_paper_as_the_batch() -> None:
    """A direct caller's compose carries no `.batch`: the walk measures serially, same paper."""
    from app.curated.flow import settle
    from tests.curated_critic_fixture import FRAME, page, plan_of

    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    steps = (0.0, 0.5)
    paper = plan_of([page(1)])

    def compose_at(style, candidate, facts, cuts, frame, step):
        return paper.model_copy(update={"scale_step": step})

    def cost(drawn, step, style, frame):
        return abs(step - 0.5)  # 0.5 fills best

    def judge(_paper, _frame):
        return (1.0, 1.0, 1.0, 0.0, 1.0)

    def measure(compose):
        return settle.arrange.walked(
            style=style,
            plan=plan,
            facts=facts,
            cuts={},
            frame=FRAME,
            steps=steps,
            compose_at=compose,
            cost=cost,
            judge=judge,
        )

    serial = measure(compose_at)

    def batch(style, candidate, facts, cuts, frame, step_list, cost_fn):
        measured = [
            (one, compose_at(style, candidate, facts, cuts, frame, one)) for one in step_list
        ]
        charges = [(one, cost_fn(drawn, one, style, frame)) for one, drawn in measured]
        winner = min(step_list, key=dict(charges).__getitem__)
        return charges, dict(measured)[winner], winner, dict(charges)[winner]

    cast(Any, compose_at).batch = batch
    batched = measure(compose_at)
    assert serial.step == batched.step == 0.5
    assert serial.paper.model_dump_json() == batched.paper.model_dump_json()


class FakeConnection:
    """A scripted parent pipe end: answers `poll`, then a payload or EOF."""

    def __init__(self, payload: Any = None, *, ready: bool = True, eof: bool = False) -> None:
        self.payload = payload
        self.ready = ready
        self.eof = eof
        self.closed = False
        self.polls: list[float] = []

    def poll(self, timeout: float) -> bool:
        self.polls.append(timeout)
        return self.ready

    def recv(self) -> Any:
        if self.eof:
            raise EOFError
        return self.payload

    def close(self) -> None:
        self.closed = True


class FakeProcess:
    """A scripted child: records every join, is_alive and terminate call."""

    def __init__(self, log: list[str], *, alive: bool = False) -> None:
        self.log = log
        self.alive = alive
        self.daemon = False
        self.started = False

    def start(self) -> None:
        self.started = True

    def join(self, timeout: float | None = None) -> None:
        self.log.append("join")

    def is_alive(self) -> bool:
        self.log.append("is_alive")
        return self.alive

    def terminate(self) -> None:
        self.log.append("terminate")
        self.alive = False


class FakeContext:
    """A fork context whose pipes and children are scripted, so `map` runs without a pool."""

    def __init__(self, pipes: list[tuple[Any, Any]], processes: list[FakeProcess]) -> None:
        self.pipes = pipes
        self.processes = processes
        self.daemons: list[bool] = []
        self.made: list[FakeConnection] = []

    def Pipe(self, duplex: bool = False) -> tuple[Any, Any]:
        parent, child = self.pipes.pop(0)
        self.made.append(parent)
        return parent, child

    def Process(self, *, target: Any, args: Any, daemon: bool = False) -> FakeProcess:
        self.daemons.append(daemon)
        return self.processes.pop(0)


def _fake_context(payloads: list[Any], log: list[str], *, alive: bool = False) -> FakeContext:
    pipes = [(FakeConnection(payload), FakeConnection()) for payload in payloads]
    processes = [FakeProcess(log, alive=alive) for _ in payloads]
    return FakeContext(pipes, processes)


def test_the_index_mapping_places_out_of_order_arrivals_at_their_input_index() -> None:
    indices = fanout.slice_indices(7, 3)
    assert indices == [[0, 3, 6], [1, 4], [2, 5]]
    values = [[one * 10 for one in chunk] for chunk in indices]
    arrivals = [(indices[2], values[2]), (indices[0], values[0]), (indices[1], values[1])]
    assert fanout.place(arrivals, 7) == [one * 10 for one in range(7)]


def test_reap_joins_then_terminates_and_joins_a_live_child() -> None:
    log: list[str] = []
    done, stuck = FakeProcess(log, alive=False), FakeProcess(log, alive=True)
    fanout.reap([done, stuck], timeout=1.0)
    assert log == ["join", "is_alive", "join", "is_alive", "terminate", "join"], log


def test_the_process_executor_returns_input_order_and_reaps_daemons(monkeypatch) -> None:
    indices = fanout.slice_indices(7, 3)
    payloads = [("ok", [one * 10 for one in chunk]) for chunk in indices]
    log: list[str] = []
    context = _fake_context(payloads, log)
    monkeypatch.setattr(fanout.mp, "get_context", lambda _name: context)
    executor = fanout.ProcessExecutor(width=3, timeout=0.5)
    assert executor.map([lambda: None for _ in range(7)]) == [one * 10 for one in range(7)]
    assert context.daemons == [True, True, True]
    assert log == ["join", "is_alive"] * 3, log


def test_a_hung_child_times_out_and_the_cleanup_still_reaps(monkeypatch) -> None:
    log: list[str] = []
    context = _fake_context([("ok", [0]), ("ok", [1])], log, alive=True)
    first = context.pipes[0][0]
    first.ready = False
    monkeypatch.setattr(fanout.mp, "get_context", lambda _name: context)
    executor = fanout.ProcessExecutor(width=2, timeout=0.5)
    with pytest.raises(TimeoutError):
        executor.map([lambda: 0, lambda: 1])
    assert first.polls == [0.5]
    assert log.count("terminate") == 2, log
    assert all(one.closed for one in context.made)


def test_a_child_exit_raises_and_still_reaps(monkeypatch) -> None:
    log: list[str] = []
    context = _fake_context([("ok", [0]), ("ok", [1])], log)
    eof = context.pipes[0][0]
    eof.eof = True
    monkeypatch.setattr(fanout.mp, "get_context", lambda _name: context)
    executor = fanout.ProcessExecutor(width=2)
    with pytest.raises(RuntimeError, match="exited without a result"):
        executor.map([lambda: 0, lambda: 1])
    assert eof.closed
    assert context.made[0] is eof
    assert log == ["join", "is_alive"] * 2, log


def test_arrange_identity_is_asked_once_per_request(monkeypatch) -> None:
    from app.curated.flow.choices import Candidate
    from app.curated.runtime import memo as memo_mod

    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    calls: list[int] = []
    real = Candidate.identity

    def counting(self: Any) -> str:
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


def test_width_invariance_is_an_invariant_for_the_walk() -> None:
    """A3: widths 1/2/4/8 produce identical paper bytes on the same fixture.

    The deterministic-winner rule: children are collected by input index, never by
    completion, so the printed paper cannot depend on which worker finished first.
    """
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}

    def compose(executor: Any) -> str:
        return compose_book(
            style=style,
            plan=plan,
            facts=facts,
            frame_id="a4",
            judge=None,
            strict=True,
            executor=executor,
        ).model_dump_json()

    serial = compose(fanout.SerialExecutor())
    for width in (1, 2, 4, 8):
        assert compose(PlainExecutor(width=width)) == serial, f"width {width} moved the paper"
