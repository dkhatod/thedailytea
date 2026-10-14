import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { DEMO, LIMITED, QUIET } from '../server/fixtures';
import EditionPage from './EditionPage.svelte';
import type { Edition } from './types';

/** The server-rendered HTML of the whole page: what a reader without JS gets. */
function html(edition: Edition, previous: { number: number; localDate: string } | null = null) {
	return render(EditionPage, {
		props: { slug: 'demo', edition, previous, next: null }
	}).body;
}

function ids(markup: string): Set<string> {
	return new Set([...markup.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
}

describe('the normal edition', () => {
	const page = html(DEMO, { number: 41, localDate: '2026-10-11' });

	it('has one h1 with the paper name', () => {
		expect([...page.matchAll(/<h1[\s>]/g)]).toHaveLength(1);
		expect(page).toContain("flipersome's Daily Tea");
	});

	it('puts every story in its own zoomable article', () => {
		const articles = [...page.matchAll(/<article[^>]*\bid="(story-[^"]+)"/g)].map((m) => m[1]);
		expect(articles).toHaveLength(DEMO.items.length);
		expect(new Set(articles).size).toBe(articles.length);
		for (const item of DEMO.items) {
			expect(articles).toContain(`story-${item.sectionKey}-${item.position}`);
		}
	});

	it('gives each story an open link to its own fragment', () => {
		for (const item of DEMO.items) {
			const id = `story-${item.sectionKey}-${item.position}`;
			expect(page).toContain(`class="story-open" href="#${id}"`);
		}
	});

	it('points every "Back to the page" at a section that exists', () => {
		const known = ids(page);
		const backs = [...page.matchAll(/href="#(section-[^"]+)"/g)].map((m) => m[1]);
		expect(backs.length).toBeGreaterThan(0);
		for (const target of backs) expect(known.has(target)).toBe(true);
	});

	it('has no links out of any story', () => {
		const articles = [...page.matchAll(/<article[\s\S]*?<\/article>/g)].map((m) => m[0]);
		expect(articles.length).toBeGreaterThan(0);
		for (const article of articles) {
			expect(article).not.toMatch(/href="https?:/);
			expect(article).not.toMatch(/Read (at|on|the full story)/);
		}
	});

	it('prints each story in full, not an excerpt', () => {
		const lead = DEMO.items.find((i) => i.sectionKey === 'front' && i.position === 0);
		const last = lead?.body?.at(-1) ?? '';
		expect(last.length).toBeGreaterThan(100);
		expect(page).toContain(last.slice(0, 40));
	});

	it('keeps heading levels in order, never skipping a level', () => {
		const levels = [...page.matchAll(/<h([1-6])[\s>]/g)].map((m) => Number(m[1]));
		expect(levels[0]).toBe(1);
		for (let i = 1; i < levels.length; i += 1) {
			expect(levels[i]).toBeLessThanOrEqual(levels[i - 1] + 1);
		}
	});

	it('labels its landmarks and offers a skip link', () => {
		expect(page).toContain('href="#edition"');
		expect(page).toContain('id="edition"');
		expect(page).toMatch(/<nav[^>]*aria-label="Editions"/);
		expect(page).toMatch(/<section[^>]*aria-labelledby="section-front"/);
	});

	it('shows the previous edition and no next-edition line', () => {
		expect(page).toContain('/papers/demo/editions/41');
		expect(page).not.toContain('Next edition');
	});

	it('drops the removed features', () => {
		for (const gone of ['Why is this here', 'Left out of this edition']) {
			expect(page).not.toContain(gone);
		}
	});

	it('does not render a Print button without JavaScript', () => {
		expect(page).not.toContain('Print this edition');
		expect(page).not.toContain('>Print edition<');
	});

	it('names the unavailable source and offers a plain Regenerate form', () => {
		expect(page).toContain('X/Twitter');
		expect(page).toMatch(/<form[^>]*method="post"[^>]*action="\/papers\/demo\/editions\/42\/regenerate"/);
	});

	it('posts Finish issue to this edition', () => {
		expect(page).toMatch(/<form[^>]*method="post"[^>]*action="\/papers\/demo\/editions\/42\/finish"/);
	});
});

describe('the quiet edition', () => {
	const page = html(QUIET);

	it('says so plainly and renders no stories', () => {
		expect(page).toContain('Nothing new today.');
		expect(page).not.toMatch(/<article/);
		expect(page).toContain("That's everything in Tuesday's edition.");
	});
});

describe('the limited edition', () => {
	const page = html(LIMITED);

	it('shows the partial notice and drops empty sections', () => {
		expect(page).toContain('Some sources were unavailable for this edition.');
		expect(page).not.toContain('>Style<');
		expect(page).not.toContain('>Watch<');
	});

	it('still has a zoomable article per story it kept', () => {
		const articles = [...page.matchAll(/<article[^>]*\bid="story-/g)];
		expect(articles).toHaveLength(LIMITED.items.length);
	});
});

describe('hostile content', () => {
	it('escapes markup in titles and bodies', () => {
		const hostile: Edition = {
			...DEMO,
			items: [
				{
					...DEMO.items[0],
					title: '<script>alert(1)</script>',
					body: ['<img src=x onerror=alert(1)>'],
					summary: '<b>bold</b>'
				}
			],
			notices: []
		};
		const page = html(hostile);
		// `<` is escaped, so the text can never open a tag.
		expect(page).not.toContain('<script>alert(1)');
		expect(page).not.toContain('<img src=x');
		expect(page).not.toContain('<b>bold</b>');
		expect(page).toContain('&lt;script>alert(1)&lt;/script>');
	});

	it('does not turn a javascript: URL into a link', () => {
		const hostile: Edition = {
			...DEMO,
			items: [{ ...DEMO.items[0], url: 'javascript:alert(1)' }],
			notices: []
		};
		expect(html(hostile)).not.toContain('javascript:');
	});
});
