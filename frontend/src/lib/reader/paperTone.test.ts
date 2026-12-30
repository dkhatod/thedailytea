import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PageView from '../curated/Page.svelte';
import { contrastRatio, frameOf, type PagePlan } from '../curated/page-plan';
import {
	PAPER_TONES,
	PAPER_TONE_CONTEXT,
	paperToneCss,
	resolvePagePaint
} from './paperTone';

const plan = JSON.parse(
	readFileSync(new URL('../curated/fixtures/lead.json', import.meta.url), 'utf8')
) as PagePlan;
const darkPlan = JSON.parse(
	readFileSync(new URL('../curated/fixtures/parity-skeleton.json', import.meta.url), 'utf8')
) as PagePlan;

describe('reader paper tone on a composed page', () => {
	it('gives newsprint and bright different paper, ink and grain tokens', () => {
		expect(PAPER_TONES.newsprint.paper).not.toBe(PAPER_TONES.bright.paper);
		expect(PAPER_TONES.newsprint.ink).not.toBe(PAPER_TONES.bright.ink);
		expect(PAPER_TONES.newsprint.grain).not.toBe(PAPER_TONES.bright.grain);
		const news = paperToneCss('newsprint');
		const bright = paperToneCss('bright');
		expect(news).toContain(`--paper: ${PAPER_TONES.newsprint.paper}`);
		expect(news).toContain(`--ink: ${PAPER_TONES.newsprint.ink}`);
		expect(bright).toContain(`--paper: ${PAPER_TONES.bright.paper}`);
		expect(bright).toContain(`--grain: ${PAPER_TONES.bright.grain}`);
		expect(bright).toContain(`--paper-tone-newsprint: ${PAPER_TONES.newsprint.paper}`);
	});

	it('tones a light page from the style palette and keeps its two grounds distinct', () => {
		const base = plan.palette!;
		const news = resolvePagePaint(base, false, 'newsprint');
		const bright = resolvePagePaint(base, false, 'bright');
		expect(news.background).toBe(PAPER_TONES.newsprint.paperHi);
		expect(bright.background).toBe(PAPER_TONES.bright.paperHi);
		expect(news.palette.ink).toBe(PAPER_TONES.newsprint.ink);
		expect(news.palette.soft).toBe(PAPER_TONES.newsprint.inkSoft);
		expect(news.palette.hair).not.toBe(bright.palette.hair);
		expect(news.palette.mat).not.toBe(bright.palette.mat);
		const stocked = resolvePagePaint(base, true, 'newsprint');
		expect(stocked.background).toBe(PAPER_TONES.newsprint.paper);
		expect(stocked.background).not.toBe(news.background);
	});

	it('leaves a dark stock page on its own ground in both tones', () => {
		const base = darkPlan.palette!;
		const news = resolvePagePaint(base, true, 'newsprint');
		const bright = resolvePagePaint(base, true, 'bright');
		expect(news.background).toBe(base.stock);
		expect(bright.background).toBe(base.stock);
		expect(news.palette).toEqual(bright.palette);
	});

	it('keeps accent text at least as readable as the style ground', () => {
		const base = plan.palette!;
		const stocked = resolvePagePaint(base, true, 'newsprint');
		const accent = stocked.palette.accent_paper ?? stocked.palette.accent;
		expect(contrastRatio(accent, stocked.background)!).toBeGreaterThanOrEqual(4.5);
		expect(contrastRatio(stocked.palette.accent, stocked.background)!).toBeGreaterThanOrEqual(
			contrastRatio(base.accent, base.stock)!
		);
	});

	it('renders the page through the tone context and leaves an untinted render alone', () => {
		const page = plan.pages[0];
		const props = { page, plan, frame: frameOf(plan), first: page.n === 1 };
		const plain = render(PageView, { props }).body;
		const news = render(PageView, {
			props,
			context: new Map([[PAPER_TONE_CONTEXT, () => 'newsprint']])
		}).body;
		const bright = render(PageView, {
			props,
			context: new Map([[PAPER_TONE_CONTEXT, () => 'bright']])
		}).body;
		expect(news).not.toBe(plain);
		expect(news).not.toBe(bright);
		expect(news).toContain(PAPER_TONES.newsprint.paper);
		expect(bright).toContain(PAPER_TONES.bright.paper);
		expect(plain).not.toContain(PAPER_TONES.newsprint.paper);
	});
});
