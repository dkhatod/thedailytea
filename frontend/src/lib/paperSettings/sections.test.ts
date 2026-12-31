import { describe, expect, it } from 'vitest';
import {
	draftConfig,
	moveSectionAmongSiblings,
	newSectionId,
	reorderSectionAmongSiblings,
	placementTitle,
	reasonLine,
	receiptLines,
	routesFromConfig,
	sectionRowsFromConfig,
	type SectionsOut
} from './sections';
import type { SectionRow } from './types';

const constraints = {
	allowed_capabilities: null,
	required_capabilities: [],
	forbidden: [],
	assignments: [],
	featured_source: null,
	optional: [],
	palette_from: null,
	obligations: [],
	require: []
};

const out: SectionsOut = {
	rooms: ['less', 'usual', 'more'],
	sections: [
		{
			id: 'news', name: 'News', parent: null, position: 0, hidden: false, room: 'usual',
			origin: 'style', intent: { emphasis: 'image_first' }, mode: 'derived',
			constraints, priority: 0, cap: null, fallback: false
		},
		{
			id: 'pulp', name: 'Pulp', parent: 'news', position: 4, hidden: true, room: 'more',
			origin: 'custom', intent: { emphasis: 'image_first' }, mode: 'derived',
			constraints: { ...constraints, allowed_capabilities: ['body'] }, priority: 2, cap: 3, fallback: false
		}
	],
	routes: [
		{ source: 'alpha', source_id: 'id-alpha', section: 'pulp', relation: 'home' },
		{ source: 'beta', source_id: 'id-beta', section: 'news', relation: 'also' },
		{ source: 'beta', source_id: 'id-beta', section: 'pulp', relation: 'never' }
	],
	graph: { groups: [], relations: [] }
};

describe('sectionRowsFromConfig', () => {
	it('maps wire sections to rows, marking paper-owned sections as the reader’s own', () => {
		const rows = sectionRowsFromConfig(out);
		expect(rows.map((row) => [row.id, row.isReader, row.origin])).toEqual([
			['news', false, 'style'],
			['pulp', true, 'custom']
		]);
		expect(rows[1]).toMatchObject({ parent: 'news', position: 4, hidden: true, room: 'more', priority: 2, cap: 3 });
		expect(rows[1]?.constraints).toEqual(out.sections[1]?.constraints);
	});
});

describe('routesFromConfig', () => {
	it('drops the presentation source_id from the wire routes', () => {
		expect(routesFromConfig(out.routes)).toEqual([
			{ source: 'alpha', section: 'pulp', relation: 'home' },
			{ source: 'beta', section: 'news', relation: 'also' },
			{ source: 'beta', section: 'pulp', relation: 'never' }
		]);
	});
});

describe('draftConfig', () => {
	const rows: SectionRow[] = sectionRowsFromConfig(out);

	it('writes the whole configuration in one payload, stripping wire-only fields', () => {
		const config = draftConfig(
			rows,
			[{ source: 'beta', section: 'news', relation: 'also' }],
			out.graph,
			[
				{ alias: 'alpha', inPaper: true, desk: 'pulp' },
				{ alias: 'beta', inPaper: true, desk: 'news' },
				{ alias: 'gamma', inPaper: true, desk: null }
			]
		);
		expect(config.sections[0]).not.toHaveProperty('origin');
		expect(config.sections.map((one) => one.id)).toEqual(['news', 'pulp']);
		expect(config.sections[1]?.constraints?.allowed_capabilities).toEqual(['body']);
		expect(config.graph).toEqual({ groups: [], relations: [] });
	});

	it('takes each source’s home from its desk and keeps also/never routes for live sections', () => {
		const config = draftConfig(
			rows,
			[
				{ source: 'beta', section: 'pulp', relation: 'also' },
				{ source: 'beta', section: 'gone', relation: 'never' },
				{ source: 'ghost', section: 'news', relation: 'also' },
				{ source: 'alpha', section: 'pulp', relation: 'also' }
			],
			out.graph,
			[
				{ alias: 'alpha', inPaper: true, desk: 'pulp' },
				{ alias: 'beta', inPaper: true, desk: 'news' }
			]
		);
		expect(config.routes).toEqual([
			{ source: 'alpha', section: 'pulp', relation: 'home' },
			{ source: 'beta', section: 'news', relation: 'home' },
			{ source: 'beta', section: 'pulp', relation: 'also' }
		]);
	});

	it('drops routes whose section was deleted', () => {
		const kept = rows.filter((row) => row.id !== 'pulp');
		const config = draftConfig(kept, [{ source: 'beta', section: 'pulp', relation: 'never' }], out.graph, [
			{ alias: 'alpha', inPaper: true, desk: 'pulp' }
		]);
		expect(config.sections.map((one) => one.id)).toEqual(['news']);
		expect(config.routes).toEqual([]);
	});

	it('gives a reader-created sub-section a safe custom id that does not collide', () => {
		expect(newSectionId('Blockbusters', ['news', 'pulp'])).toBe('blockbusters');
		expect(newSectionId('Blockbusters', ['news', 'blockbusters'])).toBe('blockbusters-2');
		expect(newSectionId('Reader desk', [])).toBe('reader-desk');
		expect(newSectionId('Topic: Local!', [])).toBe('sec-topic-local');
		expect(newSectionId('123', [])).toBe('sec-123');
	});
});

