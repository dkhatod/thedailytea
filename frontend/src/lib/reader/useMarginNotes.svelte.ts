/**
 * Where a comment card sits beside the passage it belongs to.
 *
 * Measurement lives here and placement lives in `layoutMargin`: each card wants
 * its anchor's offset, and cards that would collide are pushed down. The reader
 * asks this to place a list of cards beside a list of anchors; it does not know
 * what a mark is, and it never queries the text on its own.
 *
 * Nothing is rendered from this and nothing here reads a route or a store. The
 * one decision it owns is the width below which the margin cannot hold a card
 * without crowding the text, so the comments follow the article instead.
 */
import { tick } from 'svelte';
import { layoutMargin } from './marginLayout';

/** A wide window keeps the reading column centred and puts comments in the
 *  margin beside it, so the text never moves when a comment appears. */
const GUTTER_MIN_WIDTH = 1332;

/** How much room a card wants before the next one, in pixels. */
const CARD_GAP = 12;

/** How far above the first card the "Comments" heading sits. */
const HEADING_INSET = 24;

export interface MarginNote {
	/** The card's own `data-inline-card` value, so its height can be measured. */
	id: string;
	/** The element in the text the card belongs beside; null when it is gone. */
	anchor: Element | null;
	/** The height to reserve before the card has been drawn once. */
	fallbackHeight: number;
}

export interface MarginPlacement {
	/** Room for a gutter of cards beside the text. */
	readonly wide: boolean;
	/** Card id to its top offset inside the reading wrap. */
	readonly tops: Record<string, number>;
	/** The heading's top offset, above the highest card. */
	readonly headingTop: number;
	/** Measure and place now. */
	place: () => void;
}

export function useMarginNotes(opts: {
	/** The column the cards are measured against. */
	wrap: () => HTMLElement | undefined;
	/** What to place, in the order it should read. */
	notes: () => MarginNote[];
	/**
	 * The things that move the text without changing a note: a new headline, an
	 * edited card, a card that appeared or went. Reading them re-places.
	 */
	replaceWhen: () => unknown;
}): MarginPlacement {
	let wide = $state(true);
	let tops = $state<Record<string, number>>({});
	let headingTop = $state(0);

	function place(): void {
		const wrap = opts.wrap();
		if (!wrap) return;
		const origin = wrap.getBoundingClientRect().top;
		const anchors = opts.notes().map((note) => {
			const card = wrap.querySelector<HTMLElement>(`[data-inline-card="${note.id}"]`);
			return {
				id: note.id,
				top: note.anchor
					? Math.max(0, note.anchor.getBoundingClientRect().top - origin) + (wrap.scrollTop || 0)
					: 0,
				height: card?.offsetHeight ?? note.fallbackHeight
			};
		});
		const { placed } = layoutMargin(anchors, CARD_GAP);
		tops = Object.fromEntries(placed.map((card) => [card.id, card.top]));
		// The heading belongs above the first card, not above the page.
		headingTop = placed.length ? Math.max(0, Math.min(...placed.map((card) => card.top)) - HEADING_INSET) : 0;
	}

	$effect(() => {
		wide = window.innerWidth >= GUTTER_MIN_WIDTH;
		const onResize = () => {
			wide = window.innerWidth >= GUTTER_MIN_WIDTH;
			void tick().then(place);
		};
		window.addEventListener('resize', onResize);
		return () => window.removeEventListener('resize', onResize);
	});

	$effect(() => {
		// Re-place when the article, its comments or the composer change.
		void opts.replaceWhen();
		void wide;
		void tick().then(() => {
			place();
			// Images and webfonts move the text after first paint.
			requestAnimationFrame(place);
		});
	});

	return {
		get wide() {
			return wide;
		},
		get tops() {
			return tops;
		},
		get headingTop() {
			return headingTop;
		},
		place
	};
}
