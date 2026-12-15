"""Which addresses are identifiers: the pattern, and the names that cannot identify."""

from __future__ import annotations

import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

# RFC 2606 §2-3 (1999) reserves the top-level names `.test`, `.example` and `.invalid`
# plus `example.com/.net/.org`; RFC 6761 §6 (2013) keeps `.localhost` and repeats the
# rest. Nothing under a reserved name can resolve, so an address there cannot identify
# a person — which is why fixtures use one.
#
# Matched against the whole final label and the whole domain, never a substring: a
# reserved *label* inside a real domain (`test.invalid.evil.com`) and a real domain
# that merely contains `example.` are not reserved.
RESERVED_TLDS = frozenset({"test", "example", "invalid", "localhost"})
RESERVED_DOMAINS = frozenset({"example.com", "example.net", "example.org"})


def reserved_domain(address: str) -> bool:
    """Is the address at a name RFC 2606/6761 reserves for tests and documentation?"""
    domain = address.rsplit("@", 1)[-1].lower()
    return domain in RESERVED_DOMAINS or domain.rsplit(".", 1)[-1] in RESERVED_TLDS
