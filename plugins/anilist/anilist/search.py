"""AniList public user search and profile URL detection (SDK-only)."""

from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import SearchCandidate, SearchQuery, TypedFailure, UrlMatch

API_URL = "https://graphql.anilist.co"
_USERNAME = re.compile(r"^[a-z0-9_-]{1,20}$")


async def _query(ctx, query: str, variables: dict[str, object]) -> dict | TypedFailure:
    """One GraphQL request: its `data`, or the typed reason there is none.

    AniList answers a private or unknown user with HTTP 404 *and* a GraphQL
    error saying which, so the body is read before the status.
    """
    response = await ctx.http.post(
        API_URL,
        json={"query": query, "variables": variables},
        headers={"Accept": "application/json"},
    )
    if response.status_code == 429:
        return TypedFailure("rate_limited", "http 429")
    try:
        document = json.loads(response.content)
    except ValueError:
        document = None
    if isinstance(document, dict):
        failure = _graphql_failure(document.get("errors"))
        if failure is not None:
            return failure
    status = http_failure(response.status_code)
    if status is not None:
        return status
    data = document.get("data") if isinstance(document, dict) else None
    if not isinstance(data, dict):
        return TypedFailure("parse_error", "anilist answer has no data")
    return data


def _graphql_failure(errors: object) -> TypedFailure | None:
    if not isinstance(errors, list) or not errors:
        return None
    messages = [str(e.get("message", "")) for e in errors if isinstance(e, dict)]
    statuses = [e.get("status") for e in errors if isinstance(e, dict)]
    if any(m.strip().lower() == "private user" for m in messages):
        return TypedFailure("auth_required", "anilist profile is private")
    if 429 in statuses:
        return TypedFailure("rate_limited", "anilist rate limit")
    if 404 in statuses or any(m.strip().lower().startswith("not found") for m in messages):
        return TypedFailure("not_found", "anilist user not found")
    return TypedFailure("parse_error", "anilist refused the query")


SEARCH_QUERY = """
query ($search: String, $perPage: Int) {
  Page(page: 1, perPage: $perPage) {
    users(search: $search, sort: SEARCH_MATCH) {
      id
      name
      siteUrl
      avatar { medium large }
    }
  }
}
"""


def _https(value: object) -> str | None:
    return value if isinstance(value, str) and value.startswith("https://") else None


def match_url(value: str) -> UrlMatch | None:
    """An AniList profile address as its lowercase username; no network."""
    raw = value.strip()
    if not raw:
        return None
    try:
        parts = urlsplit(raw if "://" in raw else f"https://{raw}")
    except ValueError:
        return None
    if (parts.hostname or "").lower() not in ("anilist.co", "www.anilist.co"):
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if len(segments) < 2 or segments[0].lower() != "user":
        return None
    username = segments[1].lower()
    if not _USERNAME.match(username):
        return None
    return UrlMatch(
        config={"username": username},
        source_name=f"AniList · {username}"[:100],
        canonical_url=f"https://anilist.co/user/{username}",
    )


async def search(ctx, query: SearchQuery) -> list[SearchCandidate] | TypedFailure:
    """Public AniList user lookup through its GraphQL API."""
    text = query.text.strip()
    if not text:
        return TypedFailure("schema_violation", "search query is empty")
    limit = max(1, min(query.limit, 10))
    data = await _query(ctx, SEARCH_QUERY, {"search": text, "perPage": min(limit * 2, 25)})
    if isinstance(data, TypedFailure):
        return data
    block = data.get("Page")
    users = block.get("users") if isinstance(block, dict) else None
    if not isinstance(users, list):
        return TypedFailure("parse_error", "anilist answer has no user list")
    found: list[SearchCandidate] = []
    for user in users:
        if not isinstance(user, dict):
            continue
        name = user.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        username = name.strip().lower()
        if not _USERNAME.match(username):
            continue
        raw_id = user.get("id")
        identity = (
            str(raw_id) if isinstance(raw_id, int) and not isinstance(raw_id, bool) else username
        )
        avatar = user.get("avatar")
        image = avatar.get("large") if isinstance(avatar, dict) else None
        found.append(
            {
                "id": identity,
                "display_name": name.strip()[:100],
                "source_name": name.strip()[:100],
                "config": {"username": username},
                "avatar_url": _https(image),
                "url": _https(user.get("siteUrl")),
            }
        )
        if len(found) >= limit:
            break
    return found
