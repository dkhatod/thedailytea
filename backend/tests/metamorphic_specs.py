"""Seeded material and shared accounting for the metamorphic relations.

The unit tests pin one paper at a time; the metamorphic tests pin *relations*
between papers. Both relation modules — `test_composition_metamorphic.py`
(the paper's shape: ceiling, conservation, stated cuts, determinism,
monotonicity, truncated tails) and `test_composition_order.py` (order,
linkage and page legality) — feed material through the real walk (`place` /
`solve` / `_place_once`, the same entry points as `test_layout_pages.py`)
from this one module, so the shapes and the conservation check exist once.

Material comes in two flavours, both reproducible:

- `synthetic_paper` / `seeded_rng`: `random.Random` with fixed seeds, sized
  randomly so papers overflow budgets and split stories across pages. Item
  ids come from the seeded RNG, never `uuid4`.
- `paper_specs` / `biased_paper_specs` + `build_paper`: Hypothesis (a dev
  dependency in the root `pyproject.toml`) draws a small spec — word counts,
  furniture flags, blocks per section, pages per section — and `build_paper`
  turns it into the same Section/Block/BlockItem shapes with sequential ids,
  so a failure prints a small spec instead of 128 random bits.

`assert_conservation` is the shared accounting every relation reuses: an
offered item is placed (possibly in parts) or cut, exactly once, and a
partial cut names the section and block its parts print in.
"""

from __future__ import annotations

import dataclasses
import random
import uuid
from collections import Counter

from hypothesis import strategies as st

from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.plan import _place_once
from app.composition.typography import TypeSpec

SPEC = TypeSpec()
GEOM = PageGeometry()
WORDS = ["harbour", "council", "budget", "transit", "report", "residents"]


def seeded_rng(seed: int) -> random.Random:
    """Seeded, reproducible material — never cryptographic randomness."""
    return random.Random(seed)  # noqa: S311


def prose(words: int) -> str:
    return " ".join(WORDS[i % len(WORDS)] for i in range(words))


def synthetic_paper(
    rng: random.Random, *, n_sections: int | None = None
) -> tuple[list[Section], list[list[int]], list[uuid.UUID]]:
    """Seeded synthetic material: sections of blocks of story items.

    The shape mirrors `_story` in `test_layout_pages.py` (paragraph dicts,
    headline furniture), sized randomly so papers overflow budgets and split
    stories across pages. Item ids come from the seeded RNG, never uuid4.
    """
    count = n_sections or rng.randint(1, 3)
    sections: list[Section] = []
    offered: list[uuid.UUID] = []
    for si in range(count):
        blocks: list[Block] = []
        for bi in range(rng.randint(1, 3)):
            items: list[BlockItem] = []
            for _ in range(rng.randint(1, 6)):
                word_counts = [
                    rng.choice([10, 20, 30, 45, 60, 90, 130]) for _ in range(rng.randint(1, 4))
                ]
                body = tuple({"kind": "paragraph", "text": prose(n)} for n in word_counts)
                item = BlockItem(
                    item_version_id=uuid.UUID(int=rng.getrandbits(128)),
                    text="\n".join(block["text"] for block in body),
                    blocks=body,
                    title="A headline here" if rng.random() < 0.7 else None,
                    summary="A summary line" if rng.random() < 0.5 else None,
                    byline="A Reporter" if rng.random() < 0.5 else None,
                    source="The Wire",
                )
                items.append(item)
                offered.append(item.item_version_id)
            blocks.append(Block(key=f"s{si}b{bi}", items=tuple(items)))
        sections.append(Section(key=f"s{si}", pages=rng.choice([1, 2, None]), blocks=tuple(blocks)))
    spans = [[GEOM.columns] * len(section.blocks) for section in sections]
    return sections, spans, offered


