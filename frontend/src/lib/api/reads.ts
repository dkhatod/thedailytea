/**
 * The browser's door to the outcome record (ADR-0096 §3c; amendment 1 §4.2).
 *
 * An outcome is opening the full article in the reader from the paper. The wider record adds what
 * the reader did around that open — a page seen unopened, a quick leave, the deepest point
 * reached, a dismissal — and one `PUT` carries every act because every act is one monotonic merge
 * into one row. FastAPI is internal: every call goes through `src/routes/api/…`, which forwards
 * the session and is a 404 for another reader's edition.
 *
 * A failed call answers false and is never retried: losing one record must not stop the reading,
 * and the paper is not blocked on a measure.
 */

/** One act of the reader on one printed piece, as the API states it. */
export type ReadAct = {
	opened?: boolean;
	seen?: boolean;
	passed?: boolean;
	depth_bp?: number;
	dismissed?: boolean;
	/** Clearing generations this write was issued under; stale ones are dropped server-side. */
	generation?: number;
	paper_generation?: number;
};

/** The open keeps its shipped route and its proven case; every other act uses the `PUT`. */
function plainOpen(act: ReadAct): boolean {
	return act.opened === true && Object.keys(act).filter((k) => act[k as keyof ReadAct] !== undefined).length === 1;
}

/** Record one act on one printed piece. */
export async function recordRead(
	editionId: string,
	itemId: string,
	act: ReadAct
): Promise<boolean> {
	const edition = `/api/editions/${encodeURIComponent(editionId)}/reads`;
	const request = plainOpen(act)
		? {
				path: edition,
				init: {
					method: 'POST',
					headers: { 'content-type': 'application/json' },
					body: JSON.stringify({ item_id: itemId })
				}
			}
		: {
				path: `${edition}/${encodeURIComponent(itemId)}`,
				init: {
					method: 'PUT',
					headers: { 'content-type': 'application/json' },
					body: JSON.stringify(act)
				}
			};
	try {
		const response = await fetch(request.path, request.init);
		return response.ok;
	} catch {
		return false;
	}
}

/** An open from the paper. The name the reader view has always used. */
export async function markRead(
	editionId: string,
	itemId: string,
	generation?: number,
	paperGeneration?: number
): Promise<boolean> {
	return recordRead(editionId, itemId, { opened: true, generation, paper_generation: paperGeneration });
}

/** "Forget what I opened": clear the reading, keep the pieces the reader set aside. */
export async function forgetOpens(): Promise<boolean> {
	try {
		const response = await fetch('/api/reads', { method: 'DELETE' });
		return response.ok;
	} catch {
		return false;
	}
}

/** Forget one recorded open. The Memory panel's control calls this per row it forgets. */
export async function forgetRead(editionId: string, itemId: string): Promise<boolean> {
	try {
		const response = await fetch(
			`/api/editions/${encodeURIComponent(editionId)}/reads/${encodeURIComponent(itemId)}`,
			{ method: 'DELETE' }
		);
		return response.ok;
	} catch {
		return false;
	}
}
