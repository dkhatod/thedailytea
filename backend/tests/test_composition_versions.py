"""Item version writes: insert only on a content change (finding B).

**Written before the implementation** (TDD, TASK-0006 code rule (f)).

The external review found that `UNIQUE (item_id, content_hash)` was wrong in
two directions, and `d5` dropped it. This module holds the replacement rule:

- **A hash is a change-detector, not an identity.** A version is written when
  the content hash differs from the *latest* version of that item, not when the
  pair (item, hash) has never been seen. That distinction is what makes A→B→A
  behave: the third fetch must write a new version, because the latest is B.
- **Only declared stable fields are hashed.** A feed that changes a comment
  count or a tracking query parameter has not changed its content, and must not
  produce a version per poll.

The real review case, and the one the old constraint broke:

    fetch 1: content A -> insert (latest = A)
    fetch 2: content B -> insert (latest = B)
    fetch 3: content A -> MUST insert. The latest is B; reverting is a change.
              The old UNIQUE(item_id, content_hash) rejected this row, so the
              latest stayed B while the feed said A.

A→B→A is not hypothetical: feeds re-publish, corrections get reverted, and a
CDN can serve a stale body once.
"""

from __future__ import annotations

from app.composition.versions import (
    STABLE_FIELDS,
    content_hash,
    should_insert_version,
)

# --- Hashing (finding B: hash declared stable fields only) ------------------


def test_hash_ignores_volatile_fields() -> None:
    """A comment count is not content; it must not change the hash.

    Without this, a feed that only bumps "comments: 12 -> 13" writes a new
    version on every poll.
    """
    first = {"title": "Story", "body": "text", "comment_count": 12}
    second = {"title": "Story", "body": "text", "comment_count": 13}
    assert content_hash(first) == content_hash(second)


def test_hash_changes_when_a_stable_field_changes() -> None:
    first = {"title": "Story", "body": "text"}
    second = {"title": "Story", "body": "corrected text"}
    assert content_hash(first) != content_hash(second)


def test_a_changed_story_destination_appends_a_new_version() -> None:
    old = content_hash({"title": "Story", "body": "A summary"})
    new = content_hash({"title": "Story", "body": "A summary", "open_at": "source"})
    assert should_insert_version(new_hash=new, latest_hash=old)
    assert not should_insert_version(new_hash=new, latest_hash=new)


def test_hash_is_stable_across_key_order() -> None:
    """Dict ordering must not leak into the hash."""
    a = {"title": "T", "body": "B"}
    b = {"body": "B", "title": "T"}
    assert content_hash(a) == content_hash(b)


def test_hash_ignores_fields_outside_the_stable_set() -> None:
    """An undeclared field is treated as volatile, by definition.

    This is the conservative direction: a plugin that forgets to declare a
    field gets an occasional redundant version (cheap, deduped by the latest
    check), not a missed correction (silent and wrong).
    """
    base = {"title": "T"}
    assert "tracking_id" not in STABLE_FIELDS
    other = {"title": "T", "tracking_id": "xyz"}
    assert content_hash(base) == content_hash(other)


# --- The insert rule (finding B: compare against the LATEST version) --------


def test_first_version_is_inserted() -> None:
    """No previous version, so the first write always happens."""
    assert should_insert_version(new_hash=content_hash({"title": "A"}), latest_hash=None)


def test_unchanged_content_does_not_insert_a_version() -> None:
    """The common case: a poll that finds nothing new writes nothing."""
    h = content_hash({"title": "A"})
    assert not should_insert_version(new_hash=h, latest_hash=h)


def test_a_to_b_to_a_inserts_every_time() -> None:
    """The bug the old unique constraint caused, as a regression test.

    Each step is compared against the *latest* version, so reverting to a
    previously seen hash is correctly a change.
    """
    a = content_hash({"title": "A"})
    b = content_hash({"title": "B"})

    assert should_insert_version(new_hash=a, latest_hash=None), "fetch 1: A"
    assert should_insert_version(new_hash=b, latest_hash=a), "fetch 2: B"
    assert should_insert_version(new_hash=a, latest_hash=b), "fetch 3: A again"


def test_volatile_only_change_does_not_insert_a_version() -> None:
    """End to end: a comment-count bump is not a new version."""
    latest = content_hash({"title": "T", "comment_count": 1})
    new = content_hash({"title": "T", "comment_count": 2})
    assert not should_insert_version(new_hash=new, latest_hash=latest)


# --- The declared stable field set ------------------------------------------


def test_stable_fields_cover_the_normalized_content() -> None:
    """The set must name the fields a reader would notice changing.

    Kept explicit rather than "everything except a denylist": a new field is
    volatile until someone decides otherwise, which is the safe default.
    """
    assert {"title", "body", "summary", "url", "published_at", "type"} <= STABLE_FIELDS
    assert "comment_count" not in STABLE_FIELDS
    assert "fetched_at" not in STABLE_FIELDS


def test_hash_is_a_sha256_digest() -> None:
    """The stored column is `bytea`, so the hash is bytes, and it is a digest."""
    digest = content_hash({"title": "T"})
    assert isinstance(digest, bytes)
    assert len(digest) == 32, "sha256 produces 32 bytes"


def test_hash_is_deterministic() -> None:
    """The same content hashes the same, every time.

    Asserted as behaviour (equal in, equal out) rather than by recomputing the
    digest in the test: a test that reimplements the function only proves the
    two copies agree, and breaks on any internal change.
    """
    assert content_hash({"title": "T", "body": "B"}) == content_hash({"body": "B", "title": "T"})


def test_different_content_hashes_differently() -> None:
    """Not merely stable: it actually distinguishes content."""
    assert content_hash({"title": "A"}) != content_hash({"title": "B"})
