"""RFC 8785 JSON Canonicalization Scheme for stored Tea artifacts.

The byte rule every manifest digest and plan descriptor depends on. The implementation is
owned by `app.curated.contracts.canonical` so pure curated contracts can digest without
importing the services layer; this module keeps the stored-artifact import path.
"""

from __future__ import annotations

from app.curated.contracts.canonical import CanonicalizationError, jcs_bytes

__all__ = ["CanonicalizationError", "jcs_bytes"]
