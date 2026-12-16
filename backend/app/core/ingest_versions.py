"""Item version writes: content hashing and the insert-on-change rule.

External review, finding B (`d5` dropped the wrong constraint; this is the
replacement rule).

A version row is written only when the content **changed**, where "changed"
means: the new hash differs from the latest version's hash for that item.

Why not `UNIQUE (item_id, content_hash)`: that is a set-membership test, not a
change test. It rejects a legitimate A→B→A reversion, leaving the *latest*
version stuck at B while the feed says A. See `d5` and the regression test
`test_a_to_b_to_a_inserts_every_time`.

Why hash a declared field set rather than the whole payload: feeds carry
volatile fields (comment counts, tracking parameters, view counts). Hashing
them writes a version on every poll for content that did not change. The set is
an **allowlist**: a field is volatile until someone decides it is content, so a
field omitted from the allowlist does not create a version when it changes.
Fields used by readers and composition must therefore be included.

The stored column is `bytea`, so the hash is bytes.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

# The field names that count as content. Everything else is volatile.
# `type` is included because an item reclassified from `article` to
# `status_event` renders differently, even with identical text.
STABLE_FIELDS: frozenset[str] = frozenset(
    {
        "title",
        "body",
        "summary",
        "url",
        "published_at",
        "type",
        "schema_version",
        "payload_published_at",
        "starts_at",
        "location",
        "image",
        "thumbnail",
        "byline",
        "author",
        "tags",
        "channel",
        "show",
        "length_hint",
        "repository",
        "version",
        "service",
        "status",
        "subtitle",
        "place",
        "badge",
        # What the source states about the story (ADR-0134 §1.2, §1.4): they decide its desk
        # and its price, so a payload that gains them is a new version.
        "topics",
        "coverage",
        # Opening on the source rather than in the paper is reader-visible.
        "open_at",
        # The paywall claim decides whether the item may print at all
        # (docs/adr/0070), so a change in it is a change of content: proof lost,
        # proof recovered, or a preview replaced by the whole post.
        "paywall",
    }
)


def content_hash(payload: dict[str, Any]) -> bytes:
    """Hash the declared stable fields of a normalized payload.

    Canonical JSON (sorted keys, no whitespace, `str` fallback for datetimes)
    so the same logical content always hashes the same regardless of key order
    or how a plugin serialised a value.
    """
    stable = {key: payload[key] for key in sorted(STABLE_FIELDS) if key in payload}
    canonical = json.dumps(stable, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).digest()


def should_insert_version(*, new_hash: bytes, latest_hash: bytes | None) -> bool:
    """True when this fetch's content differs from the latest stored version.

    `latest_hash is None` means the item has no versions yet, so the first
    write always happens. Otherwise the comparison is against the **latest**
    version only — never against the set of all historical hashes, which is the
    mistake the old unique constraint encoded.
    """
    return latest_hash is None or new_hash != latest_hash
