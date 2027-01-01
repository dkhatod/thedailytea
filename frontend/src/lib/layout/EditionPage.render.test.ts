import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { PLACED } from '../server/fixtures';
import EditionPage from './EditionPage.svelte';
import type { Edition } from './types';
import type { EditionStampView } from './editionStamp';
import { unavailableEditionStamp } from './editionStamp';

/**
 * The synthetic paper these render tests draw. Built from the reader's placed
 * fixture, unplaced and with its own name, so a render bug cannot hide behind
 * the wordmark's fixed copy.
 */
const ITEMS = PLACED.items.map((item) => {
	const copy = { ...item };
	delete copy.placement;
	return copy;
});
const NOTICE = { sectionKey: 'games', source: 'X/Twitter', lastSuccessfulAt: '2026-10-11T10:00:00Z' };
const PAPER: Edition = {
	paperName: 'Riverbend Daily',
	number: 42,
	localDate: '2026-10-12',
	composedAt: '2026-10-12T10:02:00Z',
	timezone: PLACED.timezone,
	status: 'ready',
	layout: PLACED.layout,
	items: ITEMS,
	notices: [NOTICE]
};
/** Nothing new: the same paper with every section empty. */
const EMPTY: Edition = {
	...PAPER,
	number: 43,
	localDate: '2026-10-13',
	composedAt: '2026-10-13T10:02:00Z',
	items: [],
	notices: []
};
/** A partial edition where only a lead and two essays had anything. */
const PARTIAL: Edition = {
	...PAPER,
	number: 44,
	localDate: '2026-10-14',
	composedAt: '2026-10-14T10:02:00Z',
	status: 'partial',
	items: [ITEMS[0], ITEMS[3], ITEMS[4]],
	notices: [NOTICE]
};

/** The server-rendered HTML of the whole page: what a reader without JS gets. */
function html(
	edition: Edition,
	previous: { number: number; localDate: string } | null = null,
	editions: { number: number; localDate: string }[] = [
		{ number: edition.number, localDate: edition.localDate }
	],
	hasMore = false
) {
	return render(EditionPage, {
		props: { slug: 'paper', edition, previous, next: null, editions, hasMore }
	}).body;
}

