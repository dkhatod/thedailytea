import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PhoneBar from './PhoneBar.svelte';
import PhoneSizeSheet from './PhoneSizeSheet.svelte';

const bar = {
	paperName: 'The Daily Tea',
	pageNo: 5,
	pageCount: 19,
	onContents: () => {},
	onSize: () => {}
};

describe('the phone bar', () => {
	it('states the paper, the position as a count, and the size control', () => {
		const body = render(PhoneBar, { props: bar }).body;
		expect(body).toContain('The Daily Tea');
		// The count is the composition's own, never a strip of sheet names.
		expect(body).toContain('5 of 19');
		expect(body).toContain('aria-label="Page 5 of 19"');
		expect(body).toContain('Aa');
	});

	it('is 48 px and quiet at rest', () => {
		const body = render(PhoneBar, { props: bar }).body;
		expect(body).toContain('data-hidden="0"');
		expect(body).toMatch(/class="count[^"]*" aria-label="Page 5 of 19"/);
	});

	it('opens the contents only when the paper prints one', () => {
		expect(render(PhoneBar, { props: bar }).body).toContain('aria-label="Contents"');
		const noContents = render(PhoneBar, { props: { ...bar, onContents: null } }).body;
		expect(noContents).not.toContain('aria-label="Contents"');
		// The name is still there: it is the paper's, not a button when it opens nothing.
		expect(noContents).toContain('The Daily Tea');
	});

	it('marks a short paper with its own count, not a longer one', () => {
		const body = render(PhoneBar, { props: { ...bar, pageNo: 4, pageCount: 4 } }).body;
		expect(body).toContain('4 of 4');
	});
});

describe('the phone text-size sheet', () => {
	const sheet = { current: 'm' as const, pages: {} as Record<'s' | 'm' | 'l', number>, onPick: () => {}, onClose: () => {} };

	it('states the three steps at their body sizes', () => {
		const body = render(PhoneSizeSheet, { props: sheet }).body;
		expect(body).toContain('Small');
		expect(body).toContain('Default');
		expect(body).toContain('Large');
		expect(body).toContain('Body 16 px');
		expect(body).toContain('Body 17 px');
		expect(body).toContain('Body 20 px');
	});

	it('prints a step’s page count only when the paper holds that composition', () => {
		const body = render(PhoneSizeSheet, { props: { ...sheet, pages: { m: 19 } } }).body;
		expect(body).toContain('19 pages');
		expect(body).toContain('Not composed yet');
	});

	it('names the step being composed instead of pretending it is done', () => {
		const body = render(PhoneSizeSheet, { props: { ...sheet, pending: 'l' } }).body;
		expect(body).toContain('Composing…');
	});

	it('says why a step could not be taken, in the reader’s words', () => {
		const body = render(PhoneSizeSheet, {
			props: { ...sheet, notice: 'This paper has not been composed at that size yet.' }
		}).body;
		expect(body).toContain('has not been composed at that size yet');
		expect(body).toContain('role="status"');
	});

	it('marks the current step, so a reader knows what they are reading at', () => {
		const body = render(PhoneSizeSheet, { props: { ...sheet, current: 'm' } }).body;
		expect(body.match(/aria-pressed="true"/g)?.length).toBe(1);
		expect(body).toContain('Current size');
	});
});
