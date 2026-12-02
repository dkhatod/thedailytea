/**
 * The section rows the settings page can name, mirrored from the style.
 *
 * The style owns these rows (`backend/app/curated/styles/magazine/desks.json`).
 * `desks.parity.test.ts` reads that file and fails when the mirror drifts. The
 * mirror exists so the settings page never has to call the internal engine.
 */
export interface DeskRow {
	id: string;
	name: string;
	format: string;
}

export const DESKS: readonly DeskRow[] = [
	{ id: 'news', name: 'News', format: 'briefing' },
	{ id: 'local', name: 'Local', format: 'agenda' },
	{ id: 'watching', name: 'Anime', format: 'watch_grid' },
	{ id: 'youtube', name: 'YouTube', format: 'watch_channels' },
	{ id: 'listening', name: 'Listening', format: 'digest' },
	{ id: 'long_reads', name: 'Long reads', format: 'feature' },
	{ id: 'more', name: 'More', format: 'digest' }
];

/** The row a source's stated desk belongs to, or More for the rest. */
export function deskOf(key: string | null): DeskRow {
	return DESKS.find((desk) => desk.id === key) ?? DESKS[DESKS.length - 1];
}
