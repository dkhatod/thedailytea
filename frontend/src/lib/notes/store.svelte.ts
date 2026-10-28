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
import { NoteQueue } from './syncQueue';
import type { NoteContent, NoteDraft } from './syncQueue';

/** The shape `/v1/notes` sends, mapped by `lib/api/notes.ts`. */
export interface HydratedNote extends NoteContent {
	id: string;
}

export class NotebookStore {
	private readonly queue = new NoteQueue({
		create: (input) => createNote(input),
		// `editNote` answers the stored note or null; the queue only wants a verdict.
		edit: async (id, patch) => (await editNote(id, patch)) !== null,
		remove: (id) => deleteNote(id)
	});

	notes = $state<NoteDraft[]>([]);
	/** True while the first load is out. */
	loading = $state(false);
	/** True when the server did not answer. The surface says so, quietly. */
	unreachable = $state(false);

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
		this.queue.hydrate(records);
		this.unreachable = unreachable;
		this.sync();
	}

	async load(): Promise<void> {
		this.loading = true;
		const records = await loadNotes();
		this.loading = false;
		this.unreachable = records === null;
		if (records === null) return;
		this.queue.hydrate(records);
		this.sync();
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

	remove(key: string): void {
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
