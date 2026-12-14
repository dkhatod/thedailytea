"""No engine line names a desk: a desk is style data, never a branch in the engine.

The whole family the gap table lists — `desk_id == "watching"`, `desk == "news"`, the
`lead_desks` default, the page names, the colophon, the membership and geometry census — is one
rule: a desk name may live in a style row and nowhere in the engine (G2-G5, G15). The check reads
the source, so a new branch is refused by name and line, not by review.

It lives apart from the desk-composition oracles (`test_curated_page_compositions.py`) because it
is a source lint, not a night's paper: it needs no corpus and costs 0.03 s.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_engine_line_names_a_desk() -> None:
    """No engine module compares against a desk id literal: a desk is style data."""
    engine = ROOT / "backend" / "app" / "curated"
    names = ("news", "local", "watching", "youtube", "listening", "anime", "long_reads", "more")
    pattern = re.compile(
        r"(desk_id|desk|desk\.id|section)\s*(==|!=|\.startswith|\.endswith|\bin\b)\s*"
        r"[\(\[]?\s*[\"'](" + "|".join(names) + r")[\"']"
    )
    offenders: list[str] = []
    for folder in ("flow", "editor", "critic", "contracts"):
        for path in sorted((engine / folder).rglob("*.py")):
            for number, line in enumerate(path.read_text().splitlines(), start=1):
                if pattern.search(line):
                    offenders.append(f"{path.relative_to(engine)}:{number}: {line.strip()}")
    assert not offenders, "an engine line names a desk: " + "; ".join(offenders)
