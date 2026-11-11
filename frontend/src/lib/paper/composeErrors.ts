/** A safe, actionable explanation shared by preview and compose job surfaces. */
export function pageLimitMessage(code: string | null | undefined): string | null {
	return code === 'edition_page_limit'
		? 'This paper exceeds the page limit. Reduce the number of stories and try again.'
		: null;
}
