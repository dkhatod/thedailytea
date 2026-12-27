"""Tenant-scope guard witnesses: red-first static cases, manifest audit, and Postgres proof.

Static cases are data rows: adding a repository fixture extends the witness without new test
code. The slow Postgres witness runs only when TEST_DATABASE_URL names a disposable database
at Alembic head; it proves the post-fix pair predicate, the scoped profile/number reads, the
composite-FK rejection behind the payload-write manifest entry, and the publication receipt
paper binding (wrong paper refused, matching paper accepted).
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]

from scripts import check_tenant_scope as guard  # noqa: E402

from harness.core.proc import run  # noqa: E402  # pyrefly: ignore[missing-import]

UNSCOPED_EDITION_SOURCE = """
from sqlalchemy import text


class EditionReadRepo:
    def __init__(self, session):
        self._session = session

    async def _profile(self, profile_id, *, for_update=False):
        statement = (
            "SELECT id, user_id FROM papers WHERE id = :p"
            + (" FOR UPDATE" if for_update else "")
        )
        return await self._session.execute(text(statement), {"p": profile_id})

    async def lock_profile(self, profile_id):
        return await self._profile(profile_id, for_update=True)

    async def read_profile(self, profile_id):
        return await self._profile(profile_id, for_update=False)

    async def next_edition_number(self, profile_id):
        number = await self._session.scalar(
            text("SELECT COALESCE(MAX(number), 0) + 1 FROM editions WHERE paper_id = :p"),
            {"p": profile_id},
        )
        return int(number)

    async def load_pool(self, *, profile_id, user_id, source_ids):
        rows = await self._session.execute(
            text(
                "SELECT i.id FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " JOIN paper_sources ps ON ps.source_id = i.source_id AND ps.paper_id = :p"
                " WHERE i.user_id = :u AND ps.source_id = ANY(:ids)"
            ),
            {"p": profile_id, "u": user_id, "ids": source_ids},
        )
        return rows


class EditionWriteRepo:
    def __init__(self, session):
        self._session = session

    async def set_next_compose_at(self, profile_id, when):
        await self._session.execute(
            text("UPDATE papers SET next_compose_at = :t WHERE id = :p"),
            {"p": profile_id, "t": when},
        )
"""

SCOPED_EDITION_SOURCE = """
from sqlalchemy import text


class EditionReadRepo:
    def __init__(self, session):
        self._session = session

    async def _profile(self, profile_id, *, for_update=False):
        statement = (
            "SELECT id, user_id FROM papers WHERE id = :p AND user_id = :u"
            + (" FOR UPDATE" if for_update else "")
        )
        return await self._session.execute(
            text(statement), {"p": profile_id, "u": self._user_id}
        )

    async def lock_profile(self, profile_id):
        return await self._profile(profile_id, for_update=True)

    async def read_profile(self, profile_id):
        return await self._profile(profile_id, for_update=False)

    async def next_edition_number(self, profile_id):
        number = await self._session.scalar(
            text(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM editions"
                " WHERE paper_id = :p AND user_id = :u"
            ),
            {"p": profile_id, "u": self._user_id},
        )
        return int(number)

    async def load_pool(self, *, profile_id, user_id, source_ids):
        rows = await self._session.execute(
            text(
                "SELECT i.id FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " JOIN paper_sources ps ON ps.source_id = i.source_id"
                "   AND ps.paper_id = :p AND ps.user_id = :u"
                " WHERE i.user_id = :u AND ps.source_id = ANY(:ids)"
            ),
            {"p": profile_id, "u": user_id, "ids": source_ids},
        )
        return rows
"""

SCOPED_WITH_NEW_UNSCOPED_METHOD = (
    SCOPED_EDITION_SOURCE  # noqa: S608
    + """

    async def foreign_number(self, profile_id):
        number = await self._session.scalar(
            text("SELECT COALESCE(MAX(number), 0) + 1 FROM editions WHERE paper_id = :p"),
            {"p": profile_id},
        )
        return int(number)
"""
)

TAUTOLOGICAL_SCOPE_SOURCE = """
from sqlalchemy import select, text
from app.models import papers


