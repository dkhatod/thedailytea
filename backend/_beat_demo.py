# ruff: noqa: T201
"""Compose a beat edition with the north-star materials; dump the reader PagePlan."""

import json
import sys
from pathlib import Path

sys.path.insert(0, "tests")

from app.curated.contracts.facts import BodyBlock
from app.curated.flow import book
from tests.curated_editor_fixtures import drawn_picture
from tests.curated_fixture import EDITIONS, load_editions
from tests.test_curated_scale import (
    facts as fixture_facts,
)
from tests.test_curated_scale import (
    frame as scale_frame,
)
from tests.test_curated_scale import (
    style as scale_style,
)
from tests.test_immersive_beat import _palette, beat_style

editorial = next(e for e in load_editions() if e.edition_id == EDITIONS["morning"])
source = dict(fixture_facts())

# Lead: two pictures (opener stays in stream; the tall coast is the over-lead candidate).
story = fixture_facts()[editorial.lead]
opener = BodyBlock(
    kind="image",
    picture=drawn_picture(url="/beat/bleed-hero-awake.jpg", aspect="3:2", size=(1280, 853)),
)
coast = BodyBlock(
    kind="image",
    picture=drawn_picture(url="/beat/plate-hero-coast.jpg", aspect="3:4", size=(1600, 2125)),
)
item = story.model_copy(update={"body": (*story.body[:4], opener, coast, *story.body[4:])})
source[item.item_id] = item

# Later story: a tall duet still (over-lead) + the dark poster (dedicated dark-room leaf).
later_id = next(one for one in editorial.order if one != editorial.lead)
later = fixture_facts()[later_id]
twin = BodyBlock(
    kind="image",
    picture=drawn_picture(url="/beat/duet-hero-forget.jpg", aspect="3:4", size=(1456, 2014)),
)
dark_pic = drawn_picture(url="/beat/plate-hero-20min-songs.jpg", aspect="16:19", size=(1600, 1908))
dark_facts = dark_pic.facts.model_copy(update={"palette": _palette("#0a1420")})
dark_leaf = BodyBlock(kind="image", picture=dark_pic.model_copy(update={"facts": dark_facts}))
later_item = later.model_copy(update={"body": (*later.body[:2], twin, dark_leaf, *later.body[2:])})
source[later_item.item_id] = later_item

style = scale_style().model_copy(update={"beat": beat_style(page_fill_min=0.84)})
plan = book._compose_at(style, editorial, source, book.cuts_for(style), scale_frame(), 0)

data = json.loads(plan.model_dump_json())
out = Path(__file__).resolve().parents[1] / "frontend/src/lib/curated/fixtures/beat-demo.json"
with out.open("w", encoding="utf-8") as f:
    f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

# Report what the beat decided.
finds = [f for f in data.get("findings", []) if "beat" in str(f.get("code", ""))]
print("wrote", out, "pages:", len(data.get("pages", [])))
print("beat findings:", json.dumps(finds, indent=1)[:1200])
# Per-page: role, stock, palette paper, picture primitives.
for p in data.get("pages", []):
    pics = [pr for pr in p.get("primitives", []) if pr.get("type") == "picture"]
    pal = p.get("palette") or {}
    print(
        f"  p{p.get('n')} role={p.get('role')} stock={p.get('stock')} "
        f"paper={pal.get('paper')} pics={len(pics)}"
    )
