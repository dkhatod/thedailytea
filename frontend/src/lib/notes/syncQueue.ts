/**
 * The notebook's optimistic write queue (ADR-0025).
 *
 * The reader types; the note is already there. A save is a request that follows,
 * not a gate in front of the words. That choice buys speed and costs one thing:
 * the screen can be ahead of the server, so this class has to be honest about
 * what is still unsaved.
 *
 * Rules, in the order they matter:
 *
 * 1. **Local truth first.** `add`, `edit` and `remove` change `drafts` at once,
 *    before any request exists.
 * 2. **Edits fold while a draft is unsaved.** A note with no server id has no
 *    id to PATCH, so its edits change the draft and the queued create reads the
 *    draft when it runs. One note, one request.
 * 3. **Edits merge.** Two keystrokes in flight are one PATCH, not two.
 * 4. **A create that finished before the last keystroke is not the end.** The
 *    create records the content it sent; if the draft moved on, the difference
 *    becomes an edit.
 * 5. **A failure keeps the words and the request.** The draft stays, `error` is
 *    set, and the op stays queued for the next `flush()`. A retry is the reader's
 *    own next action, not a hidden loop that might hammer the server.
 * 6. **Removing an unsaved note cancels its create.** If the create was already
 *    in flight and its ID arrives, delete the server note. A failed cleanup
 *    remains queued for an explicit retry; a lost create response cannot be
 *    reconciled without server-side idempotency.
 * 7. **Reads cannot undo local intent.** A read records each draft at its start
 *    and the IDs removed while it runs. Hydration keeps pending or changed
 *    drafts and suppresses those IDs; the store discards superseded reads.
 *
 * Nothing here talks to `fetch`. The transport is injected, which is what makes
 * every rule above testable without a network.
 */

export interface NoteContent {
	title: string;
	body: string;
	properties: Record<string, unknown>[];
}

export interface NoteDraft extends NoteContent {
	/** Stable local identity. It outlives the server id it eventually gets. */
	key: string;
	/** The server id, or null while the note exists only here. */
	id: string | null;
	/** A request for this note is queued or in flight. */
	pending: boolean;
	/** Why the last attempt failed, or null. Cleared by a success. */
	error: string | null;
	/** Server timestamps, optimistic while a create or edit is pending. */
	createdAt?: string;
	updatedAt?: string;
}

type NoteTimestamps = Pick<NoteDraft, 'createdAt' | 'updatedAt'>;

export interface NoteTransport {
	create(input: NoteContent): Promise<({ id: string } & NoteTimestamps) | null>;
	edit(id: string, patch: Partial<NoteContent>): Promise<boolean | NoteTimestamps>;
	remove(id: string): Promise<boolean>;
}

type Op =
	| { kind: 'create'; key: string }
	| { kind: 'edit'; key: string; patch: Partial<NoteContent> }
	| { kind: 'remove'; key: string; id: string };

interface ReadSnapshot {
	before: Map<string, string>;
	removed: Set<string>;
}

export const SAVE_FAILED = 'Could not save. Your words are still here.';

/** The difference between two contents: only what changed, so a PATCH stays small. */
function diff(before: NoteContent, after: NoteContent): Partial<NoteContent> {
	const patch: Partial<NoteContent> = {};
	if (before.title !== after.title) patch.title = after.title;
	if (before.body !== after.body) patch.body = after.body;
	if (JSON.stringify(before.properties) !== JSON.stringify(after.properties)) {
		patch.properties = after.properties;
	}
	return patch;
}

function same(a: NoteContent, b: NoteContent): boolean {
	return Object.keys(diff(a, b)).length === 0;
}

export class NoteQueue {
	readonly drafts: NoteDraft[] = [];

	private ops: Op[] = [];
	private active: Op | null = null;
	private reads = new Set<ReadSnapshot>();
	private running: Promise<void> | null = null;
	private cancelled = new Set<string>();
	private counter = 0;

