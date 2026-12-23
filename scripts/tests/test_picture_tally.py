"""The reel picture tally counts every declared drawing obligation honestly.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_picture_tally.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

from harness.core import proc

REPO = Path(__file__).resolve().parents[2]
NODE = shutil.which("node") or "node"
PICTURES = REPO / "scripts" / "edition_reel" / "pictures.mjs"
DIGEST = "c" * 64
CUTOUT = f"/cutouts/{DIGEST}.webp"
SOURCE_A = "https://example.test/a.jpg"
SOURCE_B = "https://example.test/b.jpg"
SOURCE_C = "https://example.test/c.jpg"
GENERATED = (
    "data:image/svg+xml;charset=utf-8,"
    "%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%2F%3E"
)
MASK = "iVBORw0KGgo="

PLAN = {
    "pages": [
        {
            "n": 1,
            "primitives": [
                {
                    "type": "picture",
                    "role": "picture",
                    "picture_item_id": "i1",
                    "src": SOURCE_A,
                    "alt": "A",
                },
                {
                    "type": "picture",
                    "role": "picture",
                    "picture_item_id": "i1",
                    "src": SOURCE_B,
                    "alt": "B",
                    "clip": {"cutout_src": CUTOUT, "cutout_model": "m", "holds_px": 460},
                },
                {
                    "type": "picture",
                    "role": "picture",
                    "picture_item_id": "i1",
                    "src": SOURCE_C,
                    "alt": "C",
                    "clip": {
                        "mask": MASK,
                        "mask_columns": 32,
                        "mask_model": "subject.mask.u2netp",
                        "holds_px": 256,
                    },
                },
                {
                    "type": "picture",
                    "role": "ground",
                    "src": GENERATED,
                    "alt": "The inks this edition printed, in page order",
                },
            ],
        },
        {
            "n": 2,
            "primitives": [
                {
                    "type": "picture",
                    "role": "ground",
                    "src": GENERATED,
                    "alt": "Pages by desk: News 4",
                }
            ],
        },
    ]
}

TALLY = """
const module = await import(process.argv[2]);
const plan = JSON.parse(process.argv[3]);
const served = new Set(JSON.parse(process.argv[4]));
const external = new Set(JSON.parse(process.argv[5]));
const failed = new Set(JSON.parse(process.argv[6]));
const page = Number(process.argv[7]);
console.log(JSON.stringify(page === 0
  ? module.planTally(plan, served, external, failed)
  : module.pictureTally(plan, page, served, external, failed)));
