"""The smallest true style: the least this contract allows a paper to state.

It lives here rather than in one test module because two suites need it (the contract rules and
the form capabilities) and every new required row lands in it first: the style contract moved
four times in one week, and each move made this fixture stale in a file that was already at its
line ceiling (1 Dec 2026). A row a style must state belongs here; a page under test does not.
"""

from __future__ import annotations

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.cover_families import CoverFamily
from app.curated.contracts.desk_records import DeskRecord, FormatSpec
from app.curated.contracts.faces import FACE_ROLES, Faces
from app.curated.contracts.release_batches import ReleaseRules
from app.curated.contracts.style import (
    Block,
    ColumnItem,
    Contents,
    CoverRules,
    EndPanel,
    Fit,
    FitMove,
    Font,
    Frame,
    Notices,
    Pages,
    PictureStretch,
    SectionDef,
    SectionRule,
    Style,
    Tokens,
    TypeSpec,
)
from app.curated.contracts.style import (
    Primitive as StylePrimitive,
)


def magazine_style() -> Style:
    """The smallest true style: one A4 frame, one cut, one section, one block."""
    return Style(
        schema_version="1",
        name="magazine",
        version="1",
        frames=[
            Frame(
                frame_id="a4",
                width_px=794,
                height_px=1123,
                margin_left_px=74,
                margin_right_px=74,
                margin_top_px=136,
                margin_bottom_px=75,
                columns_px=[306, 306],
                gutter_px=34,
                line_px=24,
            )
        ],
        # C3/amendment 31: a style states a house cut for every face role, and a cut may
        # fill only the roles its row declares. One cut fills them all in the smallest style.
        fonts={
            "Newsreader": Font(
                file="newsreader-regular.woff2",
                metrics_id="newsreader-400",
                roles=FACE_ROLES,
            )
        },
        faces=Faces(roles={"house": dict.fromkeys(FACE_ROLES, "Newsreader")}),
        types={"body": TypeSpec(cut="Newsreader", size_px=15, line_px=24)},
        tokens=Tokens(colours={"ink": "#1b221f"}, spacing_px=[6, 12, 24, 48]),
        body_cut=HOUSE_RULE,
        blocks={
            "article-head": Block(
                needs=["title", "creator", "body"],
                primitives=[
                    StylePrimitive(type="text", style="body", text="{title}"),
                ],
            )
        },
        body_blocks={
            "paragraph": "article-head",
            "heading": "article-head",
            "quote": "article-head",
            "list": "article-head",
            "image": "article-head",
            "code": "article-head",
            "divider": "article-head",
        },
        sections={
            "article": SectionDef(section_id="article", head_block="article-head", stream=True)
        },
        section_rules=[SectionRule(item_kind="article", mode="preview", section_id="article")],
        column_items=[
            ColumnItem(item="text_line", may_end_column=True),
            ColumnItem(item="heading", may_end_column=False, keep_with=2),
        ],
        notices=Notices(
            run_by="picture_shape",
            odd_run_opens_with_feature=True,
            max_per_row=2,
            lone_notice_becomes_feature=True,
            album_stands_alone=True,
        ),
        picture_stretch=[
            PictureStretch(picture_kind="photograph", shrink=0.85, grow=1.15),
            PictureStretch(picture_kind="sleeve", shrink=0.6, grow=1.6, column_fixed=False),
        ],
        release_batches=ReleaseRules(min_count=6, max_hours=48),
        cover=CoverRules(lead_desks=("article",)),
        fit=Fit(
            moves=[FitMove(step=1, code="fit.gaps")],
            slack_max_px=152,
        ),
        pages=Pages(
            order=["cover", "body"],
            contents=Contents(min_features=4),
            end=EndPanel(forms=["band", "stack", "back"]),
        ),
        # The section records a desk plan needs (ADR-0100): one fallback section, the five
        # format rows, and the word each format's detail line prints. A style without them is
        # no longer valid, and "the smallest true style" is the one that states the least this
        # contract allows (1 Dec 2026: the minimal style predated the rule).
        formats=dict.fromkeys(
            ("feature", "briefing", "agenda", "watch_grid", "digest"),
            FormatSpec(row_block="article-head", detail_key="desk.detail.feature"),
        ),
        desks=(DeskRecord(id="more", name="More", format="feature", position=1, fallback=True),),
        labels={"desk.detail.feature": "More", "cover.type_only": "The lead"},
        families=(
            CoverFamily(
                family_id="type-only",
                lead_block="article-head",
                match_code="cover.type_only",
                name_key="cover.type_only",
                floor=True,
            ),
        ),
    )
