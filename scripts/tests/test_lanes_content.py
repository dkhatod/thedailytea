"""The bytes behind the names: a claim records them, and check/listing say when they moved."""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes_stale as stale  # noqa: E402  # pyrefly: ignore[missing-import]
import unclaimed  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    X,
    Y,
    git,
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 8. content, not only names ---------------------------------------------


def rewrite(path: Path, text: str, *, minutes_ago: float = 3.0) -> dt.datetime:
    """The bytes another lane leaves behind, stamped when it left them.

    A revert-and-rewrite is `git checkout` plus a write and both set mtime, so the mtime is the
    only time a moved file carries: it is what `content changed 11:06` prints.
    """
    path.write_text(text)
    when = (dt.datetime.now() - dt.timedelta(minutes=minutes_ago)).replace(microsecond=0)
    os.utime(path, (when.timestamp(), when.timestamp()))
    return when


def test_a_claim_records_the_content_of_the_paths_it_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this section exists for: a claim stores `{lane, paths, started, pid}` — names —
    so another lane reverted and rewrote a held file and the ledger said `free` the whole time.
    The row must hold the bytes, and hold the *working tree's* bytes: an uncommitted edit is the
    thing a neighbour's revert destroys, and `HEAD:<path>` names the committed version instead."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# work not committed yet\n")

    code, _, _ = run(capsys, "--claim", X, "--lane", "lane-a")

    assert code == 0
    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["blobs"] == {X: unclaimed.blob_oid(root / X)}, (
        "the claim records the content on disk, not a name"
    )
    assert record["blobs"][X] != git(root, "rev-parse", f"HEAD:{X}").strip(), (
        "the id recorded is the working tree's: the committed blob is the version a revert restores"
    )


def test_a_check_says_the_content_moved_under_a_live_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A name cannot notice a rewrite. When the bytes under a live claim are not the bytes the
    holder recorded, `--check` must say so beside the holder — with both times, so a lane can see
    who moved first — and it must stay advisory: the claim still holds the path."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# the version lane-b claimed\n")
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-b", (X,), minutes_ago=12, pid=FOREIGN, blobs={X: held})
    when = rewrite(root / X, "# reverted and rewritten by a neighbour\n")

    code, out, _ = run(capsys, "--check", X)

    assert code == 1, "a moved blob is a warning, never a veto: the claim still stands"
    assert "claimed by lane-b" in out
    assert f"content changed {stale.clock(when.isoformat())}" in out, (
        f"when the content moved, and it is not when the claim started: {out!r}"
    )
    after = unclaimed.blob_oid(root / X)
    assert f"blob {after[:4]} ≠ {held[:4]}" in out, (
        f"both ids, so a lane can tell them apart: {out!r}"
    )
    assert (
        stale.clock(json.loads((ledger_dir(root) / "lane-b.json").read_text())["started"]) in out
    ), "the claim's own time is still named, or the two times cannot be compared"


def test_the_listing_says_the_content_moved_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A path whose content moved under a live claim is the most useful line the ledger has, and
    a lane that types `make lanes` must not have to run `--check` to find it."""
    root = repo(tmp_path, monkeypatch)
    held = unclaimed.blob_oid(root / X)
    write_claim(
        root, "lane-b", (X, Y), pid=FOREIGN, blobs={X: held, Y: unclaimed.blob_oid(root / Y)}
    )
    when = rewrite(root / X, "# rewritten\n")

    code, out, _ = run(capsys)

    assert code == 0
    assert f"  {X}: content changed {stale.clock(when.isoformat())} (blob " in out, (
        f"the listing names the path that moved and when: {out!r}"
    )
    assert f"{Y}: content" not in out, "the path nobody touched stays quiet"


def test_a_claim_with_no_blobs_reads_as_content_unrecorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An old claim file is not an error and not a lie: it holds names only, and the answer says
    so instead of claiming the content is unchanged."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X, Y), minutes_ago=12, pid=FOREIGN)  # the row an older tool wrote

    code, out, _ = run(capsys, "--check", X)
    _, list_out, _ = run(capsys)

    assert code == 1, "an unrecorded claim still holds its path"
    assert "content unrecorded" in out and "content changed" not in out, out
    assert list_out.count("content unrecorded") == 1, (
        "once per claim, not once per path: 9 such claims turned the listing into 29 lines of it"
    )


def test_an_untouched_claimed_path_says_nothing_about_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The line earns its place by being rare: a claim whose bytes are still the claimed bytes
    prints nothing extra, on either surface."""
    # Bare call: `repo` builds the scratch clone as its side effect and points `lanes_ledger` at
    # it, so the handle is not an unused variable — throwing it away is the fixture's contract.
    repo(tmp_path, monkeypatch)

    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    checked, check_out, _ = run(capsys, "--check", X)
    _, list_out, _ = run(capsys)

    assert checked == 0
    assert "content" not in check_out, f"no bytes moved, so no content line: {check_out!r}"
    assert f"  {X}: content" not in list_out, list_out


def test_a_second_claim_warns_that_the_held_content_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Claiming a path someone else holds is already a warning; claiming one whose content has
    moved since they claimed it is a different and worse fact, and the note must carry it."""
    root = repo(tmp_path, monkeypatch)
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-a", (X,), minutes_ago=40, pid=FOREIGN, blobs={X: held})
    when = rewrite(root / X, "# moved under lane-a\n")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-b")

    assert code == 0, "advisory: the claim is written"
    assert "lane-a claims" in out and "40m ago" in out, "the holder and its age survive"
    assert f"content changed {stale.clock(when.isoformat())}" in out, out


def test_a_widened_claim_keeps_the_content_it_first_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lane's own edit is not a neighbour's: a baseline that was resampled on every widen
    would report nothing after the lane's first write, which is exactly when a neighbour strikes."""
    root = repo(tmp_path, monkeypatch)
    first = unclaimed.blob_oid(root / X)
    assert run(capsys, "--claim", X, "--lane", "lane-a")[0] == 0
    rewrite(root / X, "# my own work\n", minutes_ago=1)

    assert run(capsys, "--claim", Y, "--lane", "lane-a")[0] == 0

    record = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert record["blobs"][X] == first, "the first claim's baseline is a fact about that moment"
    assert record["blobs"][Y] == unclaimed.blob_oid(root / Y), "a new path records its own content"


def test_a_path_deleted_under_a_claim_reads_as_content_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deleted file has no mtime to name, and it is the loudest case there is: the bytes are not
    merely different, they are absent."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# here when claimed\n")
    held = unclaimed.blob_oid(root / X)
    write_claim(root, "lane-b", (X,), pid=FOREIGN, blobs={X: held})
    (root / X).unlink()

    code, out, _ = run(capsys, "--check", X)

    assert code == 1
    assert f"content gone (recorded blob {held[:4]})" in out, out


def test_a_path_that_appears_after_its_claim_reads_as_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claimed path with no bytes at claim time records nothing — and the file arriving is a
    change, not silence. `blobs` present with the path absent is a fact, not a gap."""
    root = repo(tmp_path, monkeypatch)
    missing = "scripts/not-yet.py"
    assert run(capsys, "--claim", missing, "--lane", "lane-a")[0] == 0
    assert json.loads((ledger_dir(root) / "lane-a.json").read_text())["blobs"] == {}, (
        "nothing to record, and nothing invented"
    )
    when = rewrite(root / missing, "# arrived\n", minutes_ago=2)

    code, out, _ = run(capsys, "--check", missing, "--lane", "lane-a")

    assert code == 0, "my own claim"
    assert f"content changed {stale.clock(when.isoformat())} (blob " in out, out
