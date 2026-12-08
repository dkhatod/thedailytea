import { describe, expect, it } from 'vitest';
import { curatedFailureLine, curatedFailureMessage, pageLimitMessage } from './composeErrors';

/**
 * The reader's words for a failed compose. The server sends `{kind, code, params}` and never
 * a sentence, so these labels are the only place a reader meets the reason in English.
 */
describe('curatedFailureMessage', () => {
	it('names the stage the engine failed at', () => {
		expect(curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'compose', error: 'flow' } })).toContain('could not fit');
		expect(curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'edit', error: 'edit' } })).toContain('given room');
		expect(curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'facts', error: 'facts' } })).toContain('could not read');
	});

	it('names a fault as a fault, not as the stories being wrong', () => {
		expect(
			curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'compose', error: 'value' } })
		).toBe('The magazine engine stopped before it could print this edition.');
	});

	it('says the plain thing for a code it does not know, and nothing for no reason', () => {
		expect(
			curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'critic' } })
		).toBe('The magazine engine could not print this edition.');
		expect(curatedFailureMessage(null)).toBeNull();
	});

	it('never puts a server sentence on the page', () => {
		// `params` carries codes only: a sentence in params would be prose from the server.
		const line = curatedFailureLine({
			kind: 'composer',
			code: 'curated-failed',
			params: { stage: 'compose', error: 'flow' }
		});
		expect(line).toBe('composer/curated-failed · error flow · stage compose');
		expect(curatedFailureLine(null)).toBeNull();
	});

	it('leaves the legacy page-limit message alone', () => {
		expect(pageLimitMessage('edition_page_limit')).toContain('page limit');
		expect(pageLimitMessage('compose_failed')).toBeNull();
	});
});

it('explains a keyed exhibit that cannot fit without naming its content', () => {
 expect(curatedFailureMessage({ kind: 'composer', code: 'curated-failed', params: { stage: 'compose', error: 'exhibit_plate_too_tall' } })).toBe('A picture and its key are too large to fit together on a page.');
});
