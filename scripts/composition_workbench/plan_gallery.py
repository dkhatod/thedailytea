"""Build the review gallery's ledger table from the artifacts, and refuse bad folios.

The gallery is the surface presented as proof, so its numbers must come from the editions
themselves. A table typed by hand can drift one page out and still look like evidence.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DASH = "\u2013"


def _check(artifact: dict, label: str) -> int:
    """Every folio a story claims must exist in this edition."""
    pages = len(artifact["pages"])
    for story in artifact["ledger"]["stories"]:
        for folio in story["folios"]:
            if not 1 <= int(folio) <= pages:
                raise ValueError(
                    f"{label}: story {story['item']} claims folio {folio}, "
                    f"but the edition has {pages} pages"
                )
    return pages


def ledger_table(artifacts: dict[str, dict]) -> str:
    """A table of blocks, pictures and page ranges, taken from the artifacts themselves."""
    if not artifacts:
        raise ValueError("no artifacts to tabulate")
    labels = list(artifacts)
    for label in labels:
        _check(artifacts[label], label)
    primary = artifacts[labels[0]]
    rows: list[str] = []
    for index, story in enumerate(primary["ledger"]["stories"]):
        cells = [
            f"<td>{story['title']}</td>",
            f"<td>{story['blocks_printed']}/{story['blocks_total']} · "
            f"{'in order' if story['printed_order'] else '<b>out of order</b>'}</td>",
            f"<td>{story['pictures_printed']}/{story['pictures_total']}</td>",
        ]
        for label in labels:
            other = artifacts[label]["ledger"]["stories"][index]
            folios = other["folios"]
            cells.append(
                f"<td>{folios[0]}{DASH}{folios[-1]} ({len(folios)})"
                f" · {other['blocks_printed']}/{other['blocks_total']}</td>"
            )
        rows.append("<tr>" + "".join(cells) + "</tr>")
    head = "".join(f"<th>{label}</th>" for label in labels)
    return (
        "<table><tr><th>story</th><th>blocks printed / total</th><th>pictures</th>"
        f"{head}</tr>" + "".join(rows) + "</table>"
    )


def summary(artifacts: dict[str, dict]) -> str:
    """One line per edition: pages, measurement rows, status and hash."""
    lines = []
    for label, artifact in artifacts.items():
        measured = artifact.get("measured") or []
        status = artifact.get("status", "unmeasured")
        lines.append(
            f"{label}: {len(artifact['pages'])} pages · {len(measured)} measured rows · "
            f"{status} · hash {artifact['provenance']['edition_hash'][:12]}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", default="harness-local/review")
    parser.add_argument("--index", default=None)
    args = parser.parse_args(argv)
    review = Path(args.review)
    artifacts: dict[str, dict] = {}
    for stem, label in [
        ("plan-a4", "A4 · contents first"),
        ("plan-a4-direct", "A4 · lead first"),
        ("plan-phone", "phone · contents first"),
        ("plan-phone-direct", "phone · lead first"),
        ("plan-a4-lead", "A4 · lead first + index at back"),
        ("plan-phone-lead", "phone · lead first + index at back"),
    ]:
        path = review / f"{stem}.json"
        if path.exists():
            artifacts[label] = json.loads(path.read_text())
    table = ledger_table(artifacts)
    print(summary(artifacts))
    index = Path(args.index) if args.index else review / "index.html"
    if index.exists():
        text = index.read_text()
        start = "<!-- ledger:start -->"
        end = "<!-- ledger:end -->"
        if start in text and end in text:
            head, rest = text.split(start, 1)
            _, tail = rest.split(end, 1)
            index.write_text(head + start + table + end + tail)
            print(f"wrote ledger table into {index}")
    (review / "ledger.html").write_text(
        f'<!doctype html><meta charset="utf-8"><title>Ledger</title>{table}'
    )


if __name__ == "__main__":
    main()
