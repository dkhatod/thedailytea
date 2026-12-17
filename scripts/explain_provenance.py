"""The provenance table's public door: `Provenance` and every `make` target's three facts.

The rows are data and live in `explain_provenance_rows.py`; they moved there when the 700-line
ceiling met the union of the `land-train` and `grab-probe` rows. This module re-exports both
names, so a caller that imported `explain_provenance.Provenance` or `.PROVENANCE` is unchanged.
"""

from __future__ import annotations

from explain_provenance_rows import (  # pyrefly: ignore[missing-import]
    PROVENANCE,
    Provenance,
)

__all__ = ["PROVENANCE", "Provenance"]
