/**
 * The notebook the reader actually uses (ADR-0025).
 *
 * This is the seam between the optimistic queue and Svelte: the queue owns the
 * rules, this owns the reactive copy of them. `sync()` is the only place the two
 * meet, so a component can never read a draft the queue has not seen.
 *
 * A failed load does not throw and does not clear the page. `unreachable` says the
 * server did not answer, and the reader can still write — the queue holds the
 * words and retries on the next save.
 */
import { createNote, deleteNote, editNote, loadNotes } from '../api/notes';
import type { DeletionOutbox } from './deletionOutbox';
import { NoteQueue } from './syncQueue';
import type { NoteContent, NoteDraft } from './syncQueue';

/** The shape `/v1/notes` sends, mapped by `lib/api/notes.ts`. */
export interface HydratedNote extends NoteContent {
	id: string;
	createdAt?: string;
	updatedAt?: string;
}

export class NotebookStore {
	private readVersion = 0;
	private deletions: DeletionOutbox | null = null;
	private readonly queue = new NoteQueue({
		create: (input) => createNote(input),
		edit: async (id, patch) => (await editNote(id, patch)) ?? false,
		remove: async (id) => {
			try {
				const outbox = this.deletions;
				if (!outbox) throw new Error('Deletion storage unavailable');
				outbox.add(id);
				const result = await deleteNote(id, outbox.userId);
				if (result === 'account-changed') {
					this.deletionError = 'Sign back in to the account that owns this note to finish deleting it.';
					return false;
				}
				if (result !== 'deleted') throw new Error('Deletion failed');
				outbox.remove(id);
				this.deletionError = null;
				return true;
			} catch {
				this.deletionError = 'Could not finish deleting this note. Retry when connected.';
				return false;
			}
		}
	});

	notes = $state<NoteDraft[]>([]);
	/** True while the first load is out. */
	loading = $state(false);
	/** True when the server did not answer. The surface says so, quietly. */
	unreachable = $state(false);
	deletionError = $state<string | null>(null);

	get unsaved(): number {
		return this.queue.unsaved;
	}

	/**
	 * Take the list the server already loaded, and whether it could reach the API.
	 *
	 * The notebook page renders from this, so the first paint is the reader's real
	 * notes — not an empty list that fills in, which reads as a broken page when the
	 * request is slow or the API is down.
	 */
	adopt(records: HydratedNote[], unreachable: boolean): void {
		this.readVersion += 1;
		this.loading = false;
		this.queue.hydrate(records);
		this.unreachable = unreachable;
		this.sync();
	}

	async load(): Promise<void> {
		this.loading = true;
		const version = ++this.readVersion;
		const snapshot = this.queue.snapshot();
		try {
			const records = await loadNotes();
			if (version !== this.readVersion) return;
			this.unreachable = records === null;
			if (records === null) return;
			this.queue.hydrate(records, snapshot);
			this.sync();
		} finally {
			this.queue.finishRead(snapshot);
			if (version === this.readVersion) this.loading = false;
		}
	}

	/** A note on screen before any request exists. */
	create(title = 'Untitled note'): NoteDraft {
		const draft = this.queue.add({ title });
		this.sync();
		void this.save();
		return draft;
	}

	edit(key: string, patch: Partial<NoteContent>): void {
		this.queue.edit(key, patch);
		this.sync();
	}

	async configureDeletions(outbox: DeletionOutbox): Promise<void> {
		try {
			const ids = outbox.list();
			this.deletions = outbox;
			this.deletionError = null;
			for (const id of ids) this.queue.restoreRemoval(id);
			this.sync();
			if (ids.length) await this.save();
		} catch {
			this.deletions = null;
			this.deletionError = 'Cannot safely delete notes because browser storage is unavailable.';
		}
	}

	remove(key: string): void {
		const draft = this.queue.drafts.find((item) => item.key === key);
		if (!draft) return;
		try {
			if (!this.deletions) throw new Error('Deletion storage unavailable');
			if (draft.id) this.deletions.add(draft.id);
		} catch {
			this.deletionError = 'Cannot safely delete notes because account identity or browser storage is unavailable.';
			return;
		}
		this.deletionError = null;
		this.queue.remove(key);
		this.sync();
		void this.save();
	}

	/** Send what is queued. Called on a debounce and on blur; safe to call twice. */
	async save(): Promise<void> {
		await this.queue.flush();
		this.sync();
	}

	private sync(): void {
		this.notes = this.queue.drafts.map((draft) => ({ ...draft }));
	}
}
