from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade() -> None:
    op.execute(
        """
CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;
CREATE FUNCTION guard_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'item_versions' THEN
        IF (to_jsonb(OLD) - 'source_run_id' - 'search_text')
             IS NOT DISTINCT FROM (to_jsonb(NEW) - 'source_run_id' - 'search_text')
           AND OLD.source_run_id IS NOT NULL AND NEW.source_run_id IS NULL THEN
            RETURN NEW;
        END IF;
    ELSIF TG_TABLE_NAME = 'edition_cuts' THEN
        IF (to_jsonb(OLD) - 'item_version_id' - 'source_id')
             IS NOT DISTINCT FROM (to_jsonb(NEW) - 'item_version_id' - 'source_id')
           AND (NEW.item_version_id IS NOT DISTINCT FROM OLD.item_version_id
                OR (OLD.item_version_id IS NOT NULL AND NEW.item_version_id IS NULL))
           AND (NEW.source_id IS NOT DISTINCT FROM OLD.source_id
                OR (OLD.source_id IS NOT NULL AND NEW.source_id IS NULL))
           AND (OLD.item_version_id IS NOT NULL AND NEW.item_version_id IS NULL
                OR OLD.source_id IS NOT NULL AND NEW.source_id IS NULL) THEN
            RETURN NEW;
        END IF;
    ELSIF TG_TABLE_NAME = 'qualifications' THEN
        IF (to_jsonb(OLD) - 'edition_id') IS NOT DISTINCT FROM (to_jsonb(NEW) - 'edition_id')
           AND OLD.edition_id IS NOT NULL AND NEW.edition_id IS NULL THEN
            RETURN NEW;
        END IF;
    END IF;
    RAISE EXCEPTION 'append-only table % refuses UPDATE', TG_TABLE_NAME
        USING ERRCODE = 'raise_exception';
END;
$$;
"""
    )

    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        """
CREATE FUNCTION item_version_search_text(title text, payload jsonb) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT concat_ws(chr(10),
    title,
    CASE WHEN jsonb_typeof(payload->'summary') = 'string'
         THEN payload->>'summary' END,
    (
      SELECT string_agg(part, chr(10))
      FROM (
        SELECT CASE
          WHEN b.value->>'kind' = 'list' THEN (
            SELECT string_agg(entry.value #>> '{}', chr(10))
            FROM jsonb_array_elements(
              CASE WHEN jsonb_typeof(b.value->'items') = 'array'
                   THEN b.value->'items' ELSE '[]'::jsonb END
            ) AS entry(value)
            WHERE jsonb_typeof(entry.value) = 'string'
          )
          WHEN b.value->>'kind' IN ('paragraph', 'heading', 'quote', 'code')
               AND jsonb_typeof(b.value->'text') = 'string'
          THEN b.value->>'text'
        END AS part
        FROM jsonb_array_elements(
          CASE WHEN jsonb_typeof(payload->'body') = 'array'
               THEN payload->'body' ELSE '[]'::jsonb END
        ) AS b(value)
      ) parts
      WHERE part IS NOT NULL
    )
  );
$$;
"""
    )
    op.execute(
        "ALTER TABLE item_versions ADD COLUMN search_text text GENERATED ALWAYS AS"
        " (item_version_search_text(title, payload)) STORED NOT NULL"
    )

    op.create_index("sessions_expires_at_idx", "sessions", ["expires_at"])
    op.create_index("sessions_user_id_idx", "sessions", ["user_id"])
    op.create_index("auth_throttle_window_start_idx", "auth_throttle", ["window_start"])
    op.create_index(
        "papers_due_idx",
        "papers",
        ["next_compose_at"],
        postgresql_where=sa.text("archived_at IS NULL AND next_compose_at IS NOT NULL"),
    )
    op.create_index("papers_user_id_idx", "papers", ["user_id"])
    op.create_index(
        "sources_config_hash_uq", "sources", ["user_id", "plugin_id", "config_hash"], unique=True
    )
    op.create_index("sources_user_id_idx", "sources", ["user_id"])
    op.create_index("sources_user_name_idx", "sources", ["user_id", sa.text("lower(name)"), "id"])
    op.create_index(
        "source_state_due_idx",
        "source_state",
        ["next_fetch_at"],
        postgresql_where=sa.text("next_fetch_at IS NOT NULL"),
    )
    op.create_index("source_state_user_id_idx", "source_state", ["user_id"])
    op.create_index(
        "source_runs_source_started_idx", "source_runs", ["source_id", sa.text("started_at DESC")]
    )
    op.create_index("source_runs_user_id_idx", "source_runs", ["user_id"])
    op.create_index("connection_states_expires_at_idx", "connection_states", ["expires_at"])
    op.create_index("recipes_user_id_created_idx", "recipes", ["user_id", "created_at"])
    op.create_index("items_source_created_idx", "items", ["source_id", sa.text("created_at DESC")])
    op.create_index("items_user_id_idx", "items", ["user_id"])
    op.create_index(
        "items_user_created_idx",
        "items",
        ["user_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "item_versions_search_text_trgm_idx",
        "item_versions",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
    )
    op.create_index(
        "item_versions_source_run_idx",
        "item_versions",
        ["source_run_id", "user_id"],
        postgresql_where=sa.text("source_run_id IS NOT NULL"),
    )
    op.create_index(
        "item_versions_uid_canonical_idx",
        "item_versions",
        ["user_id", "canonical_url"],
        postgresql_where=sa.text("canonical_url IS NOT NULL"),
    )
    op.create_index("item_versions_user_id_idx", "item_versions", ["user_id"])
    op.create_index(
        "editions_list_idx",
        "editions",
        ["paper_id", "user_id", sa.text("composed_at DESC"), sa.text("id DESC")],
    )
    op.create_index("editions_paper_date_idx", "editions", ["paper_id", sa.text("local_date DESC")])
    op.create_index("editions_user_id_idx", "editions", ["user_id"])
    op.create_index("edition_items_user_id_idx", "edition_items", ["user_id"])
    op.create_index(
        "edition_items_version_user_idx", "edition_items", ["item_version_id", "user_id"]
    )
    op.create_index("edition_cuts_edition_user_idx", "edition_cuts", ["edition_id", "user_id"])
    op.create_index(
        "edition_cuts_item_version_user_idx",
        "edition_cuts",
        ["item_version_id", "user_id"],
        postgresql_where=sa.text("item_version_id IS NOT NULL"),
    )
    op.create_index(
        "edition_cuts_source_user_idx",
        "edition_cuts",
        ["source_id", "user_id"],
        postgresql_where=sa.text("source_id IS NOT NULL"),
    )
    op.create_index("edition_cuts_user_id_idx", "edition_cuts", ["user_id"])
    op.create_index("idx_edition_page_plans_user", "edition_page_plans", ["user_id", "edition_id"])
    op.create_index("idx_edition_plan_wire_user", "edition_plan_wire", ["user_id", "edition_id"])
    op.create_index("idx_edition_pictures_user", "edition_pictures", ["user_id", "edition_id"])
    op.create_index(
        "publication_requests_paper_user_idx", "publication_requests", ["paper_id", "user_id"]
    )
    op.create_index("qualifications_edition_user_idx", "qualifications", ["edition_id", "user_id"])
    op.create_index("qualifications_paper_user_idx", "qualifications", ["paper_id", "user_id"])
    op.create_index("qualifications_user_id_idx", "qualifications", ["user_id"])
    op.create_index("qualification_matches_user_id_idx", "qualification_matches", ["user_id"])
    op.create_index("item_reads_edition_idx", "item_reads", ["user_id", "edition_id"])
    op.create_index("item_reads_edition_rev_idx", "item_reads", ["edition_id", "user_id"])
    op.create_index("item_reads_item_idx", "item_reads", ["user_id", "item_id"])
    op.create_index("item_reads_item_rev_idx", "item_reads", ["item_id", "user_id"])
    op.create_index(
        "item_highlights_origin_idx",
        "item_highlights",
        ["origin_edition_id", "user_id"],
        postgresql_where=sa.text("origin_edition_id IS NOT NULL"),
    )
    op.create_index(
        "item_highlights_version_idx", "item_highlights", ["item_version_id", "block_index"]
    )
    op.create_index("note_marks_highlight_user_idx", "note_marks", ["highlight_id", "user_id"])
    op.create_index("note_sources_item_user_idx", "note_sources", ["item_id", "user_id"])
    op.create_index(
        "note_sources_item_version_user_idx", "note_sources", ["item_version_id", "user_id"]
    )
    op.create_index(
        "note_aside_marks_highlight_user_idx", "note_aside_marks", ["highlight_id", "user_id"]
    )
    op.create_index(
        "jobs_dedupe_active_uq",
        "jobs",
        ["dedupe_key"],
        unique=True,
        postgresql_where=sa.text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
    )
    op.create_index(
        "jobs_pending_run_at_idx",
        "jobs",
        ["run_at", "id"],
        postgresql_where=sa.text("state = 'pending'"),
    )
    op.create_index(
        "jobs_stale_running_idx",
        "jobs",
        ["locked_at"],
        postgresql_where=sa.text("state = 'running'"),
    )
    op.create_index(
        "jobs_user_id_idx", "jobs", ["user_id"], postgresql_where=sa.text("user_id IS NOT NULL")
    )
    op.create_index("job_requests_user_job_idx", "job_requests", ["user_id", "job_id"])
    op.create_index("paper_sources_paper_user_idx", "paper_sources", ["paper_id", "user_id"])
    op.create_index("paper_sources_source_user_idx", "paper_sources", ["source_id", "user_id"])
    op.create_index("paper_sections_paper_user_idx", "paper_sections", ["paper_id", "user_id"])
    op.create_index(
        "paper_source_routes_paper_user_idx",
        "paper_source_routes",
        ["paper_id", "user_id"],
    )

    op.execute(
        "CREATE TRIGGER users_set_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE "
        "FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER papers_set_updated_at BEFORE UPDATE ON papers FOR EACH ROW EXECUTE "
        "FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER paper_sections_set_updated_at BEFORE UPDATE ON paper_sections FOR "
        "EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER paper_source_routes_set_updated_at BEFORE UPDATE ON paper_source_routes "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER paper_section_graphs_set_updated_at BEFORE UPDATE ON paper_section_graphs "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER sources_set_updated_at BEFORE UPDATE ON sources FOR EACH ROW "
        "EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER source_state_set_updated_at BEFORE UPDATE ON source_state FOR EACH "
        "ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER connections_set_updated_at BEFORE UPDATE ON connections FOR EACH "
        "ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER recipes_set_updated_at BEFORE UPDATE ON recipes FOR EACH ROW "
        "EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER item_highlights_set_updated_at BEFORE UPDATE ON item_highlights "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER notes_set_updated_at BEFORE UPDATE ON notes FOR EACH ROW EXECUTE "
        "FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER reader_prefs_set_updated_at BEFORE UPDATE ON reader_prefs FOR EACH "
        "ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER jobs_set_updated_at BEFORE UPDATE ON jobs FOR EACH ROW EXECUTE "
        "FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER instance_settings_set_updated_at BEFORE UPDATE ON "
        "instance_settings FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER instance_secrets_set_updated_at BEFORE UPDATE ON instance_secrets "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )
    op.execute(
        "CREATE TRIGGER editions_append_guard BEFORE UPDATE ON editions FOR EACH ROW "
        "EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER item_versions_append_guard BEFORE UPDATE ON item_versions FOR EACH "
        "ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER edition_cuts_append_guard BEFORE UPDATE ON edition_cuts FOR EACH "
        "ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER edition_items_append_guard BEFORE UPDATE ON edition_items FOR EACH "
        "ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER edition_page_plans_append_guard BEFORE UPDATE ON "
        "edition_page_plans FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER edition_plan_wire_append_guard BEFORE UPDATE ON edition_plan_wire "
        "FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER edition_pictures_append_guard BEFORE UPDATE ON edition_pictures "
        "FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER publication_requests_append_guard BEFORE UPDATE ON "
        "publication_requests FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER qualifications_append_guard BEFORE UPDATE ON qualifications FOR "
        "EACH ROW EXECUTE FUNCTION guard_append_only()"
    )
    op.execute(
        "CREATE TRIGGER qualification_matches_append_guard BEFORE UPDATE ON "
        "qualification_matches FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
    )


def downgrade() -> None:
    raise NotImplementedError("baseline downgrade is unsupported")
