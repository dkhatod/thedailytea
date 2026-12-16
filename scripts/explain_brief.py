"""The page `make explain` prints with no question asked, and the `--map` door back to the map.

The map is 17 KB — 96 % of every instrument byte a lane pays for — and a reader who opens it is
nearly always grepping for one count or one exit code. So the default carries the counts, the four
exit codes and a named query, and `ARGS=--map` prints the whole page byte for byte.

The renderers stay in `explain.py`, which owns the catalogue and sits at its 503-line ceiling: this
module only chooses between the pages, and `main` hands it the two renderers as arguments, so the
import runs one way and nothing here can drift from the catalogue it describes.

A count is not restated here. `Census.line()` and the gate tuple are the one owner of "how many",
because a second copy of a count is a second answer to the same question.
"""

from __future__ import annotations

from collections.abc import Callable

import explain_gates  # pyrefly: ignore[missing-import]

Map = Callable[[], str]
Census = Callable[[], tuple[int, str]]


def render(map_text: str, census: str) -> str:
    """The whole page: the map, then the census of the catalogue. Today's default, unchanged."""
    return f"{map_text}\n{census}"


def render_brief(census: str) -> str:
    """The counts, the four exit codes, and the two ways to ask a real question. Under 400 bytes.

    `census` is `render_census()[1]`, whose second line already carries the target, alias and
    declared-non-gate counts; only the gate total is prepended, so no number has two owners.
    """
    counted = next((line[2:] for line in census.splitlines() if "make targets" in line), "")
    counted = counted.split(" - the last number")[0].split("; ")[-1]
    lines = [
        "# explain: what a red gate is for, and the smallest honest fix",
        f"# {len(explain_gates.GATES)} gates · {counted}",
        "# exit: 0 explained · 1 log with no signature · 2 unknown id · 3 a gate names no decision",
        "# the full map: make explain ARGS=--map · one gate: make explain ARGS=<gate-id>"
        ' · one log: ARGS="--from-log <path>"',
    ]
    return "\n".join(lines)


def print_default(
    show_map: bool, render_map: Map, render_census: Census, write: Callable[[str], None]
) -> int:
    """Write the page a reader asked for by default, and return the census's exit code.

    The census code leaves here unchanged: 0 when every gate names its decision, 3 when one cannot.
    `--map` must stay byte-identical to the page this replaces, so it writes the two halves in the
    same two calls, in the same order, that `main` used to.
    """
    code, census = render_census()
    if show_map:
        write(render(render_map(), census))
    else:
        write(render_brief(census))
    return code
