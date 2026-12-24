export { DESKS, type DeskRow } from './generated/styleRows';

const FEEDS: Record<string, string> = {
	substack: 'substack', anime: 'anilist', youtube: 'youtube', watching: 'youtube', listening: 'spotify', local: 'all_events'
};
export function feedOf(desk: { id: string; parent?: string | null }): string | null {
	return FEEDS[desk.id] ?? (desk.id === 'news' || desk.parent === 'news' ? 'google_news' : null);
}
