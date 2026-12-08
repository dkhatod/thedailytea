"""A Substack profile link, and Substack's own host (pure; no database).

`substack.com/@<handle>` is the address a publication's page shows today, and it is a
**profile, not a publication host**: Substack answers `/feed` on it with 404 and
redirects the profile page to its app. So the handle can never be turned into a feed
address here — `@caseynewton` writes Platformer, and no rule turns that into
`caseynewton.substack.com`.

What the app does instead (ADR-0077): the profile link is stored as the source's
`url`, and the `substack` plugin asks Substack's public profile which publication it
writes (`primaryPublication`), then reads that feed. `test_plugin_substack.py` proves
that resolution, including a custom domain and a profile that names none.

Found the hard way (TASK-DK0462): a dev source stored as `substack.com/@<handle>/feed`
failed ingest as `not_found` for a week, while the publication's own feed answered
200. Kept beside `test_sources_rules.py`, whose file is at its size budget.
"""

from __future__ import annotations

import pytest

from app.core.sources import InvalidSourceError
from app.core.sources.substack import normalize_substack


@pytest.mark.parametrize(
    "raw",
    [
        "substack.com/@astralcodexten",
        "https://substack.com/@astralcodexten",
        "https://substack.com/@astralcodexten/feed",
        "https://www.substack.com/@AstralCodexTen",
    ],
)
def test_a_substack_profile_link_is_kept_for_the_plugin_to_resolve(raw: str) -> None:
    result = normalize_substack(raw)
    assert result.feed_url == "https://substack.com/@astralcodexten"
    assert result.alias == "astralcodexten"
    assert result.name == "astralcodexten"


@pytest.mark.parametrize(
    "raw",
    [
        "https://substack.com",
        "https://substack.com/feed",
        "https://substack.com/search/df?searching=profile",
    ],
)
def test_substacks_own_host_is_refused_without_a_profile_handle(raw: str) -> None:
    """Substack's own host has no publication, so there is no feed to guess."""
    with pytest.raises(InvalidSourceError) as exc:
        normalize_substack(raw)
    assert exc.value.code == "invalid_source"
    assert exc.value.http_status == 422
