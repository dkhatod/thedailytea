"""One writer, one name: the overlay a day's compose reads is the one the engine writes.

`app.curated.probes.measured.write` lands a day's overlay as `<day>@<shape>.json` and reads back the
two older names it lists. The reel guessed `<day>.json`, so the nightly measured
`day-2026-12-01@9ed1b0c1027d.json` and then composed from the previous shape's file: the pass that
says "the overlay moved the compose key" moved nothing (NX2).
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.curated.probes import measured as measured_overlay


class MeasuredOverlayTest(unittest.TestCase):
    def test_the_stamped_overlay_the_engine_writes_is_the_one_read(self) -> None:
        from app.curated.probes.measured import digest

        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            plain = directory / "day-2026-12-01.json"
            plain.write_text("{}")
            # The stamp is the build's own shape, never a digest written down in a test: a
            # remembered one stops matching the moment the engine changes, and the test then
            # measures the wrong thing (it did, on 2 December).
            stamped = directory / f"day-2026-12-01@{digest()}.json"
            stamped.write_text('{"measured": 1}')

            self.assertEqual(measured_overlay.overlay(directory, "day-2026-12-01.json"), stamped)

    def test_only_the_legacy_plain_name_is_read_when_no_shape_was_stamped(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            plain = directory / "day-2026-12-01.json"
            plain.write_text("{}")

            self.assertEqual(measured_overlay.overlay(directory, "day-2026-12-01.json"), plain)
            self.assertIsNone(measured_overlay.overlay(directory, "day-2026-11-30.json"))
            self.assertIsNone(measured_overlay.overlay(directory / "absent", "day-2026-12-01.json"))


if __name__ == "__main__":
    unittest.main()


class SectionPagesTest(unittest.TestCase):
    """`page_png --sections` names pages by the plan's own section, else the page's desk."""

    def test_a_section_list_selects_pages_in_page_order(self) -> None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from page_png import section_pages  # pyrefly: ignore[missing-import]

        plan = {
            "pages": [
                {"n": 1, "section": "cover", "desk": ""},
                {"n": 2, "section": "lead", "desk": "long_reads"},
                {"n": 3, "section": "", "desk": "long_reads"},
                {"n": 4, "section": "article", "desk": ""},
                {"n": 5, "section": "more", "desk": ""},
            ]
        }
        self.assertEqual(section_pages(plan, "lead"), [2])
        self.assertEqual(section_pages(plan, "lead,long_reads,article"), [2, 3, 4])
        self.assertEqual(section_pages(plan, "agenda"), [])
