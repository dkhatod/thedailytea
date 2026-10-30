/**
 * Unconfirmed membership intents for one note's sets: pinned marks, set-aside
 * marks, attached sources.
 *
 * Why this exists: the notebook renders those sets from a server read, and a
 * toggle is a round trip. The naive approach — paint a local guess, then let the
 * next read replace the whole set — breaks the moment the reader clicks twice
 * quickly. The read that was in flight before the second click lands after it and
 * resurrects the first click, so the row flips back. That is the pin/unpin glitch.
 *
 * Live editors avoid it by treating unacknowledged local work as a separate layer
 * that the reader owns. Google Docs keeps a list of unacknowledged operations and
 * renders "server state + pending operations", rebasing the pending ones as newer
 * server revisions arrive. We need the same inversion, at a much smaller scale:
 * the server list is the *base*, an intent is the reader's last word, and a read
 * that has not caught up yet must never undo an intent.
 *
 * The difference from Google Docs: our endpoints are idempotent PUT/DELETE, so an
 * intent is a desired end state, not an operation in a total order. Two clicks
 * coalesce into one intent, and a read only clears an intent when the server
 * already agrees with it. No text merging, no operation transform, no sequence
 * numbers.
 *
 * ADR-0031 records the reasoning and the alternatives.
 */

/** What the reader wants for one id, as of their last click. */
export type MemberIntent = 'add' | 'remove';

/** The intent a click on an id in its current visible state produces. */
export function intentFor(member: boolean): MemberIntent {
	return member ? 'remove' : 'add';
}

/**
 * The ids the reader should see: the server's list with intents folded over it.
 * Intents win, because they are what the reader last asked for and the server has
 * not caught up yet. Insertion order is the server's order first, then ids added
 * in this session, so a new member does not reshuffle the list.
 */
export function withPending(
	server: readonly string[],
	pending: ReadonlyMap<string, MemberIntent>
): string[] {
	const out = new Set(server);
	for (const [id, intent] of pending) {
		if (intent === 'add') out.add(id);
		else out.delete(id);
	}
	return [...out];
}

/**
 * Drop intents the server now agrees with. Nothing else clears an intent: a read
 * that has not caught up yet must not undo what the reader just asked for.
 *
 * Returns the same map instance when nothing settled, so a caller can compare by
 * identity and skip a re-render.
 */
export function settlePending(
	server: readonly string[],
	pending: ReadonlyMap<string, MemberIntent>
): ReadonlyMap<string, MemberIntent> {
	const kept = new Set(server);
	let next: Map<string, MemberIntent> | null = null;
	for (const [id, intent] of pending) {
		if ((intent === 'add') === kept.has(id)) {
			next ??= new Map(pending);
			next.delete(id);
		}
	}
	return next ?? pending;
}
