"""A large no-database pool remains fully accounted for by the editor."""

import tracemalloc
from datetime import date
from time import perf_counter

from app.curated.editor import Edition, edit
from app.curated.facts import build_facts
from tests.test_curated_editor_corpus import _placed
from tests.test_curated_facts import substack, version


def test_ten_thousand_sources(capsys) -> None:
    payload = substack(body=[{"kind": "paragraph", "text": "A short published report."}])
    pool = [
        build_facts(
            version("substack", payload, item_id=f"i{n}", version_id=f"v{n}", source_id=f"s{n}")
        )
        for n in range(10_000)
    ]
    edition = Edition(
        edition_id="scale",
        date=date(2026, 11, 13),
        pool=pool,
        reader_name="Reader",
        facts_version="test",
        source_desks={},
    )
    tracemalloc.start()
    start = perf_counter()
    plan = edit(edition)
    elapsed = perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"editor: {elapsed:.2f}s, traced peak: {peak / 1024 / 1024:.1f} MiB")
    placed = _placed(plan)
    assert len(placed) == 10_000
    assert len(set(placed)) == 10_000
    assert set(placed) == {item.item_id for item in pool}