class EditionReadRepo:
    def __init__(self, session):
        self._session = session

    async def order_token(self, profile_id):
        return await self._session.execute(
            text("SELECT id FROM papers WHERE id = :p ORDER BY user_id"),
            {"p": profile_id},
        )

    async def join_equality(self, profile_id):
        return await self._session.execute(
            text(
                "SELECT a.id FROM papers a JOIN papers b"
                " ON a.user_id = b.user_id WHERE a.id = :p"
            ),
            {"p": profile_id},
        )

    async def core_self_equality(self):
        return await self._session.execute(
            select(papers).where(papers.c.user_id == papers.c.user_id)
        )

    async def core_order_only(self):
        return await self._session.execute(select(papers).order_by(papers.c.user_id))
"""

UNQUALIFIED_PAIR_SOURCE = """
from sqlalchemy import text


class EditionReadRepo:
    def __init__(self, session):
        self._session = session

    async def unscoped_unqualified_pair(self, *, profile_id, user_id):
        return await self._session.execute(
            text(
                "SELECT ps.source_id FROM paper_sources"
                " JOIN items i ON i.source_id = ps.source_id"
                " WHERE i.user_id = :u AND paper_id = :p"
            ),
            {"p": profile_id, "u": user_id},
        )

    async def single_table_pair_without_scope(self, profile_id):
        return await self._session.execute(
            text("SELECT source_id FROM paper_sources WHERE paper_id = :p"),
            {"p": profile_id},
        )
"""

MULTI_HOP_DELEGATION_SOURCE = """
from sqlalchemy import text


class ChainRepo:
    def __init__(self, session):
        self._session = session

    async def a(self, profile_id):
        return await self.b(profile_id)

    async def b(self, profile_id):
        return await self.c(profile_id)

    async def c(self, profile_id):
        return await self._session.execute(
            text("SELECT id FROM papers WHERE id = :p"),
            {"p": profile_id},
        )
"""

SCOPED_CORE_AND_JOIN_SOURCE = """
from sqlalchemy import insert, select, text
from app.models import papers


class EditionReadRepo:
    def __init__(self, session, user_id):
        self._session = session
        self._user_id = user_id

    async def core_scoped(self):
        return await self._session.execute(
            select(papers).where(papers.c.user_id == self._user_id)
        )

    async def core_insert_scoped(self):
        await self._session.execute(
            insert(papers).values(id=self._user_id, user_id=self._user_id)
        )

    async def joined_pair_scoped(self, *, profile_id):
        return await self._session.execute(
            text(
                "SELECT s.id FROM sources s JOIN paper_sources ps"
                " ON ps.user_id = s.user_id"
                " WHERE s.user_id = :u AND ps.paper_id = :p"
            ),
            {"p": profile_id, "u": self._user_id},
        )
