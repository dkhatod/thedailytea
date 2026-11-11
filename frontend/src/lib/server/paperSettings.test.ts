import { describe, expect, it, vi } from 'vitest';
import { readPaperSettings, resetPaperLayout, savePaperSettings } from './paperSettings';
import { apiFetch } from './api';
import { derivedLabel, derivedSentence, printedLook } from '../settings/blockGeometry';
import type { Block, Layout } from '../paper/layout';

vi.mock('./api', () => ({ apiFetch: vi.fn(), messageFor: () => 'Unavailable' }));

const source = { id: '1', alias: 'demo', name: 'Demo', tags: [], channels: [] };

const event = {
	params: { slug: 'paper' },
	url: new URL('https://tea.example/papers/paper/settings'),
	cookies: { get: () => 'session' }
} as unknown as Parameters<typeof readPaperSettings>[0];

/** The answer the API sends beside a block: what it prints at, and why. */
const answered = {
	look: 'story',
	width: 'auto',
	height: 'auto',
	decided_by: { kind: 'block', code: 'style', params: { style: 'lead' } },
	because: null,
	adjusted_from: null
} as const;

function preset(withAnswer: boolean): Layout {
	const block: Block = { key: 'lead', style: 'lead', max: 1 };
	if (withAnswer) block.resolved = answered;
	return {
		schema: 3,
		name: 'Front page',
		sections: [{ key: 'front', title: 'Front Page', pages: 'dynamic', blocks: [block] }]
	};
}

/** The settings form as the surface posts it: every section named, and a schedule. */
function form(overrides: Record<string, string> = {}): FormData {
	const data = new FormData();
	data.set('sections.0.key', 'front');
	data.set('sections.0.title', 'Front Page');
	data.set('sections.0.pages', 'dynamic');
	data.append('day', '1');
	data.set('time', '07:00');
	for (const [name, value] of Object.entries(overrides)) data.set(name, value);
	return data;
}

describe('paper settings loader', () => {
	it('loads bounded choices and resolves draft aliases without reading the whole library', async () => {
		vi.mocked(apiFetch).mockImplementation(async (_event, path, options) => {
			if (path.endsWith('/schedule')) return { ok: true, data: {} } as never;
			if (path.endsWith('/layout')) return { ok: true, data: { layout: { sections: [{ key: 'news', feed: { aliases: ['demo', 'missing'] } }] }, presets: {} } } as never;
			if (path.endsWith('/settings/sources')) return { ok: true, data: { items: [], next_cursor: null } } as never;
			if (path.endsWith('/settings/tags')) return { ok: true, data: { items: [], next_cursor: null } } as never;
			if (path.endsWith('/settings/sources/lookup')) {
				expect(options?.body).toEqual({ aliases: ['demo', 'missing'] });
				return { ok: true, data: { items: [source] } } as never;
			}
			if (path.endsWith('/settings/coverage')) return { ok: true, data: { total: 1, routed: 1, silent: 0, sections: [{ key: 'news', sources: 1 }] } } as never;
			if (path === '/v1/profiles/default') return { ok: true, data: { name: 'Paper' } } as never;
			throw new Error(`Unexpected API read: ${path}`);
		});
		const data = await readPaperSettings(event);
		expect(data.sources).toEqual([]);
		expect(data.selectedSources).toEqual([source]);
		expect(data.coverage?.total).toBe(1);
	});
});

describe('a save answers with the layout the paper now has', () => {
	/** A read of the stored paper, and a write that answers as the API does. */
	function mock(written: Layout): { sent: Layout[] } {
		const sent: Layout[] = [];
		vi.mocked(apiFetch).mockImplementation(async (_event, path, options) => {
			if (path.endsWith('/layout') && options?.method === 'PUT') {
				sent.push((options.body as { layout: Layout }).layout);
				return { ok: true, data: { layout: written, presets: {} } } as never;
			}
			if (path.endsWith('/layout')) {
				return { ok: true, data: { layout: preset(false), presets: { front_page: preset(false) } } } as never;
			}
			if (path.endsWith('/schedule')) {
				return { ok: true, data: { days: [1], time: '07:00' } } as never;
			}
			throw new Error(`Unexpected API read: ${path}`);
		});
		return { sent };
	}

	it('carries the answer into the result, so the surface needs no reload', async () => {
		const { sent } = mock(preset(true));
		const result = await savePaperSettings(event, form());

		expect(result.ok).toBe(true);
		if (!result.ok) return;
		// The stored paper holds what the person chose; the answer is beside it.
		expect(result.layout.sections[0].blocks?.[0]?.resolved).toEqual(answered);
		// And the answer never travels back: the save sent a layout without it.
		expect('resolved' in (sent[0].sections[0].blocks?.[0] ?? {})).toBe(false);
	});

	it('a reset writes the preset and answers with the answer the API added', async () => {
		const { sent } = mock(preset(true));
		const result = await resetPaperLayout(event);

		expect(result.ok).toBe(true);
		if (!result.ok) return;
		expect(result.layout.sections[0].blocks?.[0]?.resolved).toEqual(answered);
		// A server answer read from the preset must not be posted back as a key:
		// the API refuses a block that carries it, so the reset would fail.
		expect('resolved' in (sent[0].sections[0].blocks?.[0] ?? {})).toBe(false);
	});
});

describe("the payload's answer in the surface's words", () => {
	/**
	 * The one place the two halves meet. A block the server answers for names the
	 * look; a block it declines to predict (`resolved: null`) must not borrow a
	 * look name from anywhere — the surface says the paper decides.
	 */
	const block = (resolved: Block['resolved']): Block => ({
		key: 'main',
		selection: { aliases: ['demo'] },
		resolved
	});

	it('names the look when the server sent one', () => {
		expect(printedLook(block(answered))).toBe('story');
		expect(derivedLabel(block(answered), 'look')).toBe('No choice — the paper prints Story');
		expect(derivedSentence(block(answered), 'look')).toBe(
			'Prints as Story. The page may still narrow it.'
		);
	});

	it('says the paper decides when the server declined, and never a look name', () => {
		expect(printedLook(block(null))).toBe('auto');
		expect(derivedLabel(block(null), 'look')).toBe('No choice — the paper decides');
		expect(derivedSentence(block(null), 'look')).toBe(
			'The composer picks the look the items suit.'
		);
		// The same words as a block from a payload that predates the answer, so a
		// reader who reloads mid-change does not see two different stories.
		expect(derivedLabel(block(undefined), 'look')).toBe(derivedLabel(block(null), 'look'));
	});
});
