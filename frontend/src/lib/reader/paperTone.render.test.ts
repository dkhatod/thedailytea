import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PageView from '../curated/Page.svelte';
import { frameOf, type PagePlan } from '../curated/page-plan';

const plan = JSON.parse(
	readFileSync(new URL('../curated/fixtures/lead.json', import.meta.url), 'utf8')
) as PagePlan;
const darkPlan = JSON.parse(
	readFileSync(new URL('../curated/fixtures/parity-skeleton.json', import.meta.url), 'utf8')
) as PagePlan;

function draw(source: PagePlan, tone?: 'newsprint' | 'bright'): string {
	const page = source.pages[0];
	return render(PageView, {
		props: { page, plan: source, frame: frameOf(source), first: page.n === 1 },
		context: tone ? new Map([['tdt-paper-tone', () => tone]]) : undefined
	}).body;
}

describe('the reader paper tone reaches the composed page', () => {
	it('changes the page ground and ink between newsprint and bright', () => {
		const plain = draw(plan);
		const news = draw(plan, 'newsprint');
		const bright = draw(plan, 'bright');
		expect(news).not.toBe(plain);
		expect(news).not.toBe(bright);
		expect(news).toContain('#f2e6c6');
		expect(bright).toContain('#faf8f1');
		expect(bright).toContain('#201c17');
	});

	it('keeps the dark stock page ground and ink', () => {
		const plain = draw(darkPlan);
		expect(draw(darkPlan, 'newsprint')).toBe(plain);
		expect(draw(darkPlan, 'bright')).toBe(plain);
	});
});
