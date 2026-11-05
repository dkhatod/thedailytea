import { settlePending, type MemberIntent } from './pendingSet';

/**
 * The one place the notebook reconciles a click with the server (ADR-0031).
 *
 * A caller paints an intent with `ask` and reports the server's list with
 * `settle`. Everything else — coalescing, one request per id, refusing to clear
 * an intent before the server agrees, dropping a refused intent so the reader
 * sees the truth — lives here, so pins, set-asides and attached sources cannot
 * drift apart.
 */
export class IntentQueue {
	/** The reader's unconfirmed intents, by id. */
	intents = $state.raw<ReadonlyMap<string, MemberIntent>>(new Map());
	/** Ids with a request out. Drives the quiet "in flight" affordance, not input. */
	inFlight = $state.raw<ReadonlySet<string>>(new Set());

	/** Called when the server refuses an intent, so the caller can say so. */
	constructor(private readonly onRefused?: (id: string) => void) {}

	/** Drop every intent. A note switch owns a different set. */
	reset(): void {
		this.intents = new Map();
		this.inFlight = new Set();
	}

	/** Paint the reader's click now, then send it. */
	ask(id: string, intent: MemberIntent, send: (id: string, intent: MemberIntent) => Promise<boolean>): void {
		this.intents = new Map(this.intents).set(id, intent);
		void this.pump(id, send);
	}

	/** Clear intents the server list already agrees with. */
	settle(server: readonly string[]): void {
		const next = settlePending(server, this.intents);
		if (next !== this.intents) this.intents = next;
	}

	/**
	 * Send one id's intent at a time, coalescing whatever arrived while a request
	 * was out. A success does not clear the intent: only `settle` does, so a read
	 * that has not caught up cannot flip the row back under the reader's finger.
	 */
	private async pump(id: string, send: (id: string, intent: MemberIntent) => Promise<boolean>): Promise<void> {
		if (this.inFlight.has(id)) return;
		this.inFlight = new Set(this.inFlight).add(id);
		try {
			for (;;) {
				const want = this.intents.get(id);
				if (!want) return;
				if (!(await send(id, want))) {
					const next = new Map(this.intents);
					next.delete(id);
					this.intents = next;
					this.onRefused?.(id);
					return;
				}
				// Nothing newer was asked for while this request was out: stop.
				if (this.intents.get(id) === want) return;
			}
		} finally {
			const next = new Set(this.inFlight);
			next.delete(id);
			this.inFlight = next;
		}
	}
}
