import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import QuietNotice from './QuietNotice.svelte';

/**
 * A quiet section spends no paper on a band (TASK-DK0102). The sentence the
 * section authors for `empty` is what tells the reader it was quiet, not
 * broken, so it must reach the page with the section's title.
 */
describe('QuietNotice', () => {
	it('names each quiet section and says its own sentence', () => {
		const { body } = render(QuietNotice, {
			props: {
				quiet: [
					{ key: 'tech', title: 'Tech', empty: 'Nothing new since your last edition.' },
					{ key: 'local', title: 'Local', empty: 'Nothing from the neighbourhood today.' }
				]
			}
		});
		expect(body).toContain('Quiet today');
		expect(body).toContain('Tech');
		expect(body).toContain('Nothing new since your last edition.');
		expect(body).toContain('Local');
		expect(body).toContain('Nothing from the neighbourhood today.');
	});

	it('renders nothing when every section printed', () => {
		const { body } = render(QuietNotice, { props: { quiet: [] } });
		expect(body).not.toContain('Quiet today');
	});
});
