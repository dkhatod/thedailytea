import type { ArchiveEdition } from './types';

export function monthBounds(month: string): { start: string; end: string } {
	const [year, number] = month.split('-').map(Number);
	return { start: `${month}-01`, end: new Date(Date.UTC(year, number, 1)).toISOString().slice(0, 10) };
}

export function moveMonth(month: string, delta: number): string {
	const [year, number] = month.split('-').map(Number);
	return new Date(Date.UTC(year, number - 1 + delta, 1)).toISOString().slice(0, 7);
}

export function dayLabel(day: string): string {
	return new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${day}T00:00:00Z`));
}

export function monthLabel(month: string): string {
	return new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${month}-01T00:00:00Z`));
}

export function groupDays(editions: ArchiveEdition[]): Map<string, ArchiveEdition[]> {
	const days = new Map<string, ArchiveEdition[]>();
	for (const edition of editions) {
		const group = days.get(edition.archive_date);
		if (group) group.push(edition);
		else days.set(edition.archive_date, [edition]);
	}
	return days;
}

export function filterEditions(editions: ArchiveEdition[], paper: string, unread: (edition: ArchiveEdition) => boolean | null): ArchiveEdition[] {
	return editions.filter((edition) => paper === 'all' || (paper === 'unread' ? unread(edition) === true : edition.paper_id === paper));
}
