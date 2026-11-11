/**
 * The popover itself: it opens from the keyboard, prints the three facts, and
 * closes with Escape (TASK-DK0095).
 *
 * The open/close behaviour is the platform's `popover`, so the render test can
 * only prove the markup: a labelled trigger that points at a panel, and a panel
 * that carries the facts. The keyboard path belongs to the Playwright test,
 * where a real browser owns that behaviour.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import WhyHere from './WhyHere.svelte';
import type { EditionItem } from './types';

function item(overrides: Partial<EditionItem> = {}): EditionItem {
	return {
		sectionKey: 'front',
		position: 2,
		type: 'article',
		title: 'Harbour dredging approved',
		url: 'https://example.com/one',
		publishedAt: '2026-11-08T06:00:00Z',
		source: 'Long Margin',
		reasons: [
			{ kind: 'included', code: 'matched_feed', params: { alias: 'long-margin' } },
			{ kind: 'included', code: 'within_window', params: { window: '24h' } },
			{ kind: 'included', code: 'unseen', params: {} }
		],
		display: {
			look: 'row',
			unit: 'row',
			presented_as: { look: 'row', width: 'auto', span: 6 }
		},
		...overrides
	};
}

describe('WhyHere', () => {
	it('gives the trigger a name and points it at its own panel', () => {
		const { body } = render(WhyHere, { props: { item: item() } });
		expect(body).toContain('aria-label="Why is “Harbour dredging approved” here?"');
		// The id is generated per instance (`$props.id()`), because the paper is
		// in the DOM twice: the trigger must point at its own panel, not a twin's.
		const target = /popovertarget="([^"]+)"/.exec(body)?.[1];
		expect(target).toBeTruthy();
		expect(body).toContain(`id="${target}"`);
		expect(body).toContain('popover="auto"');
	});

	it('prints the source, the deciding reason, and the presentation', () => {
		const { body } = render(WhyHere, { props: { item: item() } });
		expect(body).toContain('From Long Margin');
		expect(body).toContain('It is inside the 24 hours look-back.');
		expect(body).toContain('Printed as row.');
		expect(body).toContain('Across 6 of 12 columns.');
		// A reason the deciding one speaks for is not repeated at the reader.
		expect(body).toContain('It has not appeared in an earlier edition of this paper.');
	});

	it('prints no item content at all, not even the headline', () => {
		const { body } = render(WhyHere, {
			props: { item: item({ body: [{ kind: 'paragraph', text: 'Secret body text.' }] }) }
		});
		expect(body).not.toContain('Secret body text.');
		// The headline names the *button*; the panel itself prints facts only.
		const panel = body.slice(body.indexOf('class="why-panel'));
		expect(panel).not.toContain('Harbour dredging approved');
	});

	it('still answers when the edition kept no reasons', () => {
		const posed = render(WhyHere, { props: { item: item({ reasons: [] }) } });
		expect(posed.body).toContain(
			'The composer printed it here, and recorded no reason for this edition.'
		);
		const bare = render(WhyHere, {
			props: { item: item({ reasons: [], display: undefined }) }
		});
		expect(bare.body).toContain('This edition kept no record of why this story is here.');
	});
});
