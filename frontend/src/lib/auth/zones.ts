/**
 * The timezone list for the sign-up select.
 *
 * Newer ICU also lists 'UTC' among the IANA zones; the explicit prefix plus a
 * Set dedupes, so the keyed each never sees a duplicate key (a duplicate key
 * would crash the page client-side). A detected zone the platform list lacks
 * (older ICU) is prepended, so the user's own zone is always selectable.
 */
export function timezoneOptions(detected: string, platform: string[]): string[] {
	const known = new Set(['UTC', ...platform]);
	if (!detected || known.has(detected)) return [...known];
	return [detected, ...known];
}
