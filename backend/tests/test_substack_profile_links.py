"""A Substack profile link, and Substack's own host (pure; no database).

`substack.com/@<handle>` is the address a publication's page shows today. It is a
profile, not a publication host: Substack answers `/feed` on it with 404 and
redirects the profile page to its app, so the handle is what names the
publication. A dev source stored as `substack.com/@<handle>/feed` failed ingest as
`not_found` for a week while `<handle>.substack.com/feed` answered 200 with a live
feed (TASK-DK0462). Kept beside `test_sources_rules.py`, whose file is at its size
budget.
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
def test_a_substack_profile_link_names_the_publication(raw: str) -> None:
    result = normalize_substack(raw)
    assert result.feed_url == "https://astralcodexten.substack.com/feed"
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