"""

WITNESSES: tuple[dict[str, Any], ...] = (
    {
        "name": "known_unscoped_edition_accessors",
        "sources": {"editions.py": UNSCOPED_EDITION_SOURCE},
        "exit_code": 1,
        "must_contain": (
            "EditionReadRepo._profile [UNSCOPED]",
            "EditionReadRepo.lock_profile [UNSCOPED]",
            "EditionReadRepo.read_profile [UNSCOPED]",
            "EditionReadRepo.next_edition_number [UNSCOPED]",
            "EditionWriteRepo.set_next_compose_at [UNSCOPED]",
        ),
    },
    {
        "name": "edition_pair_gap_join_alias",
        "sources": {"editions.py": UNSCOPED_EDITION_SOURCE},
        "exit_code": 1,
        "must_contain": (
            "EditionReadRepo.load_pool [PAIR_GAP]",
            "paper_sources ps",
        ),
    },
    {
        "name": "scoped_edition_replacement",
        "sources": {"editions.py": SCOPED_EDITION_SOURCE},
        "exit_code": 0,
        "must_contain": ("tenant_scope: clean",),
    },
    {
        "name": "new_unscoped_method_in_scoped_tree",
        "sources": {"editions.py": SCOPED_WITH_NEW_UNSCOPED_METHOD},
        "exit_code": 1,
        "must_contain": ("EditionReadRepo.foreign_number [UNSCOPED]",),
    },
    {
        "name": "tautological_scope_predicates",
        "sources": {"editions.py": TAUTOLOGICAL_SCOPE_SOURCE},
        "exit_code": 1,
        "must_contain": (
            "EditionReadRepo.order_token [UNSCOPED]",
            "EditionReadRepo.join_equality [UNSCOPED]",
            "EditionReadRepo.core_self_equality [UNSCOPED]",
            "EditionReadRepo.core_order_only [UNSCOPED]",
        ),
    },
    {
        "name": "unqualified_pair_reference",
        "sources": {"editions.py": UNQUALIFIED_PAIR_SOURCE},
        "exit_code": 1,
        "must_contain": (
            "EditionReadRepo.unscoped_unqualified_pair [PAIR_GAP]",
            "paper_sources",
            "EditionReadRepo.single_table_pair_without_scope [PAIR_GAP]",
        ),
    },
    {
        "name": "multi_hop_delegation",
        "sources": {"editions.py": MULTI_HOP_DELEGATION_SOURCE},
        "exit_code": 1,
        "must_contain": (
            "ChainRepo.a [UNSCOPED]",
            "ChainRepo.b [UNSCOPED]",
            "ChainRepo.c [UNSCOPED]",
        ),
    },
    {
        "name": "scoped_core_and_join_replacement",
        "sources": {"editions.py": SCOPED_CORE_AND_JOIN_SOURCE},
        "exit_code": 0,
        "must_contain": ("tenant_scope: clean",),
    },
)


def _run_guard(tmp_path: Path, sources: dict[str, str]) -> Any:
    repos = tmp_path / "repositories"
    repos.mkdir()
    for name, source in sources.items():
        (repos / name).write_text(source, encoding="utf-8")
    return run(
        [
            sys.executable,
            "-B",
            str(REPO / "scripts" / "check_tenant_scope.py"),
            "--repos",
            str(repos),
        ],
        cwd=REPO,
        timeout=30,
    )


@pytest.mark.parametrize("case", WITNESSES, ids=lambda case: case["name"])
def test_static_guard_witness_cases(tmp_path: Path, case: dict[str, Any]) -> None:
    """Fail-before and pass-after witnesses: known unscoped findings exit 1, scoped code exits 0."""
    ran = _run_guard(tmp_path, case["sources"])
    combined = ran.stdout + ran.stderr
    assert ran.code == case["exit_code"], combined
    for expected in case["must_contain"]:
        assert expected in combined, combined


def test_real_repository_tree_is_clean_and_manifest_is_live() -> None:
    """The real tree passes, every manifest row is a live database callable, and no row is stale."""
    result = guard.scan(guard.DEFAULT_REPOS, guard.DEFAULT_MODELS)
    assert result.findings == []
    assert guard.manifest_audit(guard.DEFAULT_REPOS, guard.DEFAULT_MODELS) == []
    assert result.manifest_used == set(guard.MANIFEST)
    for key, reason in guard.MANIFEST.items():
        assert reason.strip(), key
    for expected in (
        "repositories/compose_scope.py::owner_for",
        "repositories/edition_writes.py::EditionWriteRepo.add_items",
        "repositories/edition_writes.py::EditionWriteRepo.add_cuts",
        "repositories/library.py::LibraryRepository._counts",
        "repositories/item_versions.py::ItemVersionRead._read",
        "repositories/notes.py::NoteRepository._keep",
        "repositories/users.py::UserRepository.create",
    ):
        assert expected in guard.MANIFEST, expected
    ran = run(
        [sys.executable, "-B", str(REPO / "scripts" / "check_tenant_scope.py")],
        cwd=REPO,
        timeout=30,
    )
    assert ran.code == 0, ran.stdout + ran.stderr
    assert "tenant_scope: clean" in ran.stdout


def _postgres_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("no TEST_DATABASE_URL (set it to a disposable Postgres at Alembic head)")
    return url.replace("postgresql://", "postgresql+psycopg://", 1)


async def _seed(session: Any) -> dict[str, Any]:
    from sqlalchemy import insert

    from app.models import editions, item_versions, items, paper_sources, papers, sources, users

    tag = uuid.uuid4().hex[:8]
    alice_id, bob_id = uuid.uuid4(), uuid.uuid4()
    for uid, username in ((alice_id, f"alice_{tag}"), (bob_id, f"bob_{tag}")):
        await session.execute(
            insert(users).values(id=uid, username=username, password_hash="x")  # noqa: S106
        )
    pa1, pb1, pb2 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    for pid, uid, name in (
        (pa1, alice_id, "A1"),
        (pb1, bob_id, "B1"),
        (pb2, bob_id, "B2"),
    ):
        await session.execute(
            insert(papers).values(id=pid, user_id=uid, name=name, schedule={"schema": 1})
        )
    sa, sb = uuid.uuid4(), uuid.uuid4()
    for sid, uid, config_hash in ((sa, alice_id, "ha"), (sb, bob_id, "hb")):
        await session.execute(
            insert(sources).values(
                id=sid,
                user_id=uid,
                plugin_id="rss",
                name="src",
                config_hash=config_hash,
            )
        )
    await session.execute(
        insert(paper_sources).values(paper_id=pa1, source_id=sa, alias="alice-a", user_id=alice_id)
    )
    await session.execute(
        insert(paper_sources).values(paper_id=pb1, source_id=sb, alias="bob-b", user_id=bob_id)
    )
    ia, ib = uuid.uuid4(), uuid.uuid4()
    for iid, sid, uid, external_id in (
        (ia, sa, alice_id, "a1"),
        (ib, sb, bob_id, "b1"),
    ):
        await session.execute(
            insert(items).values(id=iid, user_id=uid, source_id=sid, external_id=external_id)
        )
    va, vb = uuid.uuid4(), uuid.uuid4()
    for vid, iid, uid, title in (
        (va, ia, alice_id, "AliceStory"),
        (vb, ib, bob_id, "BobStory"),
    ):
        await session.execute(
            insert(item_versions).values(
                id=vid,
                item_id=iid,
                user_id=uid,
                type="article",
                schema_version=1,
                title=title,
                payload={"title": title},
                content_hash=b"\x01" * 32,
                content_hash_version=1,
                revision=1,
            )
        )
    now = datetime.now(UTC)
    edition_ids = []
    for pid, uid, number in ((pa1, alice_id, 1), (pb1, bob_id, 1), (pb2, bob_id, 2)):
        eid = uuid.uuid4()
        edition_ids.append(eid)
        await session.execute(
            insert(editions).values(
                id=eid,
                paper_id=pid,
                user_id=uid,
                number=number,
                local_date=date.today(),
                composed_at=now,
                trigger="manual",
                style_snapshot={},
                source_snapshot={},
                composition_plan={},
                composition_version="witness",
                plan_schema_version=1,
                renderer_version="witness",
                artifact_manifest={},
                page_count=1,
            )
        )
    return {
        "alice": alice_id,
        "bob": bob_id,
        "pa1": pa1,
        "pb1": pb1,
        "sa": sa,
        "sb": sb,
        "pa1_sources": [sa],
        "cross_sources": [sa, sb],
        "va": va,
        "vb": vb,
        "eb1": edition_ids[1],
        "eb2": edition_ids[2],
        "now": now,
        "reason": [{"kind": "test", "code": "scope", "params": {}}],
    }


@pytest.mark.slow
async def test_postgres_scope_witness() -> None:
    """Postgres proves pair refusal, foreign-read refusal, and composite-FK payload ownership."""
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.repositories import compose_scope
    from app.repositories.edition_writes import EditionWriteRepo
    from app.repositories.editions import EditionReadRepo

    engine = create_async_engine(_postgres_url())
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            session = AsyncSession(bind=conn, expire_on_commit=False)
            seeded = await _seed(session)
            reads = EditionReadRepo(session)
            writes = EditionWriteRepo(session)

            mismatch = await reads.load_pool(
                profile_id=seeded["pa1"],
                user_id=seeded["bob"],
                source_ids=seeded["cross_sources"],
                now=seeded["now"],
            )
            assert mismatch.candidates == []
            assert mismatch.refused == []
            compatible = await reads.load_pool(
                profile_id=seeded["pa1"],
                user_id=seeded["alice"],
                source_ids=seeded["pa1_sources"],
                now=seeded["now"],
            )
            assert [c.ref.source_alias for c in compatible.candidates] == ["alice-a"]

            with pytest.raises(KeyError):
                await compose_scope.read_profile(
                    session, profile_id=seeded["pa1"], user_id=seeded["bob"]
                )
            own_profile = await compose_scope.read_profile(
                session, profile_id=seeded["pa1"], user_id=seeded["alice"]
            )
            assert own_profile.user_id == seeded["alice"]
            assert (
                await compose_scope.next_edition_number(
                    session, profile_id=seeded["pa1"], user_id=seeded["bob"]
                )
                == 1
            )
            assert (
                await compose_scope.next_edition_number(
                    session, profile_id=seeded["pa1"], user_id=seeded["alice"]
                )
                == 2
            )

            with pytest.raises(IntegrityError) as caught:
                async with session.begin_nested():
                    await writes.add_items(
                        [
                            {
                                "edition_id": seeded["eb1"],
                                "user_id": seeded["alice"],
                                "rundown_group": "front",
                                "position": 0,
                                "item_version_id": seeded["va"],
                                "reasons": seeded["reason"],
                            }
                        ]
                    )
            assert "edition_id_user_fkey" in str(caught.value)
            async with session.begin_nested():
                await writes.add_items(
                    [
                        {
                            "edition_id": seeded["eb1"],
                            "user_id": seeded["bob"],
                            "rundown_group": "front",
                            "position": 0,
                            "item_version_id": seeded["vb"],
                            "reasons": seeded["reason"],
                        }
                    ]
                )
            await trans.rollback()
    finally:
        await engine.dispose()


@pytest.mark.slow
async def test_wrong_paper_publication_receipt_is_refused() -> None:
    """Postgres refuses a same-user wrong-paper receipt and accepts the matching paper."""
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.repositories.edition_writes import EditionWriteRepo

    engine = create_async_engine(_postgres_url())
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            session = AsyncSession(bind=conn, expire_on_commit=False)
            seeded = await _seed(session)
            writes = EditionWriteRepo(session)
            with pytest.raises(IntegrityError) as caught:
                async with session.begin_nested():
                    await writes.record_publication(
                        user_id=seeded["bob"],
                        profile_id=seeded["pb1"],
                        request_key="witness:wrong-paper",
                        edition_id=seeded["eb2"],
                    )
            assert "publication_requests_edition_id_paper_id_user_fkey" in str(caught.value)
            async with session.begin_nested():
                await writes.record_publication(
                    user_id=seeded["bob"],
                    profile_id=seeded["pb1"],
                    request_key="witness:same-paper",
                    edition_id=seeded["eb1"],
                )
            assert (
                await writes.find_publication(
                    user_id=seeded["bob"],
                    profile_id=seeded["pb1"],
                    request_key="witness:same-paper",
                )
                == seeded["eb1"]
            )
            await trans.rollback()
    finally:
        await engine.dispose()


@pytest.mark.slow
async def test_two_user_runtime_exploit_is_blocked_by_scope() -> None:
    """Postgres shows the unscoped leak, then proves the scoped paths refuse it with 404."""
    from sqlalchemy import insert, text
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.models import notes, paper_sources
    from app.repositories.errors import NotFoundError
    from app.repositories.notes import NoteRepository
    from app.repositories.profiles import ProfileRepository

    engine = create_async_engine(_postgres_url())
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            session = AsyncSession(bind=conn, expire_on_commit=False)
            seeded = await _seed(session)
            alice_note, bob_note = uuid.uuid4(), uuid.uuid4()
            for note_id, user_id, title in (
                (alice_note, seeded["alice"], "AliceNote"),
                (bob_note, seeded["bob"], "BobNote"),
            ):
                await session.execute(
                    insert(notes).values(id=note_id, user_id=user_id, title=title, body=title)
                )

            leaked_note = await session.scalar(
                text("SELECT title FROM notes WHERE id = :id"), {"id": bob_note}
            )
            assert leaked_note == "BobNote"
            assert (
                await session.scalar(
                    text("SELECT id FROM papers WHERE id = :p"), {"p": seeded["pb1"]}
                )
                == seeded["pb1"]
            )
            assert (
                await session.scalar(
                    text("SELECT source_id FROM paper_sources WHERE paper_id = :p"),
                    {"p": seeded["pb1"]},
                )
                == seeded["sb"]
            )

            with pytest.raises(NotFoundError) as note_error:
                await NoteRepository(session, user_id=seeded["alice"]).get(bob_note)
            assert note_error.value.http_status == 404
            bob_note_row = await NoteRepository(session, user_id=seeded["bob"]).get(bob_note)
            assert bob_note_row.title == "BobNote"
            alice_notes = await NoteRepository(session, user_id=seeded["alice"]).list_notes()
            assert [note.id for note in alice_notes] == [alice_note]

            with pytest.raises(NotFoundError) as paper_error:
                await ProfileRepository(session, user_id=seeded["alice"]).get(seeded["pb1"])
            assert paper_error.value.http_status == 404
            own_paper = await ProfileRepository(session, user_id=seeded["bob"]).get(seeded["pb1"])
            assert own_paper.id == seeded["pb1"]

            with pytest.raises(IntegrityError):
                async with session.begin_nested():
                    await session.execute(
                        insert(paper_sources).values(
                            paper_id=seeded["pb1"],
                            source_id=seeded["sa"],
                            alias="wrong-parent",
                            user_id=seeded["alice"],
                        )
                    )
            await trans.rollback()
    finally:
        await engine.dispose()
