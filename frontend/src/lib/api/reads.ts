/**
 * The browser's door to the outcome record (ADR-0096 §3c).
 *
 * An outcome is opening the full article in the reader from the paper, so this is called once
 * per open. FastAPI is internal: the call goes through `src/routes/api/editions/[id]/reads`,
 * which forwards the session and is a 404 for another reader's edition.
 *
 * A failed call answers false and is never retried: losing one record must not stop the reading,
 * and the paper is not blocked on a measure.
 */
export async function markRead(editionId: string, itemId: string): Promise<boolean> {
	try {
		const response = await fetch(
			`/api/editions/${encodeURIComponent(editionId)}/reads`,
			{
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ item_id: itemId })
			}
		);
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