	constructor(private readonly transport: NoteTransport) {}

	get unsaved(): number {
		return this.drafts.filter((draft) => draft.pending || draft.error !== null).length;
	}

	/** Capture the local list before starting a server read. */
	snapshot(): ReadSnapshot {
		const snapshot: ReadSnapshot = {
			before: new Map(this.drafts.map((draft) => [draft.key, JSON.stringify(draft)])),
			removed: new Set()
		};
		this.reads.add(snapshot);
		return snapshot;
	}

	/** Release a read even when it fails. */
	finishRead(snapshot: ReadSnapshot): void {
		this.reads.delete(snapshot);
	}

	/** Refresh server truth without discarding pending work or changes made during a read. */
	hydrate(records: { id: string; title: string; body: string; properties: Record<string, unknown>[]; createdAt?: string; updatedAt?: string }[], snapshot?: ReadSnapshot): void {
		if (snapshot) this.finishRead(snapshot);
		const changed = (draft: NoteDraft) => snapshot !== undefined && snapshot.before.get(draft.key) !== JSON.stringify(draft);
		const local = this.drafts.filter((draft) => draft.pending || draft.error !== null || changed(draft));
		const byId = new Map(local.filter((draft) => draft.id !== null).map((draft) => [draft.id, draft]));
		const removed = new Set([...this.ops, ...(this.active ? [this.active] : [])]
			.filter((op): op is Extract<Op, { kind: 'remove' }> => op.kind === 'remove')
			.map((op) => op.id));
		for (const id of snapshot?.removed ?? []) removed.add(id);
		const existingKeys = new Map(this.drafts.filter((draft) => draft.id !== null).map((draft) => [draft.id, draft.key]));
		const seen = new Set<string>();
		const refreshed: NoteDraft[] = [];
		for (const record of records) {
			if (removed.has(record.id)) continue;
			const pending = byId.get(record.id);
			if (pending) {
				refreshed.push(pending);
				seen.add(pending.key);
				continue;
			}
			refreshed.push({
				key: existingKeys.get(record.id) ?? record.id,
				id: record.id,
				title: record.title,
				body: record.body,
				properties: record.properties ?? [],
				pending: false,
				error: null,
				createdAt: record.createdAt,
				updatedAt: record.updatedAt
			});
		}
		this.drafts.splice(0, this.drafts.length, ...local.filter((draft) => !seen.has(draft.key)), ...refreshed);
	}

	add(input: Partial<NoteContent> & { title: string }): NoteDraft {
		this.counter += 1;
		const now = new Date().toISOString();
		const draft: NoteDraft = {
			key: `draft-${this.counter}`,
			id: null,
			title: input.title,
			body: input.body ?? '',
			properties: input.properties ?? [],
			createdAt: now,
			updatedAt: now,
			pending: true,
			error: null
		};
		this.drafts.unshift(draft);
		this.ops.push({ kind: 'create', key: draft.key });
		return draft;
	}

	/** Change a draft. Folds into the queued create while the note has no id. */
	edit(key: string, patch: Partial<NoteContent>): void {
		const draft = this.draft(key);
		if (!draft) return;
		Object.assign(draft, patch);
		draft.updatedAt = new Date().toISOString();
		draft.error = null;
		if (draft.id === null) {
			// The queued create reads the draft when it runs, so there is nothing to add.
			draft.pending = true;
			return;
		}
		draft.pending = true;
		const last = this.ops[this.ops.length - 1];
		if (last && last.kind === 'edit' && last.key === key) {
			Object.assign(last.patch, patch);
			return;
		}
		this.ops.push({ kind: 'edit', key, patch: { ...patch } });
	}

	/** Remove a draft, cancelling its create if it has not landed yet. */
	remove(key: string): void {
		const index = this.drafts.findIndex((draft) => draft.key === key);
		if (index < 0) return;
		const draft = this.drafts[index];
		this.drafts.splice(index, 1);
		this.ops = this.ops.filter((op) => op.key !== key);
		if (draft.id === null) {
			// Either the create never ran, or it is in flight and will be undone below.
			this.cancelled.add(key);
			return;
		}
		this.recordRemoval(draft.id);
		this.ops.push({ kind: 'remove', key, id: draft.id });
	}