describe('receiptLines', () => {
	const names = { news: 'News', pulp: 'Pulp' };

	it('names every changed section, route and unfiled source', () => {
		expect(
			receiptLines(
				{
					changes: [
						{ code: 'section_created', section: 'pulp', source: null, relation: null },
						{ code: 'section_updated', section: 'news', source: null, relation: null },
						{ code: 'section_deleted', section: 'zines', source: null, relation: null },
						{ code: 'route_added', section: 'pulp', source: 'alpha', relation: 'home' },
						{ code: 'route_removed', section: 'news', source: 'beta', relation: 'also' },
						{ code: 'graph_updated', section: null, source: null, relation: null }
					],
					dropped_routes: [],
					unfiled_sources: [
						{ source: 'alpha', from_section: 'zines', code: 'section_deleted' },
						{ source: 'beta', from_section: 'pulp', code: 'section_hidden' }
					],
					unfiled: []
				},
				names
			)
		).toEqual([
			'Pulp added',
			'News updated',
			'zines removed',
			'alpha home in Pulp',
			'beta also in News removed',
			'Section links updated',
			'alpha moved to Unfiled (section removed)',
			'beta moved to Unfiled (section hidden)'
		]);
	});

	it('says nothing when nothing changed', () => {
		expect(receiptLines({ changes: [], dropped_routes: [], unfiled_sources: [], unfiled: [] }, names)).toEqual([]);
	});
});

describe('reasonLine', () => {
	const names = { news: 'News', pulp: 'Pulp' };

	it('turns the routing codes into plain why lines', () => {
		expect(reasonLine({ kind: 'desk', code: 'routing.source_home', params: { source: 'alpha', section: 'pulp' } }))
			.toBe('alpha is at home here');
		expect(reasonLine({ kind: 'desk', code: 'routing.source_also', params: { source: 'beta', section: 'news' } }))
			.toBe('beta also files here');
		expect(reasonLine({ kind: 'desk', code: 'routing.source_never', params: { source: 'beta', section: 'pulp' } }))
			.toBe('beta never files here');
		expect(reasonLine({ kind: 'desk', code: 'routing.section_eligible', params: { source: 'beta', section: 'news' } }))
			.toBe('beta is eligible for this section');
		expect(reasonLine({ kind: 'desk', code: 'routing.cap_full', params: { section: 'pulp', cap: 2 } }))
			.toBe('full at its cap of 2');
		expect(reasonLine({ kind: 'desk', code: 'routing.cap_full', params: { section: 'news', cap: 2, subsection: 'pulp' } }, names))
			.toBe('its parent section News is full at its cap of 2');
		expect(reasonLine({ kind: 'desk', code: 'routing.capability_accepted', params: { capability: 'body' } }))
			.toBe('accepts body material');
		expect(reasonLine({ kind: 'desk', code: 'routing.capability_any', params: {} })).toBe('takes any material');
		expect(reasonLine({ kind: 'desk', code: 'routing.section_hidden', params: {} })).toBe('hidden section');
		expect(reasonLine({ kind: 'desk', code: 'routing.parent_hidden', params: { parent: 'news' } }, names))
			.toBe('its parent News is hidden');
		expect(reasonLine({ kind: 'desk', code: 'routing.home_hidden_fallback', params: { source: 'velvet', section: 'long_reads', fallback: 'more' } }, { ...names, long_reads: 'Long reads', more: 'More' }))
			.toBe('velvet’s home Long reads is hidden; More takes it');
		expect(reasonLine({ kind: 'desk', code: 'routing.unfiled', params: {} })).toBe('no section claims it');
		expect(reasonLine({ kind: 'desk', code: 'routing.assigned', params: { section: 'pulp', priority: 2 } }, names))
			.toBe('placed in Pulp (priority 2)');
		expect(reasonLine({ kind: 'desk', code: 'routing.material_undeclared', params: { plugin: 'rss', kind: 'article' } }))
			.toBe('rss declares no capabilities for article');
		expect(reasonLine({ kind: 'desk', code: 'routing.no_sources', params: {} })).toBe('no followed sources to route yet');
		expect(reasonLine({ kind: 'desk', code: 'routing.section_filled', params: { filled: 2, cap: 5 } }))
			.toBe('2 placed, cap 5');
	});
});

