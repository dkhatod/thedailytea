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
	/** One plain line on what the section collects, for the settings row. */
	how: string;
}

export const DESKS: readonly DeskRow[] = [
	{ id: 'substack', name: 'Substack', format: 'briefing', how: 'Posts from your publications' },
	{ id: 'news', name: 'News', format: 'briefing', how: 'Articles from your sources' },
	{ id: 'world', name: 'World', format: 'wire', how: 'Stories filed under World' },
	{ id: 'nation', name: 'Nation', format: 'wire', how: 'Stories filed under Nation' },
	{ id: 'business', name: 'Business', format: 'wire', how: 'Stories filed under Business' },
	{ id: 'technology', name: 'Technology', format: 'wire', how: 'Stories filed under Technology' },
	{ id: 'science', name: 'Science', format: 'wire', how: 'Stories filed under Science' },
	{ id: 'health', name: 'Health', format: 'wire', how: 'Stories filed under Health' },
	{ id: 'sports', name: 'Sports', format: 'wire', how: 'Stories filed under Sports' },
	{ id: 'entertainment', name: 'Entertainment', format: 'wire', how: 'Stories filed under Entertainment' },
	{ id: 'anime', name: 'Anime', format: 'digest', how: 'Episodes and listings from AniList' },
	{ id: 'local', name: 'Local', format: 'agenda', how: 'Events near you' },
	{ id: 'watching', name: 'Watching', format: 'watch_grid', how: 'Shows and episodes' },
	{ id: 'youtube', name: 'YouTube', format: 'watch_channels', how: 'Videos from channels you follow' },
	{ id: 'listening', name: 'Listening', format: 'digest', how: 'Podcasts, albums and tracks' },
	{ id: 'long_reads', name: 'Long reads', format: 'feature', how: 'Articles over 15 minutes' },
	{ id: 'more', name: 'More', format: 'digest', how: 'Everything that fits nowhere else' },
	{ id: 'practical', name: 'Practical', format: 'briefing', how: 'Recipes and how-tos, with steps' }
];

/** The row a source's stated desk belongs to, or More for the rest. */
export function deskOf(key: string | null): DeskRow {
	return DESKS.find((desk) => desk.id === key) ?? DESKS[DESKS.length - 1];
}

/** The plugin that feeds a section, for its Add source link. Topics and News take Google News. */
const FEEDS: Record<string, string> = {
	substack: 'substack', anime: 'anilist', youtube: 'youtube', watching: 'youtube', listening: 'spotify', local: 'all_events'
};
export function feedOf(desk: { id: string; parent?: string | null }): string | null {
	return FEEDS[desk.id] ?? (desk.id === 'news' || desk.parent === 'news' ? 'google_news' : null);
}
