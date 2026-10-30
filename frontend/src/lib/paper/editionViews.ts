export const VIEW_STORAGE_PREFIX = 'tdt-edition-view-v1:';

function viewKey(paperId: string, number: number): string | null {
	if (
		typeof paperId !== 'string' ||
		paperId.trim().length === 0 ||
		paperId !== paperId.trim() ||
		!Number.isSafeInteger(number) ||
		number < 1
	) return null;

	return `${VIEW_STORAGE_PREFIX}${encodeURIComponent(paperId)}:${number}`;
}

/** null means storage or input is unavailable/invalid; false means no marker. */
export function readEditionView(paperId: string, number: number): boolean | null {
	try {
		const key = viewKey(paperId, number);
		if (key === null || typeof window === 'undefined') return null;
		const value = window.localStorage.getItem(key);
		return value === null ? false : value === '1' ? true : null;
	} catch {
		return null;
	}
}

/** Returns whether the browser successfully stored the marker. */
export function markEditionViewed(paperId: string, number: number): boolean {
	try {
		const key = viewKey(paperId, number);
		if (key === null || typeof window === 'undefined') return false;
		window.localStorage.setItem(key, '1');
		return true;
	} catch {
		return false;
	}
}
