"""The wall's running head: how many screens, how much time, and the page it stands on."""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.wall_spec import WallSpec

from .film_words import total_word
from .form_primitives import _text
from .screen_furniture import cut_of, size_of

HAIRLINE_GAP_PX = 12


def _head(
    style: Style,
    frame: Frame,
    box: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    screens: int,
    minutes: float,
    share: tuple[int, int],
    reason: list[Reason],
) -> tuple[list[Primitive], int]:
    """The wall's running head: how many screens, how much time, and the page it stands on.

    A contact sheet states its roll and a control room states its tally: the head is the wall's
    own furniture, so the reader knows what the page is before reading a single caption. It is
    the style's words (`style.labels["wall.head"]`), never a sentence in Python.
    """
    x, y, width, _height = box
    size = size_of(style, spec.head_type, fallback="label") or 10
    lines = int(share[0])
    total = total_word(minutes)
    one = screens == 1
    if minutes > 0:
        key = "wall.head.one" if one else "wall.head"
        default = (
            "{screens} screen · {total} to watch" if one else "{screens} screens · {total} to watch"
        )
    else:
        key = "wall.head.untimed.one" if one else "wall.head.untimed"
        default = "{screens} screen" if one else "{screens} screens"
    words = style.labels.get(key, default).format(screens=screens, total=total)
    if lines > 1:
        words = f"{words} · {share[1]}/{lines}"
    reason.append(
        Reason(
            kind="layout",
            code="wall.head",
            params={"screens": screens, "minutes": round(minutes, 1), "pages": lines},
        )
    )
    head = [
        _text(
            "label",
            words,
            x=x,
            y=y,
            w=width,
            h=size + 4,
            size=size,
            cut=cut_of(style, spec.head_type, fallback="label"),
            tone="accent",
            caps=True,
            tracking=2.0,
        ),
        Primitive(
            type="rule",
            role="rule",
            x_px=x,
            y_px=y + size + 8,
            w_px=width,
            h_px=1,
            tone="ink",
            group_id="wall:head",
        ),
    ]
    return head, size + 8 + HAIRLINE_GAP_PX