describe('moveSectionAmongSiblings', () => {
	const row = (id: string, name: string, parent: string | null, position: number | null): SectionRow => ({
		id, name, parent, position, room: 'usual', hidden: false
	});
	const rows = [
		row('news', 'News', null, 0),
		row('science', 'Science', 'news', 0),
		row('world', 'World', null, 2),
		row('culture', 'Culture', 'news', 1)
	];

	it('moves a top-level section past its sibling and keeps the tree order', () => {
		const next = moveSectionAmongSiblings(rows, 'world', -1);
		expect(next?.map((one) => one.id)).toEqual(['world', 'news', 'science', 'culture']);
		expect(next?.map((one) => [one.id, one.position])).toEqual([
			['world', 0],
			['news', 2],
			['science', 0],
			['culture', 1]
		]);
		expect(rows.map((one) => one.id)).toEqual(['news', 'science', 'world', 'culture']);
	});

	it('moves a subsection only among its own siblings', () => {
		const next = moveSectionAmongSiblings(rows, 'culture', -1);
		expect(next?.map((one) => one.id)).toEqual(['news', 'culture', 'science', 'world']);
		expect(next?.filter((one) => one.parent === null).map((one) => one.id)).toEqual(['news', 'world']);
	});

	it('refuses a move past either edge or for an unknown section', () => {
		expect(moveSectionAmongSiblings(rows, 'news', -1)).toBeNull();
		expect(moveSectionAmongSiblings(rows, 'world', 1)).toBeNull();
		expect(moveSectionAmongSiblings(rows, 'science', -1)).toBeNull();
		expect(moveSectionAmongSiblings(rows, 'missing', 1)).toBeNull();
	});

	it('gives siblings distinct positions when the stored positions collide', () => {
		const collided = [
			row('news', 'News', null, 0),
			row('world', 'World', null, 0),
			row('culture', 'Culture', null, 0)
		];
		const next = moveSectionAmongSiblings(collided, 'world', -1);
		expect(next?.map((one) => [one.id, one.position])).toEqual([
			['world', 0],
			['news', 1],
			['culture', 2]
		]);
	});
});

describe('reorderSectionAmongSiblings', () => {
	const row = (id: string, name: string, parent: string | null, position: number | null): SectionRow => ({
		id, name, parent, position, room: 'usual', hidden: false
	});
	const rows = [
		row('news', 'News', null, 0),
		row('science', 'Science', 'news', 0),
		row('culture', 'Culture', 'news', 1),
		row('world', 'World', null, 2),
		row('local', 'Local', null, 4)
	];

	it('moves a top-level section to an arbitrary sibling position and carries its children', () => {
		const next = reorderSectionAmongSiblings(rows, 'local', 0);
		expect(next?.map((one) => one.id)).toEqual(['local', 'news', 'science', 'culture', 'world']);
		expect(next?.find((one) => one.id === 'local')?.position).toBe(0);
		expect(next?.find((one) => one.id === 'news')?.position).toBe(2);
		expect(next?.find((one) => one.id === 'world')?.position).toBe(4);
	});

	it('moves a subsection among its own siblings only', () => {
		const next = reorderSectionAmongSiblings(rows, 'culture', 0);
		expect(next?.filter((one) => one.parent === 'news').map((one) => one.id)).toEqual(['culture', 'science']);
		expect(next?.filter((one) => one.parent === null).map((one) => one.id)).toEqual(['news', 'world', 'local']);
	});

	it('refuses the same index or an unknown section and clamps out-of-range targets', () => {
		expect(reorderSectionAmongSiblings(rows, 'news', 0)).toBeNull();
		expect(reorderSectionAmongSiblings(rows, 'missing', 1)).toBeNull();
		expect(
			reorderSectionAmongSiblings(rows, 'news', 99)?.filter((one) => one.parent === null).map((one) => one.id)
		).toEqual(['world', 'local', 'news']);
		expect(
			reorderSectionAmongSiblings(rows, 'local', -5)?.filter((one) => one.parent === null).map((one) => one.id)
		).toEqual(['local', 'news', 'world']);
	});

	it('normalizes colliding or missing stored positions into distinct sibling positions', () => {
		const collided = [
			row('a', 'A', null, 0),
			row('b', 'B', null, 0),
			row('c', 'C', null, null)
		];
		const next = reorderSectionAmongSiblings(collided, 'c', 0);
		expect(next?.map((one) => [one.id, one.position])).toEqual([
			['c', 0],
			['a', 1],
			['b', 2]
		]);
	});
});

describe('placementTitle', () => {
	it('falls back to the source alias when the material has no title', () => {
		expect(
			placementTitle({
				offer: 'o1', source: 'alpha', kind: 'article', capabilities: [],
				title: 'Harbour one', reasons: []
			})
		).toBe('Harbour one');
		expect(
			placementTitle({
				offer: 'o2', source: 'beta', kind: 'article', capabilities: [],
				title: null, reasons: []
			})
		).toBe('beta');
	});
});
