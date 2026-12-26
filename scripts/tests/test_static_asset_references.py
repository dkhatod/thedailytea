"""Every shipped static asset is reachable from product source, docs or tests.

The beat demo album art (9 files, about 26 MB) sat in `frontend/static/beat` with no
runtime reference and no shipped album-art product; git history keeps the bytes. Font
files and their licence notices have their own manifest and licence guards, and
`robots.txt` is served by convention. A static-asset diff selects no frontend test by
import graph, so this test is an obligation witness for `frontend/static/**`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

EXEMPT_PREFIXES = ("frontend/static/fonts/",)
EXEMPT_FILES = {"frontend/static/robots.txt"}
BINARY_SUFFIXES = {
    ".pyc",
    ".onnx",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
}


def _tracked(*patterns: str) -> list[str]:
    done = proc.run(("git", "ls-files", "-z", *patterns), cwd=ROOT, timeout=120)
    assert done.code == 0, done.stderr
    return [path for path in str(done.stdout).split("\0") if path]


def _text_sources(assets: set[str]) -> list[tuple[str, str]]:
    sources = []
    for path in _tracked():
        if path in assets or path.startswith("harness-local/"):
            continue
        file = ROOT / path
        if file.suffix.lower() in BINARY_SUFFIXES or not file.is_file():
            continue
        try:
            sources.append((path, file.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError):
            continue
    return sources


def test_every_static_asset_is_referenced() -> None:
    assets = [
        path
        for path in _tracked("frontend/static")
        if path not in EXEMPT_FILES and not path.startswith(EXEMPT_PREFIXES)
    ]
    sources = _text_sources(set(assets))
    unreferenced = []
    for asset in assets:
        relative = asset.removeprefix("frontend/static/")
        needles = (f"/{relative}", asset)
        if not any(needle in text for _, text in sources for needle in needles):
            unreferenced.append(asset)
    assert not unreferenced, (
        "static assets with no reference in product code, tests or docs; delete them "
        "(git history keeps the bytes) or reference them: " + ", ".join(unreferenced)
    )
