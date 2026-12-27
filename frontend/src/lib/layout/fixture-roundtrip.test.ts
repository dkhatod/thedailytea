import { describe, expect, it } from 'vitest';
import { CURATED_DETAIL, FIXTURE_DETAILS } from '../../../tests/fake-api.mjs';
import { FIXTURES, PLACED_PLAN } from '../server/fixtures';
import { toEdition } from './adapt';
import { frameForWidth, frameSelectionFrom } from './frames';
import type { Edition, ItemDisplay } from './types';

/**
 * `tests/fake-api.mjs` restates `adapt.ts` in reverse by hand (`fixtureItem` / `fixtureDetail`
 * convert the `FIXTURES` editions into DTOs). A field added to one side and forgotten on the
 * other makes every browser spec pass on a value the API path never sends — the gap that
 * dropped `display.label`, `brief.compact` and `presented_as` until the demo removal exposed it.
 *
 * `asCarried` is the fixture Edition projected onto the fields the generated
 * `components["schemas"]["EditionDetailResponse"]` plus the adapter's legacy `unknown`
 * field reads can carry, with the adapter's own normalizations (default
 * `openAt: 'reader'`, `sketch: false`, `image.alt` falling back to the title, a `plate: true`
 * default left off, optional facets sent as null dropped). The fixture-only fields the DTO has
 * no slot for — `Item.platform`, `pullQuote`, `durationMinutes`, an image without `url` or with
 * a `caption`, `display.facets`, layout section source fields, `geometry.marginMm` and
 * `contract.figure` — are listed in `FOLLOWUPS.md` (stand-in mirror gaps), not asserted here.
 */
function asCarried(edition: Edition): unknown {
	const display = (one: ItemDisplay): ItemDisplay => {
		const copy: Record<string, unknown> = { ...one };
		delete copy.facets;
		if (copy.plate !== false) delete copy.plate;
		return copy as ItemDisplay;
	};
	const facets = (one: Record<string, unknown> | undefined) =>
		one
			? Object.fromEntries(
					Object.entries(one).filter(([, value]) => value !== null && value !== undefined)
				)
			: undefined;
	return {
		...edition,
		layout: {
			schema: edition.layout.schema,
			name: edition.layout.name,
			sections: edition.layout.sections.map((one) => ({
				key: one.key,
				title: one.title,
				span: one.span,
				style: one.style,
				...(one.empty !== undefined ? { empty: one.empty } : {}),
				...(one.blocks
					? { blocks: one.blocks.map((block) => ({ key: block.key, style: block.style })) }
					: {})
			}))
		},
		geometry: edition.geometry
			? {
					page: edition.geometry.page,
					columns: edition.geometry.columns,
					gutterPx: edition.geometry.gutterPx,
					widthPx: edition.geometry.widthPx,
					heightPx: edition.geometry.heightPx,
					contentWidthPx: edition.geometry.contentWidthPx,
					contentHeightPx: edition.geometry.contentHeightPx,
					...(edition.geometry.contract
						? {
								contract: {
									mastheadRows: edition.geometry.contract.mastheadRows,
									sectionBandRows: edition.geometry.contract.sectionBandRows,
									sharedLabelRows: edition.geometry.contract.sharedLabelRows,
									panelHeaderRows: edition.geometry.contract.panelHeaderRows,
									panelFooterRows: edition.geometry.contract.panelFooterRows,
									entryMax: edition.geometry.contract.entryMax,
									typePx: edition.geometry.contract.typePx,
									typeLadder: edition.geometry.contract.typeLadder,
									textColumnsMinSpan: edition.geometry.contract.textColumnsMinSpan,
									plateAspect: edition.geometry.contract.plateAspect,
									brief: edition.geometry.contract.brief
								}
							}
						: {})
				}
			: undefined,
		items: edition.items.map((item) => {
			const carried: Record<string, unknown> = {
				...item,
				openAt: item.openAt ?? 'reader',
				sketch: item.sketch === true
			};
			delete carried.platform;
			delete carried.pullQuote;
			delete carried.durationMinutes;
			if (item.image?.url) {
				carried.image = {
					url: item.image.url,
					alt: item.image.alt ?? item.title ?? 'Photograph'
				};
			} else {
				delete carried.image;
			}
			if (item.display) carried.display = display(item.display);
			if (item.facets) {
				carried.facets = facets(item.facets as unknown as Record<string, unknown>);
			}
			if (item.placement) {
				carried.placement = {
					...item.placement,
					sectionKey: item.placement.sectionKey ?? item.sectionKey
				};
			}
			return carried;
		})
	};
}

describe('the stand-in API fixture mirror (fake-api.mjs <-> adapt.ts)', () => {
	const slugs = Object.keys(FIXTURES);

	it('serves a detail for every fixture slug the specs open', () => {
		expect(slugs).toEqual(['placed']);
		expect(Object.keys(FIXTURE_DETAILS).sort()).toEqual([...slugs].sort());
	});

	it.each(slugs)('round-trips %s through fixtureDetail -> toEdition', (slug) => {
		const edition = FIXTURES[slug];
		const detail = FIXTURE_DETAILS[slug];
		expect(detail.id).toBe(`fixture-${slug}`);
		expect(
			toEdition(detail as unknown as Parameters<typeof toEdition>[0], {
				paperName: edition.paperName,
				timezone: edition.timezone
			})
		).toEqual(asCarried(edition));
	});

	it('serves a page plan whose titles name real fixture items', () => {
		expect(PLACED_PLAN.edition_id).toBe(FIXTURE_DETAILS.placed.id);
		expect(PLACED_PLAN.pages.length).toBe(FIXTURES.placed.pageCount);
		const ids = new Set(FIXTURES.placed.items.map((item) => item.itemId).filter((id): id is string => !!id));
		const titled = PLACED_PLAN.pages.flatMap((page) => page.primitives).map((one) => one.item_id).filter((id): id is string => !!id);
		expect(titled.length).toBeGreaterThan(0);
		expect(titled.every((id) => ids.has(id))).toBe(true);
	});

	it('declares the single A4 frame the placed plan serves', () => {
		expect(FIXTURES.placed.frames).toEqual([{ frameId: 'a4', minWidthPx: 0 }]);
		const selection = frameSelectionFrom(FIXTURE_DETAILS.placed.frozen_layout);
		expect(selection).toEqual([{ frameId: 'a4', minWidthPx: 0 }]);
		expect(frameForWidth(selection, 390)?.frameId).toBe('a4');
		expect(PLACED_PLAN.frame_id).toBe('a4');
	});

	it('declares a valid frame selection on the curated stand-in edition', () => {
		const selection = frameSelectionFrom(CURATED_DETAIL.frozen_layout);
		expect(selection).not.toBeNull();
		expect(frameForWidth(selection, 1440)?.frameId).toBe('a4');
		expect(frameForWidth(selection, 390)?.frameId).toBe('phone');
	});
});
