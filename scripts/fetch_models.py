"""Fetch the matting models a tools row names, and verify each file's own checksum.

The models are 1.4 GB and are not in git (`backend/app/core/models/README.md`). This is the one
command that puts them on a machine; it reads the rows, so a new row needs no code.

    uv run python scripts/fetch_models.py --list
    uv run python scripts/fetch_models.py isnet-anime
    uv run python scripts/fetch_models.py --all
    MATTE_MODEL_DIR=/models uv run python scripts/fetch_models.py --all --check

A file already on disk with the right md5 is not fetched again. `--check` verifies without fetching,
which is what a deployment runs to know whether a machine may cut a figure.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core import matte  # noqa: E402


def md5_of(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(row: matte.MatteRow) -> bool:
    """Whether this machine holds this row's file, byte for byte."""
    path = row.path
    return path.is_file() and path.stat().st_size == row.bytes and md5_of(path) == row.md5


def fetch(row: matte.MatteRow) -> bool:
    """Download one row's file to the model directory, then verify it; a bad file is deleted."""
    target = row.path
    if verify(row):
        print(f"{row.model}: already here ({target})")
        return True
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    print(f"{row.model}: fetching {row.bytes / 1048576:.0f} MB from {row.url}")
    request = urllib.request.Request(  # noqa: S310 - the tools row's own https address
        row.url, headers={"User-Agent": "thedailytea-models"}
    )
    with (
        urllib.request.urlopen(request, timeout=120) as answer,  # noqa: S310 - the row's url
        partial.open("wb") as out,
    ):
        while chunk := answer.read(1 << 20):
            out.write(chunk)
    partial.replace(target)
    if not verify(row):
        target.unlink(missing_ok=True)
        print(f"{row.model}: checksum mismatch, deleted (expected md5 {row.md5})", file=sys.stderr)
        return False
    print(f"{row.model}: {target} ({row.licence})")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("models", nargs="*", help="the rows to fetch, by model name")
    parser.add_argument("--all", action="store_true", help="every row the tools file states")
    parser.add_argument("--list", action="store_true", help="print the rows and what is here")
    parser.add_argument("--check", action="store_true", help="verify only; fetch nothing")
    args = parser.parse_args(argv)
    rows = matte.tools().rows
    if args.list:
        for row in rows:
            print(
                f"{row.model:22s} {row.kind:6s} {row.bytes / 1048576:7.0f} MB  "
                f"{'here' if verify(row) else 'missing'}  {row.licence}  {row.path}"
            )
        return 0
    wanted = rows if args.all else [row for row in rows if row.model in set(args.models)]
    if not wanted:
        parser.error("name a model or pass --all (see --list)")
    ok = True
    for row in wanted:
        ok = (verify(row) if args.check else fetch(row)) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
