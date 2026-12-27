from __future__ import annotations

import base64
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

OMITTED_SECRET_FIELDS = (
    "password_hash",
    "token_hash",
    "secrets_encrypted",
    "refresh_token_encrypted",
    "access_token_encrypted",
    "code_verifier_encrypted",
    "payload_encrypted",
)


async def _rows(session: AsyncSession, sql: str, params: dict[str, object]) -> list[dict[str, Any]]:
    result = await session.execute(text(sql), params)
    return [dict(row) for row in result.mappings().all()]


async def export_account(session: AsyncSession, *, user_id: uuid.UUID) -> dict[str, Any]:
    identity = await _rows(
        session,
        "SELECT id, username, timezone, role, onboarded_at, disabled_at, created_at, updated_at,"
        " fetch_policy, fetch_policy_warning_version, fetch_policy_acknowledged_at"
        " FROM users WHERE id = :u",
        {"u": user_id},
    )
    preferences = {
        "appearance": await _rows(
            session,
            "SELECT user_id, time_preference FROM appearance_prefs WHERE user_id = :u",
            {"u": user_id},
        ),
        "weather": await _rows(
            session,
            "SELECT user_id, location_version, label, latitude, longitude, unit, mode"
            " FROM weather_prefs WHERE user_id = :u",
            {"u": user_id},
        ),
        "music_follows": await _rows(
            session,
            "SELECT user_id, schema_version, artists FROM music_follows WHERE user_id = :u",
            {"u": user_id},
        ),
        "reader": await _rows(
            session,
            "SELECT user_id, pace, pages, text_size_px, turn, motion, updated_at"
            " FROM reader_prefs WHERE user_id = :u",
            {"u": user_id},
        ),
        "notebook": await _rows(
            session,
            "SELECT user_id, theme, accent, font, size, width, density, source_mode"
            " FROM notebook_prefs WHERE user_id = :u",
            {"u": user_id},
        ),
    }
    papers = await _rows(
        session,
        "SELECT id, name, schedule, next_compose_at, archived_at, created_at, updated_at"
        " FROM papers WHERE user_id = :u ORDER BY created_at, id",
        {"u": user_id},
    )
    paper_sources = await _rows(
        session,
        "SELECT paper_id, source_id, alias, priority, muted, section_key, treatment, created_at"
        " FROM paper_sources WHERE user_id = :u ORDER BY paper_id, alias",
        {"u": user_id},
    )
    paper_sections = await _rows(
        session,
        "SELECT paper_id, section_key, room, hidden, position, updated_at"
        " FROM paper_sections WHERE user_id = :u ORDER BY paper_id, section_key",
        {"u": user_id},
    )
    sources = await _rows(
        session,
        "SELECT id, plugin_id, name, config, tags, enabled, removed_at, stated_name,"
        " display_alias, created_at, updated_at FROM sources WHERE user_id = :u"
        " ORDER BY created_at, id",
        {"u": user_id},
    )
    recipes = await _rows(
        session,
        "SELECT id, name, recipe, created_at, updated_at FROM recipes"
        " WHERE user_id = :u ORDER BY created_at, id",
        {"u": user_id},
    )
    notes = await _rows(
        session,
        "SELECT id, title, body, properties, created_at, updated_at FROM notes"
        " WHERE user_id = :u ORDER BY created_at, id",
        {"u": user_id},
    )
    note_marks = await _rows(
        session,
        "SELECT note_id, highlight_id, position, created_at FROM note_marks"
        " WHERE user_id = :u ORDER BY note_id, position, created_at",
        {"u": user_id},
    )
    note_sources = await _rows(
        session,
        "SELECT note_id, item_id, item_version_id, position, created_at FROM note_sources"
        " WHERE user_id = :u ORDER BY note_id, position, created_at",
        {"u": user_id},
    )
    note_aside_marks = await _rows(
        session,
        "SELECT note_id, highlight_id, created_at FROM note_aside_marks"
        " WHERE user_id = :u ORDER BY note_id, created_at",
        {"u": user_id},
    )
    item_highlights = await _rows(
        session,
        "SELECT id, item_version_id, block_index, start_offset, end_offset, quote, colour, note,"
        " created_at, updated_at, origin_edition_id, origin_title, origin_url, origin_source_name"
        " FROM item_highlights WHERE user_id = :u ORDER BY created_at, id",
        {"u": user_id},
    )
    item_reads = await _rows(
        session,
        "SELECT edition_id, item_id, read_at, seen_at, passed_at, depth_bp, dismissed_at"
        " FROM item_reads WHERE user_id = :u ORDER BY edition_id, item_id",
        {"u": user_id},
    )
    read_clearings = await _rows(
        session,
        "SELECT scope_key, generation, cleared_at FROM read_clearings"
        " WHERE user_id = :u ORDER BY scope_key",
        {"u": user_id},
    )
    editions = await _rows(
        session,
        "SELECT id, paper_id, number, local_date, composed_at, trigger, scheduled_slot,"
        " style_snapshot, source_snapshot, composition_plan, composition_version,"
        " plan_schema_version, renderer_version, artifact_manifest, replay_recipe,"
        " cut_window_count, cut_seen_count, page_count, notes, created_at"
        " FROM editions WHERE user_id = :u"
        " ORDER BY paper_id, number",
        {"u": user_id},
    )
    edition_items = await _rows(
        session,
        "SELECT edition_id, id, rundown_group, position, item_version_id, reasons"
        " FROM edition_items WHERE user_id = :u ORDER BY edition_id, rundown_group, position",
        {"u": user_id},
    )
    edition_cuts = await _rows(
        session,
        "SELECT id, edition_id, rundown_group, item_version_id, source_id, title_snapshot,"
        " url_snapshot, reasons FROM edition_cuts WHERE user_id = :u ORDER BY edition_id, id",
        {"u": user_id},
    )
    publication_requests = await _rows(
        session,
        "SELECT paper_id, request_key, edition_id, created_at FROM publication_requests"
        " WHERE user_id = :u ORDER BY paper_id, request_key",
        {"u": user_id},
    )
    qualifications = await _rows(
        session,
        "SELECT id, paper_id, source_id, item_id, item_version_id, evidence_key, edition_id,"
        " decided_at"
        " FROM qualifications WHERE user_id = :u ORDER BY decided_at, id",
        {"u": user_id},
    )
    qualification_matches = await _rows(
        session,
        "SELECT qualification_id, rule_key, reason FROM qualification_matches"
        " WHERE user_id = :u ORDER BY qualification_id, rule_key",
        {"u": user_id},
    )
    page_plans = await _rows(
        session,
        "SELECT edition_id, frame_id, page_plan FROM edition_page_plans"
        " WHERE user_id = :u ORDER BY edition_id, frame_id",
        {"u": user_id},
    )
    wire = await _rows(
        session,
        "SELECT edition_id, frame_id, page_n, etag, gzip FROM edition_plan_wire"
        " WHERE user_id = :u ORDER BY edition_id, frame_id, page_n",
        {"u": user_id},
    )
    edition_pictures = await _rows(
        session,
        "SELECT edition_id, digest, source_digest, input_digest, transform, source_transform,"
        " source_url, credit, media_type, width_px, height_px, bytes"
        " FROM edition_pictures WHERE user_id = :u ORDER BY edition_id, digest",
        {"u": user_id},
    )
    for row in edition_pictures:
        row["bytes_base64"] = base64.b64encode(bytes(row.pop("bytes"))).decode("ascii")
    frames: dict[uuid.UUID, dict[str, Any]] = {}
    for row in page_plans:
        frame = frames.setdefault(row["edition_id"], {"page_plans": {}, "wire": []})
        frame["page_plans"][row["frame_id"]] = row["page_plan"]
    for row in wire:
        frame = frames.setdefault(row["edition_id"], {"page_plans": {}, "wire": []})
        frame["wire"].append(
            {
                "frame_id": row["frame_id"],
                "page_n": row["page_n"],
                "etag": row["etag"],
                "gzip_base64": base64.b64encode(bytes(row["gzip"])).decode("ascii"),
            }
        )
    artifacts = [
        {
            "edition_id": edition["id"],
            "manifest": edition["artifact_manifest"],
            **frames.get(edition["id"], {"page_plans": {}, "wire": []}),
        }
        for edition in editions
    ]
    packet = {
        "identity": identity[0] if identity else None,
        "preferences": preferences,
        "papers": papers,
        "paper_sources": paper_sources,
        "paper_sections": paper_sections,
        "sources": sources,
        "recipes": recipes,
        "notes": notes,
        "note_marks": note_marks,
        "note_sources": note_sources,
        "note_aside_marks": note_aside_marks,
        "item_highlights": item_highlights,
        "item_reads": item_reads,
        "read_clearings": read_clearings,
        "editions": editions,
        "edition_items": edition_items,
        "edition_cuts": edition_cuts,
        "publication_requests": publication_requests,
        "qualifications": qualifications,
        "qualification_matches": qualification_matches,
        "edition_pictures": edition_pictures,
    }
    return {"packet": packet, "artifacts": artifacts}