function ids(markup: string): Set<string> {
	return new Set([...markup.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
}

describe('the normal edition', () => {
	const page = html(PAPER, { number: 41, localDate: '2026-10-11' });

	it('has one h1 with the paper name', () => {
		expect([...page.matchAll(/<h1[\s>]/g)]).toHaveLength(1);
		// Scoped to the h1: the wordmark also says "The Daily Tea" and would pass a page-wide check.
		expect(page).toMatch(/<h1[^>]*>\s*Riverbend Daily\s*<\/h1>/);
	});

	it('links the toolbar wordmark to home', () => {
		expect(page).toMatch(/<a[^>]*href="\/home"[^>]*>\s*The Daily Tea\s*<\/a>/);
	});

	it('lists past editions in a sidebar that links to the reader', () => {
		const body = html(PAPER, null, [
			{ number: 42, localDate: '2026-10-12' },
			{ number: 41, localDate: '2026-10-11' }
		]);
		expect(body).toMatch(/<summary[^>]*>[\s\S]*?Past editions/);
		expect(body).toContain('href="/papers/paper/editions/42"');
		expect(body).toContain('href="/papers/paper/editions/41"');
	});

	it('says so when the sidebar leaves older editions out', () => {
		expect(html(PAPER, null, [{ number: 42, localDate: '2026-10-12' }], true)).toContain(
			'Showing the newest'
		);
	});

	it('puts every story in its own zoomable article', () => {
		const articles = [...page.matchAll(/<article[^>]*\bid="(story-[^"]+)"/g)].map((m) => m[1]);
		expect(articles).toHaveLength(PAPER.items.length);
		expect(new Set(articles).size).toBe(articles.length);
		for (const item of PAPER.items) {
			expect(articles).toContain(`story-${item.sectionKey}-${item.position}`);
		}
	});

	it('gives each story an open link to its own fragment', () => {
		for (const item of PAPER.items) {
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
		const lead = PAPER.items.find((i) => i.sectionKey === 'front' && i.position === 0);
		const last = lead?.body?.findLast((block) => block.kind === 'paragraph');
		const text = last && last.kind === 'paragraph' ? last.text : '';
		expect(text.length).toBeGreaterThan(100);
		expect(page).toContain(text.slice(0, 40));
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

	it('links the previous edition and no newer one', () => {
		expect(page).toContain('/papers/paper/editions/41');
		// No. 42 is the newest: nothing links forward.
		expect(page).not.toContain('/papers/paper/editions/43');
	});

	it('sets one sheet per section, lettered, with the masthead only on the first', () => {
		const sheets = [...page.matchAll(/<div id="page-([A-Z]1)" class="sheet/g)].map((m) => m[1]);
		// Pages are split between two columns, so compare the set, not the order.
		expect([...sheets].sort()).toEqual(['A1', 'B1', 'C1', 'D1', 'E1']);
		expect([...page.matchAll(/<h1[\s>]/g)]).toHaveLength(1);
		// The bar has a button for every lettered sheet, pointing at its id.
		for (const label of sheets) expect(page).toContain(`href="#page-${label}"`);
	});

	it('places every page exactly once, in one of the two columns', () => {
		const ids = [...page.matchAll(/<div id="(page-[^"]+)" class="sheet/g)].map((m) => m[1]);
		expect(new Set(ids).size).toBe(ids.length);
		expect(ids).toHaveLength(6);
	});

	it('keeps document order for a single column with order classes', () => {
		for (const [index, label] of ['A1', 'B1', 'C1', 'D1', 'E1', 'Back-page'].entries()) {
			// The wrapper may be followed by Svelte's hydration comments.
			const wrapper = new RegExp(
				`class="[^"]*\\b(order-(?:\\d+|last))\\b[^"]*">(?:<!--[^>]*-->)*<div id="page-${label}"`
			);
			const match = page.match(wrapper);
			expect(match, `order class for ${label}`).not.toBeNull();
			if (index < 12) expect(match?.[1]).toBe(`order-${index + 1}`);
		}
	});

	it('gives the back page an id without spaces', () => {
		expect(page).toContain('id="page-Back-page"');
		expect(page).not.toMatch(/id="[^"]* [^"]*"/);
	});

	it('drops the removed features', () => {
		for (const gone of ['Why is this here', 'Left out of this edition']) {
			expect(page).not.toContain(gone);
		}
	});

	it('offers the static print link without a Print button without JavaScript', () => {
		expect(page).toMatch(
			/<a[^>]*href="\/papers\/paper\/editions\/42\/print"[^>]*>[\s\S]*?Print this edition[\s\S]*?<\/a>/
		);
		expect(page).not.toMatch(/<button[^>]*>(?:(?!<\/button>)[\s\S])*Print this edition/);
		expect(page).not.toContain('>Print edition<');
	});

	it('names the unavailable source and offers a plain Regenerate form', () => {
		expect(page).toContain('X/Twitter');
		expect(page).toMatch(/<form[^>]*method="post"[^>]*action="\/papers\/paper\/editions\/42\/regenerate"/);
	});

	it('posts Finish issue to this edition', () => {
		expect(page).toMatch(/<form[^>]*method="post"[^>]*action="\/papers\/paper\/editions\/42\/finish"/);
	});
});

describe('edition source credits', () => {
	it('passes the edition credits through to the colophon footer once with a safe link', () => {
		const page = html({
			...PAPER,
			credits: [
				{ text: 'Data from Example', url: 'https://example.org/data' },
				{ text: 'Data from Example', url: 'https://example.org/data' }
			]
		});
		expect(page.match(/Data from Example/g)).toHaveLength(1);
		expect(page).toContain('data-credit-line');
		expect(page).toContain('href="https://example.org/data"');
		expect(page).toContain('rel="noopener noreferrer"');
	});

	it('draws no credit line when the edition declares none', () => {
		expect(html(PAPER)).not.toContain('data-credit-line');
	});
});

describe('reader navigation and quiet sections', () => {
	const quietSections = [{ key: 'front', title: 'Front Page', empty: 'Nothing new since your last edition.' }];

	it('offers the notebook in the fallback reader', () => {
		expect(html(EMPTY)).toMatch(/<a[^>]*href="\/notes"[^>]*>\s*Notebook/);
	});

	it('does not repeat section details when the whole edition is empty', () => {
		const page = html({ ...EMPTY, quietSections });
		expect(page).toContain('Nothing new today.');
		expect(page).not.toContain('Quiet today');
	});

	it('keeps quiet section details when other stories exist', () => {
		const page = html({ ...PAPER, quietSections });
		expect(page).toContain('Quiet today');
		expect(page).toContain('Nothing new since your last edition.');
	});
});

describe('the quiet edition', () => {
	const page = html(EMPTY);

	it('says so plainly and renders no stories', () => {
		expect(page).toContain('Nothing new today.');
		expect(page).not.toMatch(/<article/);
		expect(page).toContain("That's everything in Tuesday's edition.");
	});
});

describe('the limited edition', () => {
	const page = html(PARTIAL);

	it('shows the partial notice and drops empty sections', () => {
		expect(page).toContain('Some sources were unavailable for this edition.');
		expect(page).not.toContain('>Style<');
		expect(page).not.toContain('>Watch<');
	});

	it('still has a zoomable article per story it kept', () => {
		const articles = [...page.matchAll(/<article[^>]*\bid="story-/g)];
		expect(articles).toHaveLength(PARTIAL.items.length);
	});
});

describe('hostile content', () => {
	it('escapes markup in titles and bodies', () => {
		const hostile: Edition = {
			...PAPER,
			items: [
				{
					...PAPER.items[0],
					title: '<script>alert(1)</script>',
					body: [{ kind: 'paragraph', text: '<img src=x onerror=alert(1)>' }],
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
			...PAPER,
			items: [{ ...PAPER.items[0], url: 'javascript:alert(1)' }],
			notices: []
		};
		expect(html(hostile)).not.toContain('javascript:');
	});
});

describe('body blocks', () => {
	const withBody = (body: NonNullable<Edition['items'][number]['body']>, extra = {}): string =>
		html({ ...PAPER, items: [{ ...PAPER.items[0], body, image: undefined, ...extra }], notices: [] });

	it('renders every block kind', () => {
		const page = withBody([
			{ kind: 'paragraph', text: 'First paragraph of the story.' },
			{ kind: 'heading', level: 2, text: 'A section heading' },
			{ kind: 'list', ordered: true, items: ['one', 'two'] },
			{ kind: 'list', ordered: false, items: ['red', 'green'] },
			{ kind: 'quote', text: 'A quoted line.' },
			{ kind: 'code', text: 'let x = 1;' },
			{ kind: 'image', url: 'https://example.com/pic.jpg', alt: 'A picture' }
		]);
		expect(page).toContain('First paragraph of the story.');
		expect(page).toMatch(/<h4[^>]*>\s*A section heading/);
		expect(page).toMatch(/<ol[^>]*>[\s\S]*<li>one<\/li>/);
		expect(page).toMatch(/<ul[^>]*>[\s\S]*<li>red<\/li>/);
		expect(page).toMatch(/<blockquote[^>]*>\s*A quoted line\./);
		expect(page).toMatch(/<pre[^>]*>let x = 1;<\/pre>/);
		expect(page).toContain('src="https://example.com/pic.jpg"');
	});

	it('does not repeat the lead image inside the body', () => {
		const page = withBody(
			[
				{ kind: 'paragraph', text: 'Text before.' },
				{ kind: 'image', url: 'https://example.com/lead.jpg', alt: 'Lead' },
				{ kind: 'paragraph', text: 'Text after.' }
			],
			{ image: { url: 'https://example.com/lead.jpg', alt: 'Lead' } }
		);
		expect([...page.matchAll(/src="https:\/\/example\.com\/lead\.jpg"/g)]).toHaveLength(1);
	});

	it('draws a non-http image as a placeholder, not an <img>', () => {
		const page = withBody([{ kind: 'image', url: 'javascript:alert(1)', alt: 'Bad' }]);
		expect(page).not.toContain('javascript:');
		expect(page).not.toMatch(/<img[^>]*alert/);
	});

	it('falls back to the summary when an item has no body', () => {
		const page = html({
			...PAPER,
			items: [{ ...PAPER.items[1], body: undefined, summary: 'Only a summary exists.' }],
			notices: []
		});
		expect(page).toContain('Only a summary exists.');
	});
});

describe('the next scheduled edition', () => {
	function withNext(nextEdition: { at: string; timezone: string } | null) {
		return render(EditionPage, {
			props: {
				slug: 'paper',
				edition: PAPER,
				previous: null,
				next: null,
				editions: [],
				hasMore: false,
				nextEdition
			}
		}).body;
	}

	it("says when it comes, in the paper's timezone, and links to the schedule", () => {
		const page = withNext({ at: '2026-10-13T11:00:00Z', timezone: 'America/New_York' });
		expect(page).toContain('Your next edition: Tuesday, October 13 at 7:00 AM.');
		expect(page).toMatch(/<a[^>]*href="\/papers\/paper\/settings"[^>]*>\s*Change schedule\s*<\/a>/);
	});

	it('says nothing when no edition is scheduled', () => {
		expect(withNext(null)).not.toContain('Your next edition');
	});
});

describe('the back-page render receipt stamp', () => {
	const STAMP: EditionStampView = {
		status: 'match',
		complete: true,
		recipeRecorded: false,
		identityDigestPrefix: null,
		checks: [{ name: 'plan', state: 'pass' }],
		stages: [{ name: 'verify', state: 'pass' }],
		reasons: [
			{
				kind: 'replay',
				code: 'recipe_unrecorded',
				label: 'Recipe not recorded',
				params: null,
				known: true
			}
		],
		local: false
	};

	function withStamp(editionStamp: EditionStampView | null = STAMP): string {
		return render(EditionPage, {
			props: { slug: 'paper', edition: PAPER, previous: null, next: null, editions: [], hasMore: false, editionStamp }
		}).body;
	}

	it('renders the complete stamp on the About this edition back page without JavaScript', () => {
		const page = withStamp();
		const back = page.indexOf('id="page-Back-page"');
		const stamp = page.indexOf('data-stamp-status="match"');
		const colophon = page.indexOf('id="how-made"');
		expect(back).toBeGreaterThan(-1);
		expect(stamp).toBeGreaterThan(back);
		expect(colophon).toBeGreaterThan(stamp);
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Not recorded');
		expect(page).toContain('data-reason-code="recipe_unrecorded"');
		expect(page).not.toMatch(/<script/);
	});

	it('keeps the explicit unavailable fallback on the page when the side read failed', () => {
		const page = withStamp(unavailableEditionStamp());
		expect(page).toContain('data-stamp-status="unavailable"');
		expect(page).toContain('Stored pages unavailable');
		expect(page).toContain('data-reason-code="receipt_unavailable"');
		expect(page).toContain('Not checked');
		expect(page).not.toContain('Not recorded');
		expect(page).toContain('Riverbend Daily');
		for (const item of PAPER.items) expect(page).toContain(item.title ?? '');
	});

	it('omits the stamp when the caller has no stamp payload', () => {
		expect(withStamp(null)).not.toContain('data-stamp-status');
	});

	it('links quietly from the back page to the render-only replay lab and hides the link in print', () => {
		const page = withStamp();
		const back = page.indexOf('id="page-Back-page"');
		const stamp = page.indexOf('data-stamp-status="match"');
		const link = page.indexOf('href="/papers/paper/editions/42/replay"');
		expect(link).toBeGreaterThan(stamp);
		expect(link).toBeGreaterThan(back);
		expect(page).toContain('Replay lab');
		expect(page).not.toMatch(/href="[^"]*check=recipe/);
		expect(page).toMatch(/<a[^>]*href="\/papers\/paper\/editions\/42\/replay"[^>]*>/);
	});
});
