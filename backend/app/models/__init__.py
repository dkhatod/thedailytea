from __future__ import annotations

from sqlalchemy import MetaData

Base = MetaData()

from app.models.accounts import (  # noqa: E402
    appearance_prefs,
    auth_throttle,
    music_follows,
    notebook_prefs,
    reader_prefs,
    sessions,
    users,
    weather_prefs,
)
from app.models.editions import (  # noqa: E402
    edition_cuts,
    edition_items,
    edition_page_plans,
    edition_pictures,
    edition_plan_wire,
    editions,
    publication_requests,
    qualification_matches,
    qualifications,
)
from app.models.ingest import item_versions, items  # noqa: E402
from app.models.paper_sections import (  # noqa: E402
    paper_section_graphs,
    paper_sections,
    paper_source_routes,
)
from app.models.papers import (  # noqa: E402
    paper_sources,
    papers,
)
from app.models.platform import (  # noqa: E402
    instance_secrets,
    instance_settings,
    job_requests,
    jobs,
    worker_heartbeat,
)
from app.models.plugins import plugins  # noqa: E402
from app.models.reading import (  # noqa: E402
    item_highlights,
    item_reads,
    note_aside_marks,
    note_marks,
    note_sources,
    notes,
    read_clearings,
)
from app.models.sources import (  # noqa: E402
    connection_states,
    connections,
    recipes,
    source_runs,
    source_state,
    sources,
)

__all__ = [
    "Base",
    "appearance_prefs",
    "auth_throttle",
    "connection_states",
    "connections",
    "edition_cuts",
    "edition_items",
    "edition_page_plans",
    "edition_pictures",
    "edition_plan_wire",
    "editions",
    "instance_secrets",
    "instance_settings",
    "item_highlights",
    "item_reads",
    "item_versions",
    "items",
    "job_requests",
    "jobs",
    "music_follows",
    "note_aside_marks",
    "note_marks",
    "note_sources",
    "notebook_prefs",
    "notes",
    "paper_section_graphs",
    "paper_sections",
    "paper_source_routes",
    "paper_sources",
    "papers",
    "plugins",
    "publication_requests",
    "qualification_matches",
    "qualifications",
    "read_clearings",
    "reader_prefs",
    "recipes",
    "sessions",
    "source_runs",
    "source_state",
    "sources",
    "users",
    "weather_prefs",
    "worker_heartbeat",
]
