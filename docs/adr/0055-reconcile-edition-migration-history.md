# ADR-0055: Reconcile edition migration history and status

- **Status:** accepted
- **Date:** 2026-11-07
- **Related:** TASK-DK0167, ADR-0043, ADR-0047

## Context

Two migration files declare revision `000000000015`. One adds `editions.notes`.
The other converts RSS sources tagged `substack` to the Substack plugin. A
version stamp alone cannot say which migration ran. Alembic cannot safely use
the duplicate graph. Source conversion changes fetching behavior, and its old
downgrade cannot distinguish converted sources from native Substack sources.

The `editions.status` constraint also permits `partial`, but the edition
repository writes only `ready`. An item's partial cut does not define a partial
edition. Editions are immutable.

## Decision

Make the edition-notes migration the canonical 0015. Preserve the competing
Substack conversion under `backend/migrations/deferred/`, outside Alembic's
active revision graph. Its conversion and rollback require separate review and
deployment approval; this decision does not run it.

Revision 0016 ensures `editions.notes` exists, covering databases stamped by
either former 0015. Its downgrade preserves the column, which may predate 0016.
Revision 0017 removes `partial` from the persisted edition-status constraint.
It locks the table against concurrent writes, fails if any partial editions
exist, and never updates edition rows. Its downgrade restores the wider CHECK.
The API status field and preview behavior do not change.

## Consequences

Migration history becomes unambiguous for fresh databases. Databases already
stamped 0015 receive the missing notes column if needed. Existing source plugin
choices do not change during this repair. The previously accepted Substack
conversion is not part of the active migration graph and must not be silently
assumed complete on any database. With separate owner approval, the shared
developer cloud database was converted once after a restore-tested backup and
collision preflight; a protected local audit records the changed source IDs.

Deployments with partial editions must resolve them through a separately
reviewed, immutability-preserving plan before upgrading. The status migration
takes an `editions` table lock; operators must consider traffic and lock duration.
Reverting the status CHECK does not undo a source conversion or restore dropped
data. Inspect database revision and take a backup before deployment.

## Verification

Use disposable migration-built PostgreSQL databases to test fresh upgrade,
repair of an 0015 database without notes, status downgrade, and failure when a
partial edition exists. Test that migration revision IDs are unique. Verify
source choices remain unchanged. Regenerate `docs/schema.md` from the migrated
schema. The owner approved this ADR and the separate cloud conversion.
