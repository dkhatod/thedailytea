/**
 * The browser's door to a mark in the margin (ADR-0014).
 *
 * FastAPI is internal, so the calls go through the SvelteKit route in
 * `src/routes/api/highlights`, and the snake-cased shapes live here instead
 * of being re-declared at every call site. A failed call answers a falsy
 * value: losing a mark must not stop the reading.
 */
import type { Mark } from '../reader/marks';

/** One stored mark, snake-cased as the API sends it. */
interface MarkDto {
	id: string;
	block_index: number;
	start_offset: number;
	end_offset: number;
	quote: string;
	colour: string;
	note: string | null;
}

function asMark(dto: MarkDto): Mark {
	return {
		id: dto.id,
		blockIndex: dto.block_index,
		startOffset: dto.start_offset,
		endOffset: dto.end_offset,
		quote: dto.quote,
		colour: dto.colour,
		note: dto.note
	};
}

function base(versionId: string): string {
	return `/api/highlights/${versionId}`;
}

/** Null is unavailable, not an article with no annotations. */
export async function loadMarksResult(versionId: string): Promise<Mark[] | null> {
	try {
		const response = await fetch(base(versionId));
		if (!response.ok) return null;
		const body = (await response.json()) as { items?: MarkDto[] };
		return Array.isArray(body.items) ? body.items.map(asMark) : null;
	} catch {
		return null;
	}
}

/** Existing paper reading can degrade without stopping the article. */
export async function loadMarks(versionId: string): Promise<Mark[]> {
	return (await loadMarksResult(versionId)) ?? [];
}

/** The stored mark, so the caller can keep exactly one copy of the range. */
export async function createMark(
	versionId: string,
	mark: Omit<Mark, 'id'>,
	editionId?: string
): Promise<Mark | null> {
	try {
		const response = await fetch(base(versionId), {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({
				block_index: mark.blockIndex,
				start_offset: mark.startOffset,
				end_offset: mark.endOffset,
				quote: mark.quote,
				colour: mark.colour,
				note: mark.note,
				// The edition this mark was made in, when the reader has one: the
				// server verifies the version actually printed there (slice E2).
				...(editionId ? { edition_id: editionId } : {})
			})
		});
		if (!response.ok) return null;
		return asMark((await response.json()) as MarkDto);
	} catch {
		return null;
	}
}

/** The stored mark with its note set, or null when the note could not be kept. */
export async function noteMark(versionId: string, id: string, note: string): Promise<Mark | null> {
	try {
		const response = await fetch(`${base(versionId)}?id=${id}`, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ note })
		});
		if (!response.ok) return null;
		return asMark((await response.json()) as MarkDto);
	} catch {
		return null;
	}
}

/** True when the server deleted the mark. */
export async function deleteMark(versionId: string, id: string): Promise<boolean> {
	try {
		const response = await fetch(`${base(versionId)}?id=${id}`, { method: 'DELETE' });
		return response.ok;
	} catch {
		// Leave the mark; it is still in the database.
		return false;
	}
}
