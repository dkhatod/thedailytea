import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { EditionStampHeader, EditionStampView } from '../layout/editionStamp';
import ReaderChrome from './ReaderChrome.svelte';

const STAMP: EditionStampView = {
	status: 'match',
	complete: true,
	recipeRecorded: true,
	identityDigestPrefix: 'sha256:abcdef012345',
	checks: [{ name: 'plan', state: 'pass' }],
	stages: [{ name: 'verify', state: 'pass' }],
	reasons: [{ kind: 'replay', code: 'scope_render_only', label: 'Stored pages only', params: null, known: true }],
	local: false
};
const HEADER: EditionStampHeader = {
	paperName: 'Riverbend Daily',
	number: 42,
	localDate: '2026-10-12',
	composedAt: '2026-10-12T10:02:00Z',
	timezone: 'America/New_York'
};

function html(stamp: EditionStampView | null = STAMP, replayHref: string | null = null): string {
	return render(ReaderChrome, {
		props: { edgeHint: null, edgeSide: 'right', flash: null, help: '', stamp, header: HEADER, replayHref }
	}).body;
}

describe('the reader chrome stamp disclosure', () => {
	it('offers a native disclosure with the compact render stamp', () => {
		const page = html();
		expect(page).toContain('<details');
		expect(page).toContain('<summary');
		expect(page).toContain('Edition check');
		expect(page).toContain('data-stamp-compact="true"');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Recipe');
		expect(page).toContain('Recorded');
	});

	it('renders no disclosure without a stamp payload', () => {
		const page = html(null);
		expect(page).not.toContain('stamp-disclosure');
		expect(page).not.toContain('Edition check');
	});

	it('offers the render-only replay lab link inside the stamp disclosure', () => {
		const page = html(STAMP, '/papers/paper/editions/42/replay');
		const disclosure = page.indexOf('stamp-disclosure');
		const link = page.indexOf('href="/papers/paper/editions/42/replay"');
		expect(disclosure).toBeGreaterThan(-1);
		expect(link).toBeGreaterThan(disclosure);
		expect(page).toContain('Replay lab');
		expect(page).not.toMatch(/href="[^"]*check=recipe/);
		expect(html(STAMP)).not.toContain('Replay lab');
	});

	it('hides the disclosure in print and uses no storage or browser fetch', () => {
		const source = readFileSync(new URL('./ReaderChrome.svelte', import.meta.url), 'utf8');
		const print = source.slice(source.indexOf('@media print'));
		expect(print).toContain('.stamp-disclosure');
		expect(print).toMatch(/\.stamp-disclosure\s*\{[^}]*display:\s*none/);
		expect(source).not.toMatch(/localStorage|sessionStorage|fetch\(/);
	});

	it('gives the summary and the opened replay lab link a 44 px touch target', () => {
		const source = readFileSync(new URL('./ReaderChrome.svelte', import.meta.url), 'utf8');
		expect(source).toMatch(/\.stamp-disclosure summary\s*\{[^}]*min-height:\s*44px/);
		expect(source).toMatch(/\.stamp-disclosure summary\s*\{[^}]*min-width:\s*44px/);
		expect(source).toMatch(/\.replay-lab-link a\s*\{[^}]*min-height:\s*44px/);
		expect(source).toMatch(/\.replay-lab-link a\s*\{[^}]*min-width:\s*44px/);
	});
});
