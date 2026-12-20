"""The form direction a desk prints its letterhead in: its own route, else none.

A page a composition drew is a department's page, so it carries that department's marks. A desk
no route speaks for (a second paper's shape, a style without routes) prints no marks: borrowing a
parent's letterhead would put the Watching hand on YouTube's page and make the mark lie about
whose page it is. A desk that wants a letterhead states `form_routes` in its row.
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.style import Style


def direction_of(
    editorial: EditorialPlan | None, style: Style, desk_id: str
) -> FormDirection | None:
    """The form direction this desk prints its letterhead in, or None when no route names it."""
    if editorial is None:
        return None
    art = editorial.art
    route_of = {row.route_id: row.desk_id for row in style.form_routes}
    return next((one for one in art.forms if route_of.get(one.route_id) == desk_id), None)
