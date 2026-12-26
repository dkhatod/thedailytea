"""Shared content-keyed fixture pack compositions for focused pack tests.

The memo itself lives in `app.curated.probes.pack_cache` so the pack front door shares the same
seam; this module is the test-facing import that keeps `compose_plans` and `stored_plans`
beside each other for the pack and front-door tests.
"""

from __future__ import annotations

from app.curated.probes.pack_cache import compose_cached as compose_plans
from app.services.curated_compose import stored_plans

__all__ = ["compose_plans", "stored_plans"]
