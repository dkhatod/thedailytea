/** A safe, actionable explanation shared by preview and compose job surfaces. */
export function pageLimitMessage(code: string | null | undefined): string | null {
	return code === 'edition_page_limit'
		? 'This paper exceeds the page limit. Reduce the number of stories and try again.'
		: null;
}

/** A failed job's structured reason, as the API states it (`{kind, code, params}`). */
export interface ComposeFailureReason {
	kind: string;
	code: string;
	params: Record<string, unknown>;
}

/**
 * What a curated paper's failure means, in the reader's words.
 *
 * The server sends `{kind, code, params}` and never a sentence (AGENTS.md, structured
 * reasons), so the words live here: a label per stage the engine can fail at, and nothing
 * that claims to know which story or which word was at fault. A code this table does not
 * know still reads plainly — the paper could not be printed — and the structured line
 * beside it carries the detail.
 */
export function curatedFailureMessage(reason: ComposeFailureReason | null | undefined): string | null {
	if (!reason) return null;
	const stage = String(reason.params.stage ?? '');
	const error = String(reason.params.error ?? '');
	if (error === 'exhibit_plate_too_tall') {
		return 'A picture and its key are too large to fit together on a page.';
	}
	if (stage === 'edit' || error === 'edit') {
		return 'Nothing in today’s stories could be given room. The paper needs a story with a reason to print.';
	}
	if (stage === 'facts' || error === 'facts') {
		return 'A source sent something the magazine engine could not read. The edition names every item it left out.';
	}
	if (error === 'value') {
		// A fault, not a refusal: the engine stopped. Say that, rather than blame the stories.
		return 'The magazine engine stopped before it could print this edition.';
	}
	if (stage === 'compose' || error === 'flow') {
		return 'The magazine engine could not fit today’s stories onto the page.';
	}
	return 'The magazine engine could not print this edition.';
}

/**
 * The same reason as one line of detail, so a reader (or a developer reading the page) can
 * quote it: `composer/curated-failed · stage compose · flow`.
 */
export function curatedFailureLine(reason: ComposeFailureReason | null | undefined): string | null {
	if (!reason) return null;
	const parts = Object.entries(reason.params)
		.sort(([a], [b]) => a.localeCompare(b))
		.map(([key, value]) => `${key} ${String(value)}`);
	return [`${reason.kind}/${reason.code}`, ...parts].join(' · ');
}
