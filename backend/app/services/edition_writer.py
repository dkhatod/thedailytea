"""Compatibility import: `write_edition` is owned by `app.services.edition_publish`.

ADR-0197 moved the writer there when publishing the precompressed plan slices outgrew
this module's size budget; the one owner is `edition_publish.write_edition`.
"""

from app.services.edition_publish import write_edition as write_edition

__all__ = ["write_edition"]
