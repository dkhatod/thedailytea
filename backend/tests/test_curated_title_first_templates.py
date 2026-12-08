"""The title leads beside a picture in every magazine notice row."""

import json
from pathlib import Path


def test_notice_rows_put_the_title_before_the_picture() -> None:
    blocks = json.loads(
        (Path(__file__).parents[1] / "app/curated/styles/magazine/blocks.json").read_text()
    )["blocks"]
    for name in (
        "notice-episode",
        "notice-video",
        "notice-album",
        "notice-episode-cell",
        "notice-album-cell",
    ):
        row = blocks[name]["primitives"][0]
        assert row["type"] == "row"
        assert row["children"][0]["type"] == "stack", name
        assert row["children"][0]["children"][0].get("text") == "{item.title}", name
        assert row["children"][1]["type"] == "picture", name
