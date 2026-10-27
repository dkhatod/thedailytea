import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import ReaderBar from './ReaderBar.svelte';

const props = {
	paperName: 'The Daily Tea',
	mode: 'newspaper' as const,
	rangeLabel: 'A1–A2',
	pageKeys: ['A1', 'A2', 'B1'],
	activeKeys: ['A1', 'A2'],
	scaleLabel: 'Fit',
	canZoomOut: false,
	canZoomIn: true,
	galleryOpen: false,
	settingsOpen: false,
	onMode: () => {},
	onJump: () => {},
	onGallery: () => {},
	onZoom: () => {},
	onSettings: () => {}
};

describe('the reader bar', () => {
	it('prints the paper and the place, then the controls', () => {
		const body = render(ReaderBar, { props }).body;
		expect(body).toContain('The Daily Tea');
		expect(body).toContain('A1–A2');
		// The edition number is printed on the paper itself, not in the bar.
		expect(body).not.toContain('No. 12');
	});

	it('marks both pages of the open spread as current', () => {
		const body = render(ReaderBar, { props }).body;
		expect(body.match(/aria-current="page"/g)?.length).toBe(2);
	});

	it('marks the active mode and disables the zoom floor', () => {
		const body = render(ReaderBar, { props }).body;
		expect(body).toContain('aria-pressed="true"');
		expect(body).toContain('aria-label="Zoom out"');
		expect(body).toMatch(/aria-label="Zoom out"[^>]*disabled/);
	});

	it('names the page a continuation came from, for the way back', () => {
		const body = render(ReaderBar, { props: { ...props, returnLabel: 'A1' } }).body;
		expect(body).toContain('Return to A1');
		expect(body).toContain('aria-label="Return to A1"');
	});

	it('names the gallery control after its target: all pages, or the cover in magazine', () => {
		const newspaper = render(ReaderBar, { props }).body;
		expect(newspaper).toContain('See all pages');

		const magazine = render(ReaderBar, { props: { ...props, mode: 'magazine', galleryOpen: true } }).body;
		expect(magazine).toContain('aria-pressed="true"');
		expect(magazine).toContain('Return to the pages');

		const magazineClosed = render(ReaderBar, { props: { ...props, mode: 'magazine' } }).body;
		expect(magazineClosed).toContain('Open the cover');
	});
});

describe('the notebook link', () => {
	it('appears only when the reader has a notebook to open', () => {
		const withLink = render(ReaderBar, { props: { ...props, notebookHref: '/notes' } }).body;
		expect(withLink).toContain('href="/notes"');
		expect(withLink).toContain('Notebook');

		// A host without a notebook gets no dead link.
		const withoutLink = render(ReaderBar, { props }).body;
		expect(withoutLink).not.toContain('href="/notes"');
	});
});