	/** Restore a persisted deletion before showing server records. */
	restoreRemoval(id: string): void {
		const draft = this.drafts.find((item) => item.id === id);
		if (draft) {
			this.remove(draft.key);
			return;
		}
		if ((this.active?.kind === 'remove' && this.active.id === id) ||
			this.ops.some((op) => op.kind === 'remove' && op.id === id)) return;
		this.recordRemoval(id);
		this.ops.push({ kind: 'remove', key: id, id });
	}

	/** Send what is queued, in order. Single-flight: a second call joins the first. */
	async flush(): Promise<void> {
		if (this.running) return this.running;
		this.running = this.drain().finally(() => {
			this.running = null;
		});
		return this.running;
	}

	private async drain(): Promise<void> {
		while (this.ops.length > 0) {
			// Shift before running: a create that finishes while the reader typed
			// pushes a follow-up edit to the front of the queue, and that edit must
			// not be confused with the op being processed.
			const op = this.ops.shift();
			if (!op) return;
			this.active = op;
			let ok: boolean;
			try {
				ok = await this.run(op);
			} finally {
				this.active = null;
			}
			if (!ok) {
				// The failed op goes back at the front, so a retry sends it first.
				if (op.kind !== 'create' || this.draft(op.key)) this.ops.unshift(op);
				this.fail(op);
				return;
			}
		}
	}

	private async run(op: Op): Promise<boolean> {
		if (op.kind === 'create') {
			const draft = this.draft(op.key);
			if (!draft) return true;
			const sent: NoteContent = {
				title: draft.title,
				body: draft.body,
				properties: draft.properties
			};
			const created = await this.transport.create(sent);
			if (!created) {
				this.cancelled.delete(op.key);
				return false;
			}
			if (this.cancelled.delete(op.key)) {
				// The reader removed it while this was in flight: do not orphan it.
				this.recordRemoval(created.id);
				if (await this.transport.remove(created.id)) return true;
				// Keep a failed cleanup for the next explicit flush; do not create again.
				this.ops.unshift({ kind: 'remove', key: op.key, id: created.id });
				return false;
			}
			draft.id = created.id;
			if (created.createdAt) draft.createdAt = created.createdAt;
			if (same(sent, draft) && created.updatedAt) draft.updatedAt = created.updatedAt;
			draft.pending = false;
			draft.error = null;
			const current: NoteContent = {
				title: draft.title,
				body: draft.body,
				properties: draft.properties
			};
			if (!same(sent, current)) {
				// Keystrokes landed while the create was out. Send the difference.
				this.ops.unshift({ kind: 'edit', key: op.key, patch: diff(sent, current) });
				draft.pending = true;
			}
			return true;
		}

		if (op.kind === 'edit') {
			const draft = this.draft(op.key);
			if (!draft || draft.id === null) return true;
			const ok = await this.transport.edit(draft.id, op.patch);
			if (!ok) return false;
			const pending = this.ops.some((next) => next.kind === 'edit' && next.key === op.key);
			if (!pending && typeof ok === 'object' && ok.updatedAt) draft.updatedAt = ok.updatedAt;
			draft.pending = pending;
			draft.error = null;
			return true;
		}

		const ok = await this.transport.remove(op.id);
		return ok;
	}

	private recordRemoval(id: string): void {
		for (const snapshot of this.reads) snapshot.removed.add(id);
	}

	private fail(op: Op): void {
		const draft = this.draft(op.key);
		if (!draft) return;
		draft.error = SAVE_FAILED;
		draft.pending = true;
	}

	private draft(key: string): NoteDraft | undefined {
		return this.drafts.find((draft) => draft.key === key);
	}
}
