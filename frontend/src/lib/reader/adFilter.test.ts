/**
 * The reader hides ad and CTA blocks that survived ingest (TASK-DK0042).
 *
 * Precision first: a legitimate paragraph that talks about sponsors,
 * subscriptions or Instagram must stay. The corpus below is built from real
 * stored bodies of this edition's sources, plus the false-positive guard set.
 * Block indexes are the stored body indexes: the filter never renumbers.
 */
import { describe, expect, it } from 'vitest';
import type { BodyBlock } from '../layout/types';
import { adBlockIndexes } from './adFilter';

const p = (text: string): BodyBlock => ({ kind: 'paragraph', text });

/** A body of real story text, with ad/CTA blocks woven in at real positions. */
function storyWithAds(): BodyBlock[] {
	const story = [
		'Velvet Noise is a weekly newsletter about the quiet parts of technology.',
		'The issue opens with a long walk through a server room that has been decommissioned.',
		'The machines still hum, and the hum is the point: infrastructure outlives its purpose.',
		'A MESSAGE FROM OUR SPONSOR',
		'The sponsor offers a mechanical keyboard with a satisfying thock.',
		'Back to the walk: the racks are labeled in a handwriting nobody remembers.',
		'The newsletter closes with a list of five sounds every engineer should hear once.',
		'Each sound is linked, and each link is a small essay of its own.',
		'The subscription economy reshapes how we watch television.',
		'Sponsored content must be clearly labeled, the regulators said on Tuesday.',
		'He followed his favorite artists on Instagram all night long, collecting every story.',
		'If you enjoyed the concert, the organizer said, the encore was the best part.',
		'The festival runs through Sunday, with tickets available at the box office.',
		'Velvet Noise is made possible by paid subscribers, which keeps the writing free. Subscribe, free or paid, to receive new essays in your inbox.',
		'Other ways to support are just as meaningful: subscribing or pledging to my Substack, leaving a comment, or sharing this with someone you think would enjoy it. If this piece spoke to you, I\'d love if you subscribed, commented, or passed it along, each small signal helps others find their way into the noise.',
		'For more good posts every day, follow Casey\'s Instagram stories.',
		'The show launches next week — but it already hit No. 1 on the Apple tech podcasts chart! Are you signed up for the new episode feed yet?',
		'YouTube | Apple | Spotify | RSS',
		'Following',
		'Subscribe to The Ankler',
		'Like & Subscribe',
		'Subscribe now',
		'Sponsor a Newsletter',
		'If you enjoyed this, here are more of my essays related to writing:',
		'Please share your thoughts in the comments below and tell me what to write about next.'
	];
	return story.map(p);
}

describe('adBlockIndexes', () => {
	const body = storyWithAds();
	const hidden = adBlockIndexes(body);

	it('hides the real ad and CTA blocks from stored bodies', () => {
		expect(hidden.has(3)).toBe(true); // A MESSAGE FROM OUR SPONSOR (mid-body)
		expect(hidden.has(13)).toBe(true); // made possible by paid subscribers…
		expect(hidden.has(14)).toBe(true); // other ways to support… passed it along…
		expect(hidden.has(15)).toBe(true); // for more good posts… follow Instagram
		expect(hidden.has(16)).toBe(true); // podcast chart / signed up plug
		expect(hidden.has(17)).toBe(true); // YouTube | Apple | Spotify | RSS
		expect(hidden.has(18)).toBe(true); // "Following" label heading
		expect(hidden.has(19)).toBe(true); // Subscribe to The Ankler
		expect(hidden.has(20)).toBe(true); // Like & Subscribe
		expect(hidden.has(21)).toBe(true); // Subscribe now
		expect(hidden.has(22)).toBe(true); // Sponsor a Newsletter
		expect(hidden.has(23)).toBe(true); // if you enjoyed this, more of my essays
	});

	it('keeps legitimate story text that talks about the same words', () => {
		for (const index of [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 24]) {
			expect(hidden.has(index)).toBe(false);
		}
	});

	it('never hides the body of an article with no ads at all', () => {
		const clean: BodyBlock[] = [
			p('The river ran high after the storms, and the boats stayed in.'),
			p('Fishermen told their stories at the dock until the light went.'),
			p('By morning the water had dropped, and the nets were mended.')
		];
		expect([...adBlockIndexes(clean)]).toEqual([]);
	});

	it('hides an image whose alt says it is an ad, keeps real photos', () => {
		const blocks: BodyBlock[] = [
			p('The launch went well, the crew said.'),
			{ kind: 'image', url: 'https://x.test/ad.png', alt: 'Sponsored by Acme Widgets' },
			p('The crowd cheered from the banks.'),
			{ kind: 'image', url: 'https://x.test/river.png', alt: 'A river at dusk' }
		];
		const hidden = adBlockIndexes(blocks);
		expect(hidden.has(1)).toBe(true);
		expect(hidden.has(3)).toBe(false);
	});

	it('hides the banner strips that are not pictures, keeps real photographs', () => {
		// The stored bodies of this edition's sources carry ad mocks and section
		// dividers as images: `Plaid-Mock--1100x100---21-.png`, `..._1503x65.png`,
		// `floating_linebreak_600px-1.png`. A strip is not a photograph.
		const blocks: BodyBlock[] = [
			p('The story opens with a walk through the server room.'),
			{ kind: 'image', url: 'https://x.test/Plaid-Mock--1100x100---21-.png', alt: 'The states come for OpenAI' },
			{ kind: 'image', url: 'https://x.test/2F1d4aad9d-b03f-4ee2-8218-fa87cd971ab8_1503x65.png' },
			{ kind: 'image', url: 'https://x.test/floating_linebreak_600px-1.png', alt: 'A divider' },
			{ kind: 'image', url: 'https://x.test/969c1e39-4535-45ad-a528-f0e6b3a793c6_1500x1987.png' },
			{ kind: 'image', url: 'https://x.test/river.png', alt: 'A river at dusk' }
		];
		const hidden = adBlockIndexes(blocks);
		expect(hidden.has(1)).toBe(true); // 1100x100 mock ad
		expect(hidden.has(2)).toBe(true); // 1503x65 divider
		expect(hidden.has(3)).toBe(true); // a divider that states only its name
		expect(hidden.has(4)).toBe(false); // a real picture, 1500x1987
		expect(hidden.has(5)).toBe(false); // a real picture, no stated size
	});

	it('takes the stated picture size over the size in its name', () => {
		const blocks: BodyBlock[] = [
			p('A paragraph of the story.'),
			{ kind: 'image', url: 'https://x.test/1503x65.png', width: 1200, height: 800, alt: 'A river' },
			{ kind: 'image', url: 'https://x.test/banner.png', width: 1100, height: 100, alt: 'A river' }
		];
		const hidden = adBlockIndexes(blocks);
		expect(hidden.has(1)).toBe(false);
		expect(hidden.has(2)).toBe(true);
	});

	it('treats the tail as the last 40% of the body', () => {
		// The same CTA in the middle of a long body is not hidden: precision
		// first, because a mid-article paragraph may quote or discuss one.
		const filler = Array.from({ length: 30 }, (_, i) =>
			p(`A long, ordinary paragraph number ${i} about the harbor and its lanterns.`)
		);
		const mid = [...filler.slice(0, 5), p('Subscribe to our sister newsletter for more.'), ...filler.slice(5)];
		expect(adBlockIndexes(mid).size).toBe(0);
		const tail = [...filler.slice(0, 29), p('Subscribe to our sister newsletter for more.')];
		expect(adBlockIndexes(tail).size).toBe(1);
	});
});