# Hypothesis material mirrors `synthetic_paper`'s ranges. `build_paper` turns a drawn
# spec into the same Section/Block/BlockItem shapes, with sequential ids so a
# failure prints a small spec instead of 128 random bits.
_item_spec = st.tuples(
    st.lists(st.sampled_from((10, 20, 30, 45, 60, 90, 130)), min_size=1, max_size=4),
    st.booleans(),
    st.booleans(),
    st.booleans(),
)
_block_spec = st.lists(_item_spec, min_size=1, max_size=6)
_section_spec = st.tuples(
    st.sampled_from((1, 2, None)),
    st.lists(_block_spec, min_size=1, max_size=3),
)
paper_specs = st.lists(_section_spec, min_size=1, max_size=3)
# The linkage relation needs a neighbouring block to print first while a
# tail drains at section end (seed=1014), so its papers bias to >=2 blocks.
_biased_section_spec = st.tuples(
    st.sampled_from((1, 2, None)),
    st.lists(_block_spec, min_size=2, max_size=3),
)
biased_paper_specs = st.lists(_biased_section_spec, min_size=1, max_size=3)


def build_paper(spec) -> tuple[list[Section], list[list[int]], list[uuid.UUID]]:
    """`synthetic_paper`'s shapes from a Hypothesis spec, ids `UUID(int=n)` from 1."""
    sections: list[Section] = []
    offered: list[uuid.UUID] = []
    serial = 0
    for si, (pages, block_specs) in enumerate(spec):
        blocks: list[Block] = []
        for bi, item_specs in enumerate(block_specs):
            items: list[BlockItem] = []
            for word_counts, has_title, has_summary, has_byline in item_specs:
                serial += 1
                body = tuple({"kind": "paragraph", "text": prose(n)} for n in word_counts)
                items.append(
                    BlockItem(
                        item_version_id=uuid.UUID(int=serial),
                        text="\n".join(paragraph["text"] for paragraph in body),
                        blocks=body,
                        title="A headline here" if has_title else None,
                        summary="A summary line" if has_summary else None,
                        byline="A Reporter" if has_byline else None,
                        source="The Wire",
                    )
                )
                offered.append(items[-1].item_version_id)
            blocks.append(Block(key=f"s{si}b{bi}", items=tuple(items)))
        sections.append(Section(key=f"s{si}", pages=pages, blocks=tuple(blocks)))
    spans = [[GEOM.columns] * len(section.blocks) for section in sections]
    return sections, spans, offered


def place_paper(sections: list[Section], spans: list[list[int]]):
    return place(sections=sections, geometry=GEOM, type_spec=SPEC, spans=spans, masthead=True)


def place_once_at(sections: list[Section], spans: list[list[int]], *, ceiling: int):
    """The raw walk at a ceiling, before `place` refuses a partial paper."""
    return _place_once(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=spans,
        masthead=True,
        timezone=None,
        overflow=False,
        inside_rows=0,
    )


def dynamic_sections(sections: list[Section]) -> list[Section]:
    return [dataclasses.replace(section, pages=None) for section in sections]


def assert_conservation(plan, offered: list[uuid.UUID], *, where: str) -> None:
    placed = {p.item_version_id for p in plan.placements}
    dropped = set(plan.dropped)
    assert not placed & dropped, f"{where}: an item is both placed and dropped"
    assert placed | dropped == set(offered), (
        f"{where}: {len(set(offered) - placed - dropped)} offered items vanished, "
        f"{len((placed | dropped) - set(offered))} uninvited items appeared"
    )
    assert len(plan.dropped) == len(dropped), f"{where}: an item is dropped twice"
    cut_counts = Counter(cut.item_version_id for cut in plan.cuts if not cut.params.get("partial"))
    for item_id in dropped:
        assert cut_counts[item_id] == 1, f"{where}: dropped item has {cut_counts[item_id]} cuts"
    for cut in plan.cuts:
        if cut.params.get("partial"):
            assert cut.item_version_id in placed, f"{where}: partial cut never printed"
            # The cut names the very section/block its placements print in, so
            # the Left out page attributes the loss to the unit that stopped.
            first = next(p for p in plan.placements if p.item_version_id == cut.item_version_id)
            assert cut.params.get("section") == first.section_key, f"{where}: {cut.params}"
            assert cut.params.get("block") == first.block_key, f"{where}: {cut.params}"
        else:
            assert cut.item_version_id not in placed, f"{where}: cut item also printed in full"
