import type { components } from '../api/generated/client';
import type { Room } from '../settingsV5/deskChoices';
import type { SectionRow, SourceRow } from './types';

type Schemas = components['schemas'];

export type SectionsOut = Schemas['SectionsOut'];
export type SectionOut = Schemas['SectionOut'];
export type SourceRoute = Schemas['SourceRoute'];
export type SectionGraph = Schemas['SectionGraph'];
export type PaperSectionConfig = Schemas['PaperSectionConfig'];
export type PaperSectionSpec = Schemas['PaperSectionSpec'];
export type SaveSectionsOut = Schemas['SaveSectionsOut'];
export type RoutingPreview = Schemas['RoutingPreview'];
export type RoutingReceipt = Schemas['RoutingReceipt'];
export type Reason = Schemas['Reason'];
export type Placement = Schemas['Placement'];
export type SectionForecast = Schemas['SectionForecast'];

export interface SavedSections {
	ok: boolean;
	sections?: SectionsOut;
	receipt?: RoutingReceipt;
}

export interface PreviewResult {
	ok: boolean;
	preview?: RoutingPreview;
	message?: string;
}

export const ROOMS: readonly Room[] = ['less', 'usual', 'more'];

const asRoom = (room: string): Room => (ROOMS.includes(room as Room) ? (room as Room) : 'usual');

const positionOf = (row: SectionRow, fallback: number): number => row.position ?? fallback;

export function orderSectionsForTree(sections: readonly SectionRow[]): SectionRow[] {
	const ids = new Set(sections.map((row) => row.id));
	const byPosition = (a: SectionRow, b: SectionRow): number =>
		positionOf(a, 0) - positionOf(b, 0) || a.id.localeCompare(b.id);
	const tops = sections
		.filter((row) => !row.parent || !ids.has(row.parent))
		.sort(byPosition);
	const children = new Map<string, SectionRow[]>();
	for (const row of sections) {
		if (!row.parent || !ids.has(row.parent)) continue;
		children.set(row.parent, [...(children.get(row.parent) ?? []), row]);
	}
	const ordered: SectionRow[] = [];
	for (const top of tops) {
		ordered.push(top);
		ordered.push(...(children.get(top.id) ?? []).sort(byPosition));
	}
	return ordered;
}

export function moveSectionAmongSiblings(
	sections: readonly SectionRow[],
	id: string,
	direction: -1 | 1
): SectionRow[] | null {
	const moving = sections.find((row) => row.id === id);
	if (!moving) return null;
	const siblings = sections.filter((row) => row.parent === moving.parent);
	const at = siblings.findIndex((row) => row.id === id);
	const target = at + direction;
	if (at < 0 || target < 0 || target >= siblings.length) return null;
	const other = siblings[target]!;
	const movingPosition = positionOf(moving, at);
	const otherPosition = positionOf(other, target);
	const swapped = new Map<string, number>([
		[moving.id, otherPosition],
		[other.id, movingPosition]
	]);
	const probe = siblings.map((row) => swapped.get(row.id) ?? positionOf(row, 0));
	const collide = new Set(probe).size !== probe.length;
	if (collide) {
		const order = siblings.map((row) => row.id);
		[order[at], order[target]] = [order[target]!, order[at]!];
		order.forEach((sectionId, index) => swapped.set(sectionId, index));
	}
	const next = sections.map((row) => {
		const position = swapped.get(row.id);
		return position === undefined ? row : { ...row, position };
	});
	return orderSectionsForTree(next);
}

export function reorderSectionAmongSiblings(
	sections: readonly SectionRow[],
	id: string,
	targetIndex: number
): SectionRow[] | null {
	const moving = sections.find((row) => row.id === id);
	if (!moving) return null;
	const siblings = orderSectionsForTree(sections).filter((row) => row.parent === moving.parent);
	const from = siblings.findIndex((row) => row.id === id);
	if (from < 0) return null;
	const clamped = Math.max(0, Math.min(siblings.length - 1, Math.trunc(targetIndex)));
	if (!Number.isFinite(clamped) || clamped === from) return null;
	const rest = siblings.filter((row) => row.id !== id);
	const reordered = [...rest.slice(0, clamped), moving, ...rest.slice(clamped)];
	const stored = siblings.map((row, index) => positionOf(row, index)).sort((a, b) => a - b);
	const positions = new Set(stored).size === stored.length ? stored : reordered.map((_, index) => index);
	const assigned = new Map(reordered.map((row, index) => [row.id, positions[index]!]));
	const next = sections.map((row) => {
		const position = assigned.get(row.id);
		return position === undefined ? row : { ...row, position };
	});
	return orderSectionsForTree(next);
}

