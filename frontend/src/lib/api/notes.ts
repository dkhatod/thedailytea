/**
 * The browser's door to a notebook note (ADR-0025).
 *
 * FastAPI is internal, so the calls go through the SvelteKit routes under
 * `/api/notes`, and the snake-cased shapes live here instead of being re-declared
 * at every call site.
 *
 * A failed call answers a falsy value rather than throwing. The note store keeps
 * the reader's words on screen either way, so a lost response must not become a
 * lost paragraph — but it does have to be visible, which is why `null` means
 * "the server did not take it" and not "nothing to do".
 */

/** One note, as the browser holds it. */
export interface NoteRecord {
	id: string;
	title: string;
	body: string;
	properties: Record<string, unknown>[];
	/** The server's timestamps, for the library's sort; absent on device-only drafts. */
	createdAt?: string;
	updatedAt?: string;
}

export interface NoteInput {
	title: string;
	body?: string;
	properties?: Record<string, unknown>[];
}

export interface NotePatch {
	title?: string;
	body?: string;
	properties?: Record<string, unknown>[];
}

/** A kept mark, with the little the notebook draws it from. */
export interface KeptMark {
	highlightId: string;
	itemVersionId: string;
	blockIndex: number;
	quote: string;
	colour: string;
	itemTitle: string | null;
	itemUrl: string | null;
}

/** A kept article: enough to name it and open it. */
export interface KeptSource {
	itemId: string;
	itemTitle: string | null;
	itemUrl: string | null;
}

export interface KeptMaterial {
	marks: KeptMark[];
	sources: KeptSource[];
	/** Highlights this reader set aside for this note. Ids only. */
	aside: string[];
}

interface NoteDto {
	id: string;
	title: string;
	body: string;
	properties: Record<string, unknown>[];
	created_at?: string | null;
	updated_at?: string | null;
}

interface KeptMarkDto {
	highlight_id: string;
	item_version_id: string;
	block_index: number;
	quote: string;
	colour: string;
	item_title: string | null;
	item_url: string | null;
}

interface KeptSourceDto {
	item_id: string;
	item_title: string | null;
	item_url: string | null;
}

function asNote(dto: NoteDto): NoteRecord {
	return {
		id: dto.id,
		title: dto.title,
		body: dto.body,
		properties: dto.properties ?? [],
		createdAt: dto.created_at ?? undefined,
		updatedAt: dto.updated_at ?? undefined
	};
}

const JSON_HEADERS = { 'content-type': 'application/json' };

/** Every note this reader owns, newest-edited first. `null` when unreachable. */
export async function loadNotes(): Promise<NoteRecord[] | null> {
	try {
		const response = await fetch('/api/notes');
		if (!response.ok) return null;
		const body = (await response.json()) as { items?: NoteDto[] };
		return (body.items ?? []).map(asNote);
	} catch {
		return null;
	}
}

export async function createNote(input: NoteInput): Promise<NoteRecord | null> {
	try {
		const response = await fetch('/api/notes', {
			method: 'POST',
			headers: JSON_HEADERS,
			body: JSON.stringify({
				title: input.title,
				body: input.body ?? '',
				properties: input.properties ?? []
			})
		});
		if (!response.ok) return null;
		return asNote((await response.json()) as NoteDto);
	} catch {
		return null;
	}
}

/** The stored note, or null. A refusal (409 on a duplicate title) also answers null. */
export async function editNote(id: string, patch: NotePatch): Promise<NoteRecord | null> {
	try {
		const response = await fetch(`/api/notes/${id}`, {
			method: 'PATCH',
			headers: JSON_HEADERS,
			body: JSON.stringify(patch)
		});
		if (!response.ok) return null;
		return asNote((await response.json()) as NoteDto);
	} catch {
		return null;
	}
}

export type DeleteNoteResult = 'deleted' | 'account-changed' | 'failed';

export async function deleteNote(id: string, userId: string): Promise<DeleteNoteResult> {
	try {
		const response = await fetch(`/api/notes/${id}`, {
			method: 'DELETE', headers: { 'x-note-owner': userId }
		});
		// Retrying an acknowledged delete can find the note already gone.
		if (response.ok || response.status === 404) return 'deleted';
		if (response.status === 409) {
			const body = await response.json();
			if (body?.code === 'account_changed') return 'account-changed';
		}
		return 'failed';
	} catch {
		return 'failed';
	}
}

/** What one note keeps. `null` when the note is not this reader's or is unreachable. */
export async function loadKept(id: string): Promise<KeptMaterial | null> {
	try {
		const response = await fetch(`/api/notes/${id}/kept`);
		if (!response.ok) return null;
		const body = (await response.json()) as {
			marks?: KeptMarkDto[];
			sources?: KeptSourceDto[];
			aside?: string[];
		};
		return {
			marks: (body.marks ?? []).map((dto) => ({
				highlightId: dto.highlight_id,
				itemVersionId: dto.item_version_id,
				blockIndex: dto.block_index,
				quote: dto.quote,
				colour: dto.colour,
				itemTitle: dto.item_title,
				itemUrl: dto.item_url
			})),
			sources: (body.sources ?? []).map((dto) => ({
				itemId: dto.item_id,
				itemTitle: dto.item_title,
				itemUrl: dto.item_url
			})),
			aside: body.aside ?? []
		};
	} catch {
		return null;
	}
}

async function kept(
	id: string,
	method: 'PUT' | 'DELETE',
	query: string
): Promise<boolean> {
	try {
		const response = await fetch(`/api/notes/${id}/kept?${query}`, { method });
		return response.ok;
	} catch {
		return false;
	}
}

/** Keeping is idempotent, so the same call twice is the same state. */
export function keepMark(noteId: string, highlightId: string): Promise<boolean> {
	return kept(noteId, 'PUT', `mark=${encodeURIComponent(highlightId)}`);
}

export function unkeepMark(noteId: string, highlightId: string): Promise<boolean> {
	return kept(noteId, 'DELETE', `mark=${encodeURIComponent(highlightId)}`);
}

export function keepSource(noteId: string, itemId: string): Promise<boolean> {
	return kept(noteId, 'PUT', `source=${encodeURIComponent(itemId)}`);
}

export function unkeepSource(noteId: string, itemId: string): Promise<boolean> {
	return kept(noteId, 'DELETE', `source=${encodeURIComponent(itemId)}`);
}

/** Set-aside is idempotent, like keeping: the same call twice is the same state. */
export function setAside(noteId: string, highlightId: string): Promise<boolean> {
	return kept(noteId, 'PUT', `aside=${encodeURIComponent(highlightId)}`);
}

export function clearAside(noteId: string, highlightId: string): Promise<boolean> {
	return kept(noteId, 'DELETE', `aside=${encodeURIComponent(highlightId)}`);
}
