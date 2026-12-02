"""The measured overlays of the real nights, and the bytes a probe draws: one reader, shared.

Every picture probe of the last three lanes (FX3's `probe_facts` / `probe_keeps`, SC1's `sheet` /
`after`, and the next lane's) needs the same three things: the four nights' items with each picture
read through `of(picture)`, a case list resolved to the pictures it names, and a bounded fetch of a
picture's bytes. This module is that reader; a probe imports it instead of parsing the overlays
again.

    from _shared.overlays import load_pictures, resolve, Ledger   # with `evidence/` on sys.path

The overlay is the corpus FX3 backfilled (`harness-local/corpus/measured/day-*.json`): a stored
night
with the subject mask and the burned-in lettering written into each picture's record. A picture's
bytes are cached by the hash of its address under /tmp, so a before/after pair reads the network
once
and compares the same pixels.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from PIL import Image

from app.curated.contracts.blocks import Picture
from app.curated.contracts.picture_facts import of
from app.curated.facts.body import cleaned
from app.curated.facts.body_pictures import essay_pictures
from app.curated.facts.pictures import lead_picture


def _repo() -> Path:
    """The worktree this probe runs in: the nearest parent of the cwd holding `backend/` and
    `harness-local/`.

    Not `__file__`: `harness-local/agent-workflow` is a symlink into the main checkout, so a probe's
    own path resolves to the main repo and would read the wrong worktree's corpus. The cwd is the
    worktree the agent was given, which is the corpus it means.
    """
    for start in (Path.cwd(), Path(__file__).resolve().parent):
        for one in (start, *start.parents):
            if (one / "backend").is_dir() and (one / "harness-local").is_dir():
                return one
    raise SystemExit("no repo root: run from the worktree that holds backend/ and harness-local/")


#: Where the four measured nights are, and where the evidence folder is (this file's own folder,
#: which every worktree shares through the `agent-workflow` symlink).
REPO = _repo()
MEASURED = REPO / "harness-local" / "corpus" / "measured"
EVIDENCE = REPO / "harness-local" / "agent-workflow" / "evidence"

#: The four nights of Edition 1, in order. A probe may name fewer.
NIGHTS = (
    "day-2026-11-28.json",
    "day-2026-11-29.json",
    "day-2026-11-30.json",
    "day-2026-12-01.json",
)

#: The ceiling on a picture a probe decodes, the same one the product's decode uses.
MAX_DECODE_BYTES = 8_000_000

#: The cache a fetched picture's bytes live in, by the hash of its address. `/tmp` on purpose: a
#: picture is content, and the tree keeps none of it.
CACHE = Path("/tmp/picture-src")  # noqa: S108 - evidence scratch, never shipped


@dataclass(frozen=True)
class Row:
    """One picture slot of one night, read the way the page reads it."""

    day: str
    slot: str
    title: str | None
    picture: Picture

    @property
    def capacity(self):
        return of(self.picture).capacity


def load_pictures(nights: tuple[str, ...] = NIGHTS) -> list[Row]:
    """Every lead and body picture of the named nights, in the nights' own order."""
    rows: list[Row] = []
    for name in nights:
        day = json.loads((MEASURED / name).read_text())
        for item in day.get("items") or []:
            payload = item.get("payload") or {}
            lead = lead_picture(payload)
            if lead is not None:
                rows.append(Row(name, "lead", item.get("title"), lead))
            body = payload.get("body")
            if isinstance(body, list):
                for one in essay_pictures(cleaned(body).blocks):
                    if one.picture:
                        rows.append(Row(name, "body", item.get("title"), one.picture))
            # A listing's rows state their own art (a Watching card's cover, a banner): FX3 read
            # these and the sheet must count what a page can print, so they are rows like any other.
            for row in payload.get("next") or []:
                if not isinstance(row, dict):
                    continue
                for key in ("image", "banner"):
                    picture = lead_picture({"image": row.get(key)})
                    if picture is not None:
                        rows.append(Row(name, key, item.get("title"), picture))
    return rows


def resolve(rows: list[Row], cases: tuple[tuple[str, str, str], ...]) -> list[Row]:
    """The pictures a case list names, as `(label, day, url fragment)` triples, in the list's order.

    A case that matches no row is an error: a sheet that silently loses a row states a false count.
    """
    found: list[Row] = []
    for label, day, fragment in cases:
        row = next(
            (one for one in rows if one.day == day and fragment in (one.picture.url or "")),  # type: ignore[attr-defined]
            None,
        )
        if row is None:
            raise SystemExit(f"case not in the overlay: {label} ({fragment})")
        found.append(Row(row.day, row.slot, row.title, row.picture))
    return found


@dataclass
class Ledger:
    """The network a probe may spend: files and bytes, with a ceiling it cannot pass."""

    max_files: int = 40
    max_bytes: int = 60_000_000
    files: int = 0
    bytes: int = 0
    cache: Path = field(default=CACHE)

    def spent(self) -> dict[str, int]:
        return {"files": self.files, "bytes": self.bytes}

    def fetch(self, url: str) -> Image.Image | None:
        """One picture's bytes as an RGB image, or `None` when it is spent, refused or
        unreadable."""
        self.cache.mkdir(parents=True, exist_ok=True)
        key = self.cache / hashlib.sha256(url.encode()).hexdigest()[:24]
        body = key.read_bytes() if key.exists() else None
        if body is None:
            if self.files >= self.max_files or self.bytes >= self.max_bytes:
                return None
            try:
                response = httpx.get(
                    url, timeout=30.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}
                )
            except httpx.HTTPError:
                return None
            self.files += 1
            self.bytes += len(response.content)
            if response.status_code != 200 or len(response.content) > MAX_DECODE_BYTES:
                return None
            body = response.content
            key.write_bytes(body)
        try:
            with Image.open(io.BytesIO(body)) as opened:
                return opened.convert("RGB")
        except (OSError, ValueError):
            return None


__all__ = [
    "CACHE",
    "EVIDENCE",
    "MAX_DECODE_BYTES",
    "MEASURED",
    "NIGHTS",
    "REPO",
    "Ledger",
    "Row",
    "load_pictures",
    "resolve",
]
