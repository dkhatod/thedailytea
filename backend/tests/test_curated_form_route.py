"""FormRoute lane 1: one typed route, one art authority, one scoped zone truth.

Five red tests from the approved card (`formroute-design/DESIGN.md` §8). The imports
are inside each test and report a failed test, not a collection error, when the
contract is absent: the red output must name the missing behaviour.
"""

from __future__ import annotations

import copy
import uuid

import pytest

from app.curated.editor.desks import DESK_IDS
from app.curated.styles import load_style
from app.repositories.editions import Profile
from tests.curated_form_fixtures import DIRECTION, ROUTE


def _route_api():
    try:
        from app.curated.contracts.form_route import FormRoute, FormRouteError
        from app.curated.editor.route import require_form_reasons, validate_route
    except (ImportError, AttributeError) as error:
        pytest.fail(f"FormRoute contracts and validate_route are absent: {error}")
    return FormRoute, FormRouteError, validate_route, require_form_reasons


def _route(**changes: object):
    FormRoute, _, _, _ = _route_api()
    document = copy.deepcopy(ROUTE)
    for path, value in changes.items():
        document[path] = value
    return FormRoute.model_validate(document)


def test_route_refuses_unknown_fact_path() -> None:
    """A route may not reach into a payload by name: only the typed allowlist resolves."""
    _, FormRouteError, validate_route, _ = _route_api()
    route = _route(predicates=[{"path": "payload.ordinal", "op": "present"}])
    with pytest.raises(FormRouteError) as caught:
        validate_route(route, load_style(), DESK_IDS)
    assert caught.value.code == "route.unknown_fact_path"
    assert caught.value.params["path"] == "payload.ordinal"


def test_valid_route_loads() -> None:
    """The card's fixture is valid against the loaded house style."""
    _, _, validate_route, _ = _route_api()
    assert validate_route(_route(), load_style(), DESK_IDS) is None


def test_route_without_reason_is_refused() -> None:
    """A rule-chosen kicker without its `art.form_kicker` reason is a refused choice."""
    try:
        from app.curated.contracts.common import Reason
        from app.curated.contracts.editorial import ArtDirection
        from app.curated.contracts.form_grammar import FormDirection
    except (ImportError, AttributeError) as error:
        pytest.fail(f"one art authority has no form direction contract: {error}")
    _, FormRouteError, _, require_form_reasons = _route_api()
    document = copy.deepcopy(DIRECTION)
    document["reasons"] = [
        Reason(kind="art", code=f"art.form_{code}", params={})
        for code in ("plane", "fill", "scale", "palette")
    ]
    direction = ArtDirection(forms=[FormDirection.model_validate(document)])
    with pytest.raises(FormRouteError) as caught:
        require_form_reasons(direction)
    assert caught.value.code == "route.reason_missing"
    assert caught.value.params["route_id"] == "watch.grid"
    assert caught.value.params["code"] == "art.form_kicker"


class _UserRow:
    """The one value `ProfileRepository.owner_timezone()` reads."""

    def scalar_one_or_none(self) -> str:
        return "Europe/Lisbon"


class _RecordingSession:
    """Records the scoped read instead of opening a database connection."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def execute(self, statement: object, params: object = None) -> _UserRow:
        self.calls.append((str(statement), dict(params or {})))
        return _UserRow()


async def test_zone_uses_user_row() -> None:
    """The compose resolver takes the user row's zone, not the profile's schedule copy."""
    from zoneinfo import ZoneInfo

    from app.services import compose

    resolver = getattr(compose, "_owner_timezone", None)
    if resolver is None:
        pytest.fail("compose has no owner timezone resolver")
    profile = Profile(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="dev paper",
        layout={},
        schedule={"timezone": "America/New_York"},
    )
    session = _RecordingSession()
    try:
        result = resolver(session, profile)
    except TypeError as error:
        pytest.fail(f"the resolver cannot read the scoped users row: {error}")
    if hasattr(result, "__await__"):
        result = await result
    assert result == ZoneInfo("Europe/Lisbon")
    assert len(session.calls) == 1
    sql, params = session.calls[0]
    assert "FROM users" in sql
    assert params == {"user_id": profile.user_id}