"""

ROUTE = """
const module = await import(process.argv[2]);
const [cache, cutouts, url] = process.argv.slice(3);
const external = new Set();
const served = new Set();
let handler = null;
const page = { route: async (_pattern, fn) => { handler = fn; } };
await module.routePictures(page, cache, external, served, cutouts);
let status = 200;
let fulfilled = null;
const route = {
  request: () => ({ url: () => url }),
  fulfill: async (options) => { fulfilled = options; if (options.status) status = options.status; },
  continue: async () => {},
  abort: async () => { status = 0; },
};
await handler(route);
console.log(JSON.stringify({ status, fulfilled, served: [...served], external: [...external] }));
"""


def served_id(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


class PictureTally(unittest.TestCase):
    def run_node(self, script: str, *args: str) -> Any:
        with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as handle:
            handle.write(script)
            path = handle.name
        try:
            done = proc.run(
                [NODE, path, PICTURES.as_uri(), *args],
                cwd=REPO,
                timeout=30,
            )
        finally:
            Path(path).unlink(missing_ok=True)
        self.assertEqual(done.code, 0, done.stderr[-2000:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def tally(self, served: set[str], external: set[str], failed: set[str], page: int = 1) -> dict:
        return self.run_node(
            TALLY,
            json.dumps(PLAN),
            json.dumps(sorted(served)),
            json.dumps(sorted(external)),
            json.dumps(sorted(failed)),
            str(page),
        )

    def test_a_stated_mask_is_a_required_drawing_obligation(self) -> None:
        served = {served_id(SOURCE_A), served_id(SOURCE_B), served_id(SOURCE_C), CUTOUT}
        one = self.tally(served, set(), set())
        self.assertEqual(one["sources"], {"required": 3, "printed": 3, "broken": 0})
        self.assertEqual(
            one["masks"],
            {"required": 2, "printed": 2, "broken": 0, "inline": 1, "cutout": 1},
        )
        self.assertEqual(one["generated"], {"required": 1, "printed": 1, "broken": 0})
        self.assertEqual(one["pictures"], 5)
        self.assertEqual(one["printed"], 5)
        self.assertEqual(one["broken"], 0)

    def test_a_lost_cut_out_is_broken_and_never_disappears_from_the_tally(self) -> None:
        served = {served_id(SOURCE_A)}
        one = self.tally(served, set(), set())
        self.assertEqual(one["sources"], {"required": 3, "printed": 1, "broken": 2})
        self.assertEqual(one["masks"]["required"], 2)
        self.assertEqual(one["masks"]["printed"], 1)
        self.assertEqual(one["masks"]["broken"], 1)
        self.assertEqual(one["pictures"], 5)
        self.assertEqual(one["printed"], 2)
        self.assertEqual(one["broken"], 3)
        self.assertEqual([one["kind"] for one in one["missing"]], ["picture", "picture", "cutout"])

    def test_generated_art_has_its_own_witness_outside_the_photo_tally(self) -> None:
        one = self.tally(set(), set(), set(), page=2)
        self.assertEqual(one["pictures"], 0)
        self.assertEqual(one["printed"], 0)
        self.assertEqual(one["broken"], 0)
        self.assertEqual(one["generated"], {"required": 1, "printed": 1, "broken": 0})

    def test_an_unsupported_cut_out_reference_is_broken_not_silently_uncut(self) -> None:
        plan = {
            "pages": [
                {
                    "n": 3,
                    "primitives": [
                        {
                            "type": "picture",
                            "role": "picture",
                            "picture_item_id": "i1",
                            "src": SOURCE_A,
                            "alt": "A",
                            "clip": {
                                "cutout_src": "https://example.test/cut.png",
                                "cutout_model": "m",
                                "holds_px": 460,
                            },
                        }
                    ],
                }
            ]
        }
        one = self.run_node(
            TALLY, json.dumps(plan), json.dumps([served_id(SOURCE_A)]), "[]", "[]", "3"
        )
        self.assertEqual(one["masks"]["required"], 1)
        self.assertEqual(one["masks"]["broken"], 1)
        self.assertEqual(one["missing"][0]["why"], "unsupported")

    def test_the_router_404_and_the_served_plate_tell_the_two_failure_paths_apart(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            cutouts = root / "cutouts"
            cache.mkdir()
            cutouts.mkdir()
            url = f"http://127.0.0.1:5173{CUTOUT}"
            missing = self.run_node(ROUTE, str(cache), str(cutouts), url)
            self.assertEqual(missing["status"], 404)
            self.assertEqual(missing["external"], [CUTOUT])
            self.assertEqual(missing["served"], [])
            (cutouts / f"{DIGEST}.webp").write_bytes(b"RIFF")
            present = self.run_node(ROUTE, str(cache), str(cutouts), url)
            self.assertEqual(present["status"], 200)
            self.assertEqual(present["served"], [CUTOUT])
            self.assertEqual(present["external"], [])

    def test_case_variant_or_whitespace_data_art_is_broken_not_invisible(self) -> None:
        plan = {
            "pages": [
                {
                    "n": 3,
                    "primitives": [
                        {
                            "type": "picture",
                            "role": "ground",
                            "src": "DATA:image/png;base64,AAAA",
                            "alt": "Upper",
                        },
                        {
                            "type": "picture",
                            "role": "ground",
                            "src": " data:image/svg+xml;charset=utf-8,%3Csvg%2F%3E",
                            "alt": "Padded",
                        },
                    ],
                }
            ]
        }
        one = self.run_node(TALLY, json.dumps(plan), "[]", "[]", "[]", "3")
        self.assertEqual(one["pictures"], 0)
        self.assertEqual(one["generated"], {"required": 2, "printed": 0, "broken": 2})

    def test_a_failed_mask_load_counts_as_broken(self) -> None:
        served = {served_id(SOURCE_A), served_id(SOURCE_B), served_id(SOURCE_C), CUTOUT}
        one = self.tally(served, set(), {CUTOUT})
        self.assertEqual(one["masks"]["broken"], 1)
        self.assertEqual(one["broken"], 1)
        self.assertEqual(one["missing"][0]["kind"], "cutout")


if __name__ == "__main__":
    unittest.main()
