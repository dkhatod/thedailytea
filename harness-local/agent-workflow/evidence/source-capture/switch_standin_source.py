"""Point the dev profile at the owner-approved BBC Good Food stand-in.

Direct SQL because the dev DB predates tip's `sources.stated_name` column. Scope
is the dev user's profile only; rows are ours from this lane. Prints ids only.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CONFIG = json.loads((HERE / "web-recipe-standin-config.json").read_text())
PROFILE = json.loads((REPO / "harness-local/corpus/real/watching-2026-11-15.json").read_text())["profile_id"]
CONFIG_TEXT = json.dumps(CONFIG, sort_keys=True, separators=(",", ":"))

with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
    user_id = connection.execute(
        "SELECT id::text FROM users WHERE username='dk0368'"
    ).fetchone()[0]
    # Unfollow the earlier, non-approved source from this one profile.
    removed = connection.execute(
        "DELETE FROM profile_sources WHERE profile_id=%s AND user_id=%s"
        " AND source_id IN (SELECT id FROM sources WHERE user_id=%s AND plugin_id='web_recipe'"
        " AND config::text LIKE '%%minimalistbaker%%')",
        (uuid.UUID(PROFILE), uuid.UUID(user_id), uuid.UUID(user_id)),
    ).rowcount
    existing = connection.execute(
        "SELECT id::text FROM sources WHERE user_id=%s AND plugin_id='web_recipe'"
        " AND config::text LIKE '%%bbcgoodfood.com/recipes/easy-pancakes%%'",
        (uuid.UUID(user_id),),
    ).fetchone()
    if existing is None:
        source_id = uuid.uuid4()
        connection.execute(
            "INSERT INTO sources (id,user_id,plugin_id,name,config,tags,enabled,config_hash,created_at,updated_at)"
            " VALUES (%s,%s,%s,%s,%s::jsonb,%s,true,%s,%s,%s)",
            (
                source_id,
                uuid.UUID(user_id),
                "web_recipe",
                "BBC Good Food stand-in",
                CONFIG_TEXT,
                ["web_recipe"],
                hashlib.sha256(CONFIG_TEXT.encode()).hexdigest(),
                datetime.now(UTC),
                datetime.now(UTC),
            ),
        )
    else:
        source_id = uuid.UUID(existing[0])
    connection.execute(
        "INSERT INTO profile_sources (profile_id,source_id,alias,priority,muted,created_at,user_id)"
        " VALUES (%s,%s,%s,1,false,%s,%s) ON CONFLICT (profile_id, source_id) DO NOTHING",
        (uuid.UUID(PROFILE), source_id, "bbc-goodfood-standin", datetime.now(UTC), uuid.UUID(user_id)),
    )
    connection.commit()
print(f"unfollowed_prior={removed} source_id={source_id}")
