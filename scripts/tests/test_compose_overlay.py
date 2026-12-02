"""One writer, one name: the overlay a day's compose reads is the one the engine writes.

`app.curated.dev.measured.write` lands a day's overlay as `<day>@<shape>.json` and reads back the
two older names it lists. The reel guessed `<day>.json`, so the nightly measured
`day-2026-12-01@9ed1b0c1027d.json` and then composed from the previous shape's file: the pass that
says "the overlay moved the compose key" moved nothing (NX2).
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "edition_reel"))

from compose_days import measured_overlay  # pyrefly: ignore[missing-import]


class MeasuredOverlayTest(unittest.TestCase):
    def test_the_stamped_overlay_the_engine_writes_is_the_one_read(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            plain = directory / "day-2026-12-01.json"
            plain.write_text("{}")
            stamped = directory / "day-2026-12-01@9ed1b0c1027d.json"
            stamped.write_text('{"measured": 1}')

            self.assertEqual(measured_overlay(directory, "day-2026-12-01"), stamped)

    def test_only_the_legacy_plain_name_is_read_when_no_shape_was_stamped(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            plain = directory / "day-2026-12-01.json"
            plain.write_text("{}")

            self.assertEqual(measured_overlay(directory, "day-2026-12-01"), plain)
            self.assertIsNone(measured_overlay(directory, "day-2026-11-30"))
            self.assertIsNone(measured_overlay(directory / "absent", "day-2026-12-01"))


if __name__ == "__main__":
    unittest.main()