export function customSectionRow(parentId: string, name: string, existing: readonly SectionRow[]): SectionRow {
	const siblings = existing.filter((row) => row.parent === parentId);
	const position = siblings.reduce((max, row) => Math.max(max, row.position ?? 0), -1) + 1;
	return {
		id: newSectionId(name, existing.map((row) => row.id)),
		name, parent: parentId, room: 'usual', hidden: false, position,
		cloth: null, isReader: true, origin: 'custom', mode: 'derived',
		intent: { emphasis: 'image_first' },
		constraints: {
			allowed_capabilities: null, required_capabilities: [], forbidden: [], assignments: [],
			featured_source: null, optional: [], palette_from: null, obligations: [], require: []
		},
		priority: 0, cap: null, fallback: false
	};
}

export function savedDraftState(sources: readonly SourceRow[], config: SectionsOut) {
	const routes = routesFromConfig(config.routes);
	const homes = new Map(routes.filter((route) => route.relation === 'home').map((route) => [route.source, route.section]));
	return {
		sections: sectionRowsFromConfig(config),
		extraRoutes: routes.filter((route) => route.relation !== 'home'),
		graph: config.graph,
		sources: sources.map((source) => {
			if (!source.inPaper || !source.alias) return source;
			const home = homes.get(source.alias) ?? null;
			return home === source.desk ? source : { ...source, desk: home };
		})
	};
}

export function sectionRowsFromConfig(config: SectionsOut): SectionRow[] {
	return config.sections.map((row) => ({
		id: row.id,
		name: row.name,
		parent: row.parent ?? null,
		room: asRoom(row.room),
		hidden: row.hidden,
		position: row.position,
		cloth: null,
		isReader: row.origin === 'custom',
		origin: row.origin,
		intent: row.intent,
		mode: row.mode,
		constraints: row.constraints,
		priority: row.priority,
		cap: row.cap,
		fallback: row.fallback
	}));
}

export function routesFromConfig(routes: SectionsOut['routes']): SourceRoute[] {
	return routes.map((route) => ({
		source: route.source,
		section: route.section,
		relation: route.relation === 'home' || route.relation === 'never' ? route.relation : 'also'
	}));
}

export function newSectionId(name: string, taken: readonly string[]): string {
	let base = name.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '').replace(/-+/g, '-');
	if (!base) base = 'section';
	if (!/^[a-z]/.test(base)) base = `sec-${base}`;
	if (base.startsWith('reader_') || base.startsWith('topic-')) base = `sec-${base}`;
	base = base.slice(0, 40).replace(/-+$/g, '');
	const used = new Set(taken);
	if (!used.has(base)) return base;
	let n = 2;
	while (used.has(`${base}-${n}`)) n += 1;
	return `${base}-${n}`;
}

export function draftConfig(
	sections: readonly SectionRow[],
	extraRoutes: readonly SourceRoute[],
	graph: SectionGraph | undefined,
	sources: readonly { alias: string | null; inPaper: boolean; desk: string | null }[]
): PaperSectionConfig {
	const ids = new Set(sections.map((row) => row.id));
	const specs: PaperSectionSpec[] = sections.map((row) => ({
		id: row.id,
		name: row.name,
		parent: row.parent ?? null,
		position: row.position ?? 0,
		hidden: row.hidden,
		room: row.room,
		...(row.intent ? { intent: row.intent } : {}),
		mode: row.mode ?? 'derived',
		...(row.constraints ? { constraints: row.constraints } : {}),
		priority: row.priority ?? 0,
		cap: row.cap ?? null,
		fallback: row.fallback ?? false
	}));
	const routes: SourceRoute[] = [];
	const seen = new Set<string>();
	const homePairs = new Set<string>();
	const aliases = new Set<string>();
	for (const source of sources) {
		if (source.alias) aliases.add(source.alias);
		if (!source.inPaper || !source.alias || !source.desk || !ids.has(source.desk)) continue;
		const key = `${source.alias}:${source.desk}:home`;
		if (seen.has(key)) continue;
		seen.add(key);
		homePairs.add(`${source.alias}:${source.desk}`);
		routes.push({ source: source.alias, section: source.desk, relation: 'home' });
	}
	for (const route of extraRoutes) {
		if (route.relation === 'home' || !ids.has(route.section) || !aliases.has(route.source)) continue;
		if (homePairs.has(`${route.source}:${route.section}`)) continue;
		const key = `${route.source}:${route.section}:${route.relation}`;
		if (seen.has(key)) continue;
		seen.add(key);
		routes.push({ source: route.source, section: route.section, relation: route.relation });
	}
	return {
		sections: specs,
		routes,
		graph: graph ? { groups: graph.groups ?? [], relations: graph.relations ?? [] } : undefined
	};
}

