/**
 * The doors of a close page reach the product reader (TASK-DK0336).
 *
 * `briefs.py` states the stories an edition could not fit as rows on the close page, and the close
 * page has no regions - so `editionFromPlan` built no items for them and the product drew nothing,
 * while the slice surface drew the links. These tests pin the adapter's half: one door per brief,
 * the source's own words, a link that opens or a row that says it cannot, and the item still held.
 *
 * The fixture forces the hold: it is a hand-written plan with two briefs, so a pagination change
 * cannot remove the condition the test exists for (TASK-DK0336 falsifier 6).
 */
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from './fromPlan';
import { placedPages } from './page';

const DECK = 'Will the approach that beat Meta in New Mexico work against ChatGPT?';

/** A close page carrying two briefs: one with a deck and a URL, one with neither. */
function forcedHeldPlan(): Plan {
	return {
		schema: 1,
		title: 'The Daily Tea',
		geometry: {
			page_w: 793.7,
			page_h: 1122.52,
			content_w: 657.64,
			content_h: 880.96,
			line_px: 27,
			font_px: 18
		},
		pages: [
			{
				number: 1,
				role: 'front',
				item: 'item-00',
				grid: { columns: 1, column_w: 465, gutter: 0, measure_w: 465, characters: 62 },
				regions: [
					{
						role: 'lead',
						blocks: {
							title: 'The front page story',
							source: 'The Harbour Gazette',
							body: [{ kind: 'paragraph', text: 'A paragraph of the lead.', block: 0 }]
						}
					}
				]
			},
			{
				number: 2,
				role: 'close',
				item: 'item-00',
				grid: { columns: 1, column_w: 465, gutter: 0, measure_w: 465, characters: 62 },
				regions: [],
				held: [
					{ item: 'item-12', title: 'The states come for OpenAI', reason: { kind: 'held', code: 'held.needs-block', params: { pages: 11, budget: 16 } } },
					{ item: 'item-30', title: 'A story with no link', reason: { kind: 'held', code: 'held.needs-block', params: { pages: 12, budget: 16 } } }
				],
				briefs: [
					{ item: 'item-12', title: 'The states come for OpenAI', summary: DECK, summary_absent: false, url: 'https://www.platformer.news/openai-states-lawsuit-liability/', source: 'Platformer' },
					{ item: 'item-30', title: 'A story with no link', summary: null, summary_absent: true, url: null, source: 'Doomberg' }
				]
			}
		]
	} as unknown as Plan;
}

describe('a close page states its doors', () => {
	it('draws one door per brief, on the close page, and only there', () => {
		const edition = editionFromPlan(forcedHeldPlan()).edition;
		const doors = edition.items.filter((item) => item.placement?.role === 'door');
		expect(doors).toHaveLength(2);
		const close = placedPages(edition).find((page) => page.items.some((row) => row.placement?.role === 'door'));
		expect(close?.key).toBe('A2');
		// The front page has no door: a door belongs to the page that states it.
		const front = placedPages(edition).find((page) => page.key === 'A1');
		expect(front?.items.some((row) => row.placement?.role === 'door')).toBe(false);
	});

	it('takes the title and the summary from the source, and the link from the item', () => {
		const edition = editionFromPlan(forcedHeldPlan()).edition;
		const door = edition.items.find((item) => item.placement?.role === 'door' && item.url);
		expect(door?.title).toBe('The states come for OpenAI');
		expect(door?.summary).toBe(DECK);
		expect(door?.url).toBe('https://www.platformer.news/openai-states-lawsuit-liability/');
	});

	it('states an absent summary and an absent link instead of inventing either', () => {
		const edition = editionFromPlan(forcedHeldPlan()).edition;
		const bare = edition.items.find((item) => item.placement?.role === 'door' && !item.url);
		expect(bare?.title).toBe('A story with no link');
		expect(bare?.summary).toBeUndefined();
		expect(bare?.url).toBeNull();
	});

	it('reopens the doors from a stored plan alone, with no setting to produce them', () => {
		// An archive replays a plan as JSON: nothing but the plan is read, so a door that is in the
		// plan is in the reopened edition. The same plan twice is the same doors, in the same order.
		const stored = JSON.parse(JSON.stringify(forcedHeldPlan())) as Plan;
		const first = editionFromPlan(stored).edition.items.filter((i) => i.placement?.role === 'door');
		const again = editionFromPlan(JSON.parse(JSON.stringify(stored)) as Plan).edition.items.filter(
			(i) => i.placement?.role === 'door'
		);
		expect(again.map((i) => [i.title, i.url, i.summary])).toEqual(
			first.map((i) => [i.title, i.url, i.summary])
		);
	});

	it('does not count a door as a printed story', () => {
		// The plan's held rows are untouched: the adapter reads `briefs`, never rewrites `held`.
		const plan = forcedHeldPlan();
		editionFromPlan(plan);
		expect(plan.pages[1].held).toHaveLength(2);
		expect(plan.pages[1].held?.every((row) => row.reason.code === 'held.needs-block')).toBe(true);
	});
});
