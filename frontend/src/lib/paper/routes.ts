/**
 * The one owner of the edition-reader URL shape.
 *
 * The reader lives at `/papers/<paper id>/editions/<number>`. The segment is
 * the paper's id until papers get slugs (see `lib/server/editions.ts`). Every
 * place that links into the reader calls these helpers, so the shape cannot
 * drift between onboarding, home and the reader itself.
 */
export function readerBase(paperId: string): string {
	return `/papers/${encodeURIComponent(paperId)}/editions`;
}

export function readerPath(paperId: string, number: number): string {
	return `${readerBase(paperId)}/${number}`;
}

/** The paper's settings page (schedule; more sections later). */
export function settingsPath(paperId: string): string {
	return `/papers/${encodeURIComponent(paperId)}/settings`;
}
