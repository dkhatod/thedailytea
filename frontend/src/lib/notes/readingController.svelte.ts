/**
 * One owner for a note's kept material, and for what the reader is allowed to see.
 *
 * Before this, two places owned different halves of that answer: the page owned the
 * server read and its revision fence, while the components owned the reader's
 * unconfirmed intents. A read that the server had not caught up with could then
 * arrive in the half that did not know about the intent, and the row flipped back
 * under the reader's finger. The bug was the split, not either half.
 *
 * So both live here, behind one door:
 *
 * 1. **Reads are ordered.** `refresh` stamps a revision; a read issued under an old
 *    revision is dropped when it lands, whatever the server said.
 * 2. **Intents outlive reads.** A pin or a set-aside is the reader's last word. It
 *    is cleared only when the server's list agrees with it (see `pendingSet.ts`).
 * 3. **Visible state is a fold.** `pinned` and `setAside` are (server base + intents),
 *    never a cached read and never a component's local guess. Nothing can resurrect
 *    a mark the reader just released by landing late.
 * 4. **A refresh never paints a cached value.** The last reading stays on screen
 *    while the new one reconciles — retention, not a re-seed — so a refresh cannot
 *    walk state backwards. The cache only seeds the first paint of a note.
 *
 * The transport is injected, so the replay tests drive response order by hand
 * instead of hoping a real network races the right way.
 */
import type { KeptMaterial } from '../api/notes';
import { keptByNote } from './readingCache';
import { IntentQueue } from './intentQueue.svelte';
import { intentFor, withPending } from './pendingSet';

const PIN_REFUSED = 'The pin was not changed. Your kept reading is unchanged. Try again.';

/** The reads and writes this controller needs. Narrow on purpose: no HTTP here. */
export interface ReadingTransport {
	loadKept: (noteId: string) => Promise<KeptMaterial | null>;
	keepMark: (noteId: string, highlightId: string) => Promise<boolean>;
	unkeepMark: (noteId: string, highlightId: string) => Promise<boolean>;
	setAside: (noteId: string, highlightId: string) => Promise<boolean>;
	clearAside: (noteId: string, highlightId: string) => Promise<boolean>;
}

export class ReadingController {
	/** The server's last known material for the note on screen. */
	kept = $state.raw<KeptMaterial | null>(null);
	loading = $state(false);
	problem = $state<string | null>(null);
	/** Unconfirmed intents, by mark id. A refusal drops the intent and says so. */
	pins = new IntentQueue(() => this.say(PIN_REFUSED));
	asides = new IntentQueue();

	#noteId: string | null = null;
	/** Bumped by every refresh. A read issued under an older value is dropped. */
	#revision = 0;

	constructor(
		private readonly transport: ReadingTransport,
		private readonly cache: Map<string, KeptMaterial> = keptByNote
	) {}

	get noteId(): string | null {
		return this.#noteId;
	}

	/** The ids the reader should see as pinned. */
	get pinned(): string[] {
		return withPending((this.kept?.marks ?? []).map((mark) => mark.highlightId), this.pins.intents);
	}

	/** The ids the reader should see as set aside. */
	get setAside(): string[] {
		return withPending(this.kept?.aside ?? [], this.asides.intents);
	}

	/** Show a note. A different note starts clean; the same note changes nothing. */
	show(noteId: string | null): void {
		if (noteId === this.#noteId) return;
		this.#noteId = noteId;
		this.#revision += 1;
		this.pins.reset();
		this.asides.reset();
		if (!noteId) {
			this.kept = null;
			this.loading = false;
			this.problem = null;
			return;
		}
		// First paint only. A cache hit may predate a mutation, and intents are already
		// cleared, so the seed is just "what we last knew"; `refresh` corrects it.
		const hit = this.cache.get(noteId);
		this.kept = hit ?? null;
		this.loading = hit === undefined;
		this.problem = null;
		this.settle();
		this.refresh();
	}

	/**
	 * Re-read the note. Keeps the last reading on screen while it does, so a pin does
	 * not flash the margin back to a skeleton.
	 */
	refresh(): void {
		const noteId = this.#noteId;
		if (!noteId) return;
		const revision = (this.#revision += 1);
		void (async () => {
			const fresh = await this.transport.loadKept(noteId);
			// A newer refresh (or a different note) owns the answer now.
			if (revision !== this.#revision || this.#noteId !== noteId) return;
			this.loading = false;
			if (fresh === null) {
				// Fail small: keep what the reader is looking at, and say so — a stale
				// read is not the same as a current one.
				this.problem = 'Kept reading could not be loaded. Your writing is unchanged.';
				return;
			}
		this.problem = null;
			this.kept = fresh;
			this.cache.set(noteId, fresh);
			this.settle();
		})();
	}

	/** Paint a pin now, send the opposite of what is visible. */
	togglePin(markId: string): void {
		this.#ask(this.pins, markId, this.pinned.includes(markId), (id, release) =>
			release ? this.transport.unkeepMark : this.transport.keepMark
		);
	}

	/** Paint a set-aside now, send the opposite of what is visible. */
	toggleAside(markId: string): void {
		this.#ask(this.asides, markId, this.setAside.includes(markId), (id, release) =>
			release ? this.transport.clearAside : this.transport.setAside
		);
	}

	/**
	 * Send one intent for one id, then re-read. The re-read is what clears the intent
	 * (via `settle`), so a reader who clicks twice quickly ends on their last click,
	 * and a failure drops the intent so the row shows the server's truth.
	 */
	#ask(
		queue: IntentQueue,
		id: string,
		member: boolean,
		pick: (id: string, release: boolean) => (noteId: string, id: string) => Promise<boolean>
	): void {
		const noteId = this.#noteId;
		if (!noteId) return;
		queue.ask(id, intentFor(member), async (markId, intent) => {
			if (this.#noteId !== noteId) return true;
			const sent = await pick(markId, intent === 'remove')(noteId, markId);
			if (sent && this.#noteId === noteId) this.refresh();
			return sent;
		});
	}

	/** Say something about the last action. A successful read clears it. */
	say(message: string | null): void {
		this.problem = message;
	}

	/** Drop intents the server list now agrees with. Call after `kept` changes. */
	settle(): void {
		this.pins.settle((this.kept?.marks ?? []).map((mark) => mark.highlightId));
		this.asides.settle(this.kept?.aside ?? []);
	}
}
