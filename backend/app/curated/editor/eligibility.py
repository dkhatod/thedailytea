"""The one eligibility verdict: `eligibility_of` lives in `eligibility_rule.py`.

This module stays as the stable import path (`editor.eligibility.eligibility_of`); the rule
and its bounded identity memo sit in `eligibility_rule.py` so each module stays small.
"""

from __future__ import annotations

from .eligibility_rule import Eligibility, eligibility_of

__all__ = ["Eligibility", "eligibility_of"]
