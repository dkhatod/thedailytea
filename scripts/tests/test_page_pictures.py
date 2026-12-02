"""The page's picture tally counts what the reader draws, never a url it never asks for.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_page_pictures.py

The complaint this file is the falsifier for (YT1): an Anime page reported two "missing pictures"
on every shoot, and the page was complete. The two were the `numeral` text primitives' background
urls — a cover the form states for a glyph fill the reader never uses (the numerals print as
chalk type), so the browser never requests them. `pagePictures` walked every `src` at any depth and
counted them as planned pictures; a shot then failed the visual gate for a picture nobody prints.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
#: A full path, so a test never depends on PATH ordering.
NODE = shutil.which("node") or "node"
PICTURES = REPO / "scripts" / "edition_reel" / "pictures.mjs"

#: One page: a plate the reader draws, and a numeral whose src is a fill it does not use.
PLAN = {
    "pages": [
        {
            "n": 19,
            "primitives": [
                {
                    "type": "picture",
                    "role": "ground",
                    "src": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/a.jpg",
                    "alt": "cover a",
                },
                {
                    "type": "text",
                    "role": "numeral",
                    "src": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/a.jpg",
                    "lines": [{"text": "09", "width_px": 120}],
                },
                {
                    "type": "text",
                    "role": "title",
                    "src": None,
                    "lines": [{"text": "A title", "width_px": 200}],
                },
            ],
        }
    ]
}

SCRIPT = """
const module = await import(process.argv[2]);
const plan = JSON.parse(process.argv[3]);
console.log(JSON.stringify(module.pagePictures(plan, 19)));
"""


class PagePictures(unittest.TestCase):
    """`pagePictures` is the one list a shot's pictures/broken count is taken from."""

    def run_node(self) -> list[dict]:
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as script:
            script.write(SCRIPT)
            path = script.name
        try:
            done = subprocess.run(  # noqa: S603 - node, a fixture, no shell
                [NODE, path, PICTURES.as_uri(), json.dumps(PLAN)],
                cwd=REPO,
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            Path(path).unlink(missing_ok=True)
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_a_numeral_s_background_is_not_a_planned_picture(self) -> None:
        """The failing first: the plate counts, the unused fill does not."""
        found = self.run_node()
        self.assertEqual([one["src"].rsplit("/", 1)[-1] for one in found], ["a.jpg"])
        self.assertTrue(found[0]["src"].startswith("https://s4.anilist.co/"), "the plate's own url")


if __name__ == "__main__":
    unittest.main()
