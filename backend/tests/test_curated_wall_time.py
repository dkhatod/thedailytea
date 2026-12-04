"""A wall cannot claim an unknown duration is zero minutes."""

from app.curated.contracts.desk_records import WallSpec
from app.curated.flow.wall import _head
from app.curated.styles import load_style


def test_unknown_wall_duration_does_not_print_zero_minutes() -> None:
    style = load_style()
    frame = next(frame for frame in style.frames if frame.frame_id == "a4")
    head, _ = _head(
        style,
        frame,
        (0, 0, frame.content_px, 900),
        spec=WallSpec(weight="facts.length"),
        screens=2,
        minutes=0,
        share=(1, 1),
        reason=[],
    )
    words = " ".join(line.text for primitive in head for line in primitive.lines)
    assert "2 screens" in words.lower()
    assert "0 min" not in words.lower()