const relationWord = (relation: string | null | undefined): string =>
	relation === 'home' ? 'home' : relation === 'also' ? 'also' : relation === 'never' ? 'never' : 'route';

const unfiledWord = (code: string): string =>
	code === 'section_deleted' ? 'section removed' : code === 'section_hidden' ? 'section hidden' : 'route removed';

export function receiptLines(
	receipt: RoutingReceipt | undefined,
	names: Readonly<Record<string, string>>
): string[] {
	if (!receipt) return [];
	const name = (id: string | null | undefined): string => (id ? (names[id] ?? id) : 'Section');
	const lines: string[] = [];
	for (const change of receipt.changes) {
		if (change.code === 'section_created') lines.push(`${name(change.section)} added`);
		else if (change.code === 'section_updated') lines.push(`${name(change.section)} updated`);
		else if (change.code === 'section_deleted') lines.push(`${name(change.section)} removed`);
		else if (change.code === 'route_added') {
			lines.push(`${change.source ?? ''} ${relationWord(change.relation)} in ${name(change.section)}`);
		} else if (change.code === 'route_removed') {
			lines.push(`${change.source ?? ''} ${relationWord(change.relation)} in ${name(change.section)} removed`);
		} else if (change.code === 'graph_updated') lines.push('Section links updated');
	}
	for (const source of receipt.unfiled_sources) {
		lines.push(`${source.source} moved to Unfiled (${unfiledWord(source.code)})`);
	}
	return lines;
}

const scalarText = (value: unknown): string =>
	value === null || value === undefined ? '' : typeof value === 'string' ? value : String(value);

export function reasonLine(reason: Reason, names: Readonly<Record<string, string>> = {}): string {
	const p = (reason.params ?? {}) as Record<string, unknown>;
	const s = (key: string): string => scalarText(p[key]);
	const name = (key: string): string => names[s(key)] ?? s(key);
	switch (reason.code) {
		case 'routing.source_home':
			return `${s('source')} is at home here`;
		case 'routing.source_also':
			return `${s('source')} also files here`;
		case 'routing.source_never':
			return `${s('source')} never files here`;
		case 'routing.section_eligible':
			return `${s('source')} is eligible for this section`;
		case 'routing.cap_full':
			return p.subsection !== undefined
				? `its parent section ${name('section')} is full at its cap of ${s('cap')}`
				: `full at its cap of ${s('cap')}`;
		case 'routing.capability_accepted':
			return `accepts ${s('capability')} material`;
		case 'routing.capability_not_allowed':
			return `${s('capability')} is not allowed here`;
		case 'routing.capability_missing':
			return `needs ${s('capability')} material`;
		case 'routing.capability_any':
			return 'takes any material';
		case 'routing.section_hidden':
			return 'hidden section';
		case 'routing.parent_hidden':
			return `its parent ${name('parent')} is hidden`;
		case 'routing.home_hidden_fallback':
			return `${s('source')}’s home ${name('section')} is hidden; ${name('fallback')} takes it`;
		case 'routing.fallback':
			return 'fallback section takes it';
		case 'routing.claim_matched':
			return `matches ${s('path')}`;
		case 'routing.claim_unmatched':
			return `does not match ${s('kind')} material`;
		case 'routing.facts_missing':
			return 'its material could not be read';
		case 'routing.home_ineligible':
			return 'its home section cannot take this material';
		case 'routing.assigned':
			return p.priority !== undefined
				? `placed in ${name('section')} (priority ${s('priority')})`
				: `placed in ${name('section')}`;
		case 'routing.unfiled':
			return 'no section claims it';
		case 'routing.section_filled':
			return p.cap !== undefined && Number(p.cap) > 0
				? `${s('filled')} placed, cap ${s('cap')}`
				: `${s('filled')} placed`;
		case 'routing.material_undeclared':
			return `${s('plugin')} declares no capabilities for ${s('kind')}`;
		case 'routing.material_invalid':
			return `${s('plugin')} declaration is invalid (${s('cause')})`;
		case 'routing.material_unreadable':
			return s('source') ? `could not read material from ${s('source')}` : 'could not read material';
		case 'routing.no_sources':
			return 'no followed sources to route yet';
		case 'routing.material':
			return `${s('source')} ${s('kind')} material`;
		default:
			return reason.code.replace(/^routing\./, '').replace(/_/g, ' ');
	}
}

export function placementTitle(placement: Placement): string {
	return placement.title || placement.source;
}
