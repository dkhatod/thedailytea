import { detectSource, findStarter, type ActionResultLike } from '../paper/sources';
import type { Connection, PluginOut, ProviderStatus, StarterSource } from '../paper/types';
import { authOf, type SourceAuthInfo } from './sourceAuth';

export type SourceInputMode = 'handle' | 'url' | 'query' | 'topic' | 'city' | 'account-connect' | 'guided';
export type SourceSubmit = 'add' | 'setup' | 'connect' | 'guided';

export interface QuickCapability {
	id: string;
	name: string;
	aliases: string[];
	inputMode: SourceInputMode;
	submit: SourceSubmit;
	fieldName: string | null;
	inputLabel: string;
	placeholder: string;
	help: string;
	search: boolean;
	atHandle: boolean;
	href: string;
	configured?: boolean;
	connected?: number;
	auth: SourceAuthInfo;
	plugin: PluginOut;
}

export interface ProviderSearchHit {
	id: string;
	label: string;
	detail: string;
	identity: string;
}

export type ProviderSearchHook = (capability: QuickCapability, query: string) => Promise<ProviderSearchHit[]>;

export interface QuickMenuEntry {
	kind: 'capability' | 'catalog';
	id: string;
	label: string;
	detail: string;
	value: string;
}

export type QuickAddPlan =
	| { kind: 'empty'; formAction: null; hint: string; label: string }
	| {
			kind: 'add';
			formAction: '?/addSource';
			source: string;
			via: 'substack' | 'catalog' | 'feed' | 'setup-card';
			hint: string;
			label: string;
	  }
	| {
			kind: 'setup';
			formAction: '?/setupSource';
			pluginId: string;
			identity: string;
			hint: string;
			label: string;
	  }
	| { kind: 'connect'; formAction: null; href: string; hint: string; label: string; link: string }
	| { kind: 'link'; formAction: null; href: string; hint: string; label: string; link: string }
	| { kind: 'blocked'; formAction: null; hint: string; label: string };

interface SchemaProperty {
	type?: string;
	format?: string;
	pattern?: string;
	title?: string;
	description?: string;
	readOnly?: boolean;
}

interface CapabilityMeta {
	mode?: SourceInputMode;
	submit?: SourceSubmit;
	search?: boolean;
}

const MODES: SourceInputMode[] = ['handle', 'url', 'query', 'topic', 'city', 'account-connect', 'guided'];
const SUBMITS: SourceSubmit[] = ['add', 'setup', 'connect', 'guided'];

function schemaOf(plugin: PluginOut): Record<string, unknown> {
	return plugin.config_schema && typeof plugin.config_schema === 'object' ? plugin.config_schema : {};
}

function metaOf(plugin: PluginOut): CapabilityMeta {
	const raw = schemaOf(plugin)['x-tdt-capability'];
	if (!raw || typeof raw !== 'object') return {};
	const meta = raw as Record<string, unknown>;
	return {
		mode: MODES.includes(meta.mode as SourceInputMode) ? (meta.mode as SourceInputMode) : undefined,
		submit: SUBMITS.includes(meta.submit as SourceSubmit) ? (meta.submit as SourceSubmit) : undefined,
		search: typeof meta.search === 'boolean' ? meta.search : undefined
	};
}

function propertiesOf(plugin: PluginOut): [string, SchemaProperty][] {
	const properties = schemaOf(plugin).properties;
	if (!properties || typeof properties !== 'object') return [];
	return Object.entries(properties as Record<string, SchemaProperty>).filter(
		(entry): entry is [string, SchemaProperty] => Boolean(entry[1]) && typeof entry[1] === 'object'
	);
}

function identityOf(plugin: PluginOut): { name: string; field: SchemaProperty } | null {
	const entries = propertiesOf(plugin);
	const ordered = [...entries.filter(([, field]) => field.readOnly), ...entries];
	const found = ordered[0];
	return found ? { name: found[0], field: found[1] } : null;
}

function requiredReadOnlyCount(plugin: PluginOut): number {
	const required = schemaOf(plugin).required;
	if (!Array.isArray(required)) return 0;
	const requiredNames = new Set(required.filter((value): value is string => typeof value === 'string'));
	return propertiesOf(plugin).filter(([name, field]) => field.readOnly && requiredNames.has(name)).length;
}

function inferMode(field: SchemaProperty | null): SourceInputMode {
	if (!field) return 'guided';
	if (field.format === 'uri') return 'url';
	if (field.pattern && /https?|:\/\//.test(field.pattern)) return 'url';
	const words = (field.title ?? '') + ' ' + (field.description ?? '');
	if (/\bcity\b/i.test(words)) return 'city';
	if (/\btopic\b/i.test(words)) return 'topic';
	if (/\bsearch\b|\bquery\b|\bwords\b/i.test(words)) return 'query';
	if (/\buser\b|\bhandle\b|\bprofile\b|\busername\b/i.test(words)) return 'handle';
	if (field.pattern) return 'handle';
	return 'query';
}

function aliasesOf(plugin: PluginOut): string[] {
	const name = plugin.name || plugin.id;
	const aliases = [
		plugin.id,
		plugin.id.replace(/[_-]/g, ' '),
		plugin.id.replace(/[_-]/g, ''),
		name,
		name.split(' / ')[0],
		name.split(' ')[0]
	].filter((value, index, all) => value && all.indexOf(value) === index);
	return aliases;
}

export function buildCapabilities(input: {
	plugins: readonly PluginOut[];
	providers?: readonly ProviderStatus[] | null;
	connections?: readonly Connection[] | null;
	actionPath: string;
	slug: string;
}): QuickCapability[] {
	const { plugins, providers = null, connections = null, actionPath, slug } = input;
	const list: QuickCapability[] = [];
	for (const plugin of plugins) {
		const meta = metaOf(plugin);
		const name = plugin.name || plugin.id;
		const identity = identityOf(plugin);
		if (plugin.auth_provider) {
			const provider = plugin.auth_provider;
			list.push({
				id: plugin.id,
				name,
				aliases: aliasesOf(plugin),
				inputMode: 'account-connect',
				submit: meta.submit ?? 'connect',
				fieldName: identity?.name ?? null,
				inputLabel: 'Account',
				placeholder: 'Connect your account',
				help: 'Connects your account; open Sources to connect.',
				search: meta.search ?? false,
				atHandle: false,
				href: '/papers/' + encodeURIComponent(slug) + '/sources',
				configured: providers ? Boolean(providers.find((one) => one.provider === provider)?.configured) : undefined,
				connected: connections ? connections.filter((one) => one.provider === provider).length : undefined,
				auth: authOf(plugin),
				plugin
			});
			continue;
		}
		const field = identity?.field ?? null;
		const multipleRequired = requiredReadOnlyCount(plugin) > 1;
		const inferredMode = multipleRequired ? 'guided' : inferMode(field);
		const inputMode = meta.mode ?? inferredMode;
		const submit: SourceSubmit =
			meta.submit ??
			(multipleRequired
				? 'guided'
				: inputMode === 'url' && identity?.name === 'url' && field?.format === 'uri' && !field?.pattern
					? 'add'
					: 'setup');
		const label = field?.title || identity?.name || name;
		list.push({
			id: plugin.id,
			name,
			aliases: aliasesOf(plugin),
			inputMode,
			submit,
			fieldName: identity?.name ?? null,
			inputLabel: label,
			placeholder: field?.title || identity?.name || name,
			help: field?.description || '',
			search: meta.search ?? false,
			atHandle: Boolean(field?.pattern?.includes('@')),
			href: actionPath + '?setup=' + plugin.id,
			auth: authOf(plugin),
			plugin
		});
	}
	return list;
}

function capabilityTokens(cap: QuickCapability): string[] {
	return [cap.name, ...cap.aliases].filter(Boolean);
}

function matchCapability(
	query: string,
	capabilities: readonly QuickCapability[]
): { cap: QuickCapability; end: number } | null {
	const lower = query.toLowerCase();
	let best: { cap: QuickCapability; end: number } | null = null;
	for (const cap of capabilities) {
		for (const token of capabilityTokens(cap)) {
			const prefix = '@' + token.toLowerCase();
			if (!lower.startsWith(prefix)) continue;
			const next = lower[prefix.length] ?? '';
			if (next !== '' && !/\s/.test(next)) continue;
			if (!best || prefix.length > best.end) best = { cap, end: prefix.length };
		}
	}
	return best;
}

function catalogFor(capabilities: readonly QuickCapability[], catalog: readonly StarterSource[]): StarterSource[] {
	const live = new Set(capabilities.map((cap) => cap.id));
	return catalog.filter((entry) => live.has(entry.plugin_id));
}

function catalogMatches(catalog: readonly StarterSource[], query: string): StarterSource[] {
	const needle = query.trim().toLowerCase();
	if (!needle) return [...catalog];
	return catalog.filter((entry) =>
		[entry.name, entry.alias, entry.genre, entry.description].some((value) =>
			(value ?? '').toLowerCase().includes(needle)
		)
	);
}

export function quickMenuItems(
	query: string,
	capabilities: readonly QuickCapability[],
	catalog: readonly StarterSource[]
): QuickMenuEntry[] {
	const trimmed = query.trimStart();
	const hintCatalog = catalogFor(capabilities, catalog);
	const capabilityItems = (list: readonly QuickCapability[]): QuickMenuEntry[] =>
		list.map((cap) => ({
			kind: 'capability' as const,
			id: 'cap-' + cap.id,
			label: '@' + cap.name,
			detail:
				cap.submit === 'connect'
					? cap.configured
						? 'Connect account'
						: 'Connect account in Sources'
					: cap.submit === 'guided'
						? 'Needs setup options'
						: cap.placeholder,
			value: '@' + cap.name + ' '
		}));
	const catalogItems = (list: readonly StarterSource[]): QuickMenuEntry[] =>
		list.map((entry) => ({
			kind: 'catalog' as const,
			id: 'catalog-' + entry.alias,
			label: entry.name,
			detail: entry.genre + ' · ' + entry.plugin_id,
			value: entry.name
		}));
	if (trimmed.startsWith('@')) {
		const complete = matchCapability(trimmed, capabilities);
		if (complete && complete.end < trimmed.length) {
			const rest = trimmed.slice(complete.end).trim();
			return catalogItems(catalogMatches(hintCatalog, rest));
		}
		const partial = trimmed.slice(1).toLowerCase();
		const caps = capabilities.filter((cap) =>
			!partial ||
			[cap.name, ...cap.aliases].some((value) => value.toLowerCase().includes(partial))
		);
		const entries = partial ? catalogMatches(hintCatalog, partial) : hintCatalog;
		return [...capabilityItems(caps), ...catalogItems(entries)];
	}
	if (!trimmed) return [...capabilityItems(capabilities), ...catalogItems(hintCatalog)];
	const caps = capabilities.filter((cap) =>
		[cap.name, ...cap.aliases].some((value) => value.toLowerCase().includes(trimmed.toLowerCase()))
	);
	return [...capabilityItems(caps), ...catalogItems(catalogMatches(hintCatalog, trimmed))];
}

function bareHandle(rest: string): boolean {
	return !/^[a-z][a-z0-9+.-]*:\/\//i.test(rest) && !/^\/\//.test(rest) && !/[/?#\s]/.test(rest) && !rest.includes('.');
}

export function quickAddPlan(
	query: string,
	context: { capabilities: readonly QuickCapability[]; catalog: readonly StarterSource[] }
): QuickAddPlan {
	const trimmed = query.trim();
	if (!trimmed) {
		return { kind: 'empty', formAction: null, hint: 'Type a source name, an @ source, or paste a link.', label: '' };
	}
	const match = matchCapability(trimmed, context.capabilities);
	if (match) {
		const cap = match.cap;
		const rest = trimmed.slice(match.end).trim();
		if (cap.submit === 'connect') {
			return {
				kind: 'connect',
				formAction: null,
				href: cap.href,
				hint: cap.name + ' connects your account in Sources.',
				label: cap.name,
				link: 'Open Sources to connect'
			};
		}
		if (cap.submit === 'guided') {
			return {
				kind: 'link',
				formAction: null,
				href: cap.href,
				hint: cap.name + ' needs more than one value; open its setup.',
				label: cap.name,
				link: 'Open setup'
			};
		}
		if (!rest) {
			const hint = 'Type ' + (cap.placeholder || 'a value') + ' after @' + cap.name + '.';
			return { kind: 'blocked', formAction: null, hint, label: cap.name };
		}
		if (cap.submit === 'add') {
			const detected = detectSource(rest);
			if ('error' in detected) return { kind: 'blocked', formAction: null, hint: detected.error, label: cap.name };
			if (detected.kind === 'feed') {
				return {
					kind: 'add',
					formAction: '?/addSource',
					source: rest,
					via: 'feed',
					hint: 'We will try this address as a feed. There is no guarantee it is supported or readable; if it fails, the server will say why.',
					label: cap.name + ' · ' + rest
				};
			}
			if (detected.kind === 'substack') {
				return {
					kind: 'add',
					formAction: '?/addSource',
					source: rest,
					via: 'substack',
					hint: 'Adds ' + rest + ' through the ' + cap.name + ' flow.',
					label: cap.name + ' · ' + rest
				};
			}
			return {
				kind: 'add',
				formAction: '?/addSource',
				source: rest,
				via: 'setup-card',
				hint: 'Opens the ' + detected.kind + ' setup card to confirm this source.',
				label: cap.name + ' · ' + rest
			};
		}
		let identity = rest;
		let hint = 'Will add ' + cap.name + ' · ' + rest + '.';
		if (cap.inputMode === 'url' && cap.atHandle && bareHandle(rest)) {
			identity = '@' + rest;
			hint = 'Name search is not available; trying ' + identity + ' as the ' + cap.name + ' handle.';
		}
		return {
			kind: 'setup',
			formAction: '?/setupSource',
			pluginId: cap.id,
			identity,
			hint,
			label: cap.name + ' · ' + identity
		};
	}
	if (trimmed === '@') {
		return { kind: 'blocked', formAction: null, hint: 'Pick a source after @, or paste a handle or link.', label: '' };
	}
	const hints = catalogFor(context.capabilities, context.catalog);
	const starter = findStarter([...hints], trimmed);
	if (starter) {
		return {
			kind: 'add',
			formAction: '?/addSource',
			source: trimmed,
			via: 'catalog',
			hint: 'From the live catalog: ' + starter.name + ' · ' + starter.genre + '. ' + starter.description,
			label: starter.name
		};
	}
	const detected = detectSource(trimmed);
	if ('error' in detected) {
		return { kind: 'blocked', formAction: null, hint: detected.error, label: trimmed.slice(0, 40) };
	}
	if (detected.kind === 'substack') {
		return {
			kind: 'add',
			formAction: '?/addSource',
			source: trimmed,
			via: 'substack',
			hint: 'Adds as a handle or link: ' + trimmed + '.',
			label: trimmed
		};
	}
	if (detected.kind === 'feed') {
		return {
			kind: 'add',
			formAction: '?/addSource',
			source: trimmed,
			via: 'feed',
			hint: 'We will try this address as a feed. There is no guarantee it is supported or readable; if it fails, the server will say why.',
			label: trimmed
		};
	}
	return {
		kind: 'add',
		formAction: '?/addSource',
		source: trimmed,
		via: 'setup-card',
		hint: 'Opens the ' + detected.kind + ' setup card to confirm this source.',
		label: trimmed
	};
}

export interface PreviewItem {
	id: string;
	title: string;
	url?: string;
	image_url?: string;
	summary?: string;
	published_at?: string;
}

export type PreviewStatus = 'idle' | 'loading' | 'ready' | 'empty' | 'unsupported' | 'error' | 'try';

export interface PreviewResult {
	status: 'ready' | 'empty' | 'unsupported' | 'error';
	capability?: { plugin_id: string; provider_name: string; input_mode: SourceInputMode; requires?: string };
	identity?: { field_name: string; value: string };
	source?: { name?: string; canonical_url?: string; feed_urls?: string[]; title?: string; description?: string; duplicate?: boolean };
	preview?: { item_count?: number; items?: PreviewItem[]; partial?: boolean; warnings?: string[] };
	search?: { supported: boolean; kind?: string; query?: string; requires?: string; message?: string };
	error?: { code: string; message: string; retryable?: boolean };
	limits?: { rate_limit?: number; retry_after_s?: number };
}

export interface PreviewRequest {
	kind: 'capability' | 'url' | 'catalog';
	plugin_id?: string;
	capability_name?: string;
	input_mode?: SourceInputMode;
	identity?: string;
	query?: string;
	url?: string;
	catalog_entry?: StarterSource;
}

export type PreviewHook = (request: PreviewRequest, options?: { signal?: AbortSignal }) => Promise<PreviewResult>;

export interface ExistingSourceRef {
	name?: string | null;
	alias?: string | null;
	feed_url?: string | null;
}

export interface SourcePreview {
	status: PreviewStatus;
	provider?: string;
	canonical?: string;
	feeds: string[];
	title?: string;
	description?: string;
	items: PreviewItem[];
	itemCount?: number;
	duplicate: boolean;
	message?: string;
	warnings: string[];
	partial?: boolean;
	requires?: string;
	submitAllowed: boolean;
	submitLabel: string;
	link?: string;
	linkLabel?: string;
}

export function safeHttpUrl(value: string | null | undefined): string | null {
	if (!value || typeof value !== 'string') return null;
	try {
		const url = new URL(value.trim());
		return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null;
	} catch {
		return null;
	}
}

function sanitizeItems(items: readonly PreviewItem[] | undefined): PreviewItem[] {
	if (!Array.isArray(items)) return [];
	return items.slice(0, 8).map((item, index) => ({
		id: String(item?.id ?? index),
		title: String(item?.title ?? 'Untitled'),
		url: safeHttpUrl(item?.url) ?? undefined,
		image_url: safeHttpUrl(item?.image_url) ?? undefined,
		summary: item?.summary ? String(item.summary) : undefined,
		published_at: item?.published_at ? String(item.published_at) : undefined
	}));
}

function normalizeExisting(value: string | null | undefined): string {
	return String(value ?? '').trim().toLowerCase().replace(/^@/, '').replace(/^https?:\/\//, '').replace(/\/$/, '');
}

function existingDuplicate(existing: readonly ExistingSourceRef[], values: (string | null | undefined)[]): boolean {
	const needles = values.map(normalizeExisting).filter(Boolean);
	if (!needles.length) return false;
	for (const source of existing) {
		const haystack = [source.alias, source.name, source.feed_url].map(normalizeExisting).filter(Boolean);
		if (haystack.some((value) => needles.includes(value))) return true;
	}
	return false;
}

function hostOf(value: string | undefined): string | undefined {
	const safe = safeHttpUrl(value);
	if (!safe) return undefined;
	try {
		return new URL(safe).hostname.replace(/^www\./, '');
	} catch {
		return undefined;
	}
}

function capabilityForDetected(capabilities: readonly QuickCapability[], kind: string): QuickCapability | undefined {
	const lower = kind.toLowerCase();
	return capabilities.find(
		(cap) =>
			cap.id.toLowerCase() === lower ||
			cap.aliases.some((alias) => alias.toLowerCase().replace(/\s+/g, '') === lower.replace(/\s+/g, ''))
	);
}

export function previewRequest(
	plan: QuickAddPlan,
	context: { capabilities: readonly QuickCapability[]; catalog: readonly StarterSource[] }
): PreviewRequest | null {
	if (plan.kind === 'setup') {
		const capability = context.capabilities.find((cap) => cap.id === plan.pluginId);
		return {
			kind: 'capability',
			plugin_id: plan.pluginId,
			capability_name: capability?.name ?? plan.pluginId,
			input_mode: capability?.inputMode,
			identity: plan.identity,
			query: plan.identity
		};
	}
	if (plan.kind !== 'add') return null;
	if (plan.via === 'catalog') {
		const entry = findStarter([...context.catalog], plan.source);
		return entry ? { kind: 'catalog', catalog_entry: entry } : null;
	}
	if (plan.via === 'feed' || plan.via === 'setup-card' || plan.via === 'substack') {
		return { kind: 'url', url: plan.source };
	}
	return null;
}

export function localPreview(
	plan: QuickAddPlan,
	context: {
		capabilities: readonly QuickCapability[];
		catalog: readonly StarterSource[];
		existing?: readonly ExistingSourceRef[];
	}
): SourcePreview {
	const existing = context.existing ?? [];
	const base: SourcePreview = {
		status: 'idle',
		feeds: [],
		items: [],
		duplicate: false,
		warnings: [],
		submitAllowed: false,
		submitLabel: 'Add source'
	};
	if (plan.kind === 'empty') {
		return { ...base, message: plan.hint };
	}
	if (plan.kind === 'blocked') {
		return { ...base, status: 'unsupported', message: plan.hint };
	}
	if (plan.kind === 'connect' || plan.kind === 'link') {
		return {
			...base,
			status: 'unsupported',
			title: plan.label,
			message: plan.hint,
			link: plan.href,
			linkLabel: plan.kind === 'connect' ? 'Open Sources to connect' : 'Open setup'
		};
	}
	if (plan.kind === 'setup') {
		const cap = context.capabilities.find((one) => one.id === plan.pluginId);
		const provider = cap?.name ?? plan.pluginId;
		const canonical = safeHttpUrl(plan.identity) ?? plan.identity;
		const duplicate = existingDuplicate(existing, [plan.identity, cap?.name]);
		const message = duplicate
			? 'This source looks like one already in this paper.'
			: (plan.hint ? plan.hint + ' ' : '') + 'No live item preview is connected yet; Add will verify with the provider.';
		return {
			...base,
			status: duplicate ? 'ready' : 'try',
			provider,
			canonical,
			feeds: cap?.inputMode === 'url' && safeHttpUrl(plan.identity) ? [safeHttpUrl(plan.identity) as string] : [],
			title: cap ? cap.inputLabel + ' · ' + plan.identity : plan.label,
			description: cap?.help || undefined,
			itemCount: undefined,
			duplicate,
			message,
			submitAllowed: !duplicate,
			submitLabel: duplicate ? 'Already added' : 'Try adding'
		};
	}
	if (plan.kind === 'add' && plan.via === 'catalog') {
		const entry = findStarter([...context.catalog], plan.source);
		if (!entry) return { ...base, status: 'unsupported', message: 'This catalog entry is no longer available.' };
		const cap = context.capabilities.find((one) => one.id === entry.plugin_id);
		if (!cap) {
			return {
				...base,
				status: 'unsupported',
				provider: entry.plugin_id,
				title: entry.name,
				message: entry.name + ' needs ' + entry.plugin_id + ', which is not loaded on this instance.',
				submitAllowed: false,
				submitLabel: 'Unavailable'
			};
		}
		const feed = safeHttpUrl(entry.feed_url);
		const duplicate = existingDuplicate(existing, [entry.name, entry.alias, entry.feed_url]);
		return {
			...base,
			status: duplicate ? 'ready' : 'ready',
			provider: cap.name,
			canonical: feed ?? undefined,
			feeds: feed ? [feed] : [],
			title: entry.name,
			description: entry.description,
			duplicate,
			message: duplicate ? 'Already in this paper.' : entry.description,
			submitAllowed: !duplicate,
			submitLabel: duplicate ? 'Already added' : 'Add source'
		};
	}
	if (plan.kind === 'add' && plan.via === 'feed') {
		const canonical = safeHttpUrl(plan.source) ?? undefined;
		const duplicate = existingDuplicate(existing, [canonical, plan.source]);
		return {
			...base,
			status: 'try',
			provider: 'Feed address',
			canonical: canonical ?? plan.source,
			feeds: canonical ? [canonical] : [],
			title: hostOf(plan.source) ?? plan.source,
			duplicate,
			message: duplicate ? 'Already in this paper.' : plan.hint,
			warnings: duplicate ? [] : ['Feed discovery and verification happen on the server after Add.'],
			submitAllowed: !duplicate,
			submitLabel: duplicate ? 'Already added' : 'Try adding as feed'
		};
	}
	const detected = detectSource(plan.source);
	const kind = 'error' in detected ? 'source' : detected.kind;
	const cap = capabilityForDetected(context.capabilities, kind);
	const canonical = safeHttpUrl(plan.source) ?? plan.source;
	const duplicate = existingDuplicate(existing, [plan.source, canonical]);
	return {
		...base,
		status: plan.via === 'setup-card' ? 'ready' : 'try',
		provider: cap?.name ?? kind,
		canonical,
		feeds: cap?.inputMode === 'url' && safeHttpUrl(plan.source) ? [safeHttpUrl(plan.source) as string] : [],
		title: hostOf(plan.source) ?? plan.label,
		duplicate,
		message: duplicate ? 'Already in this paper.' : plan.hint,
		submitAllowed: !duplicate,
		submitLabel: duplicate ? 'Already added' : plan.via === 'setup-card' ? 'Open setup' : 'Try adding'
	};
}

export function mergePreview(base: SourcePreview, result: PreviewResult): SourcePreview {
	const items = sanitizeItems(result.preview?.items);
	const feeds = (result.source?.feed_urls ?? []).map(safeHttpUrl).filter((value): value is string => Boolean(value));
	const canonical = safeHttpUrl(result.source?.canonical_url) ?? result.source?.canonical_url ?? base.canonical;
	const duplicate = base.duplicate || Boolean(result.source?.duplicate);
	const warnings = [
		...base.warnings,
		...(result.preview?.warnings ?? []).map(String),
		...(result.limits?.rate_limit != null ? ['Rate limit: ' + result.limits.rate_limit] : []),
		...(result.limits?.retry_after_s != null ? ['Retry after ' + result.limits.retry_after_s + 's'] : []),
		...(result.status === 'unsupported' && result.search?.message ? [String(result.search.message)] : [])
	];
	const provider = result.capability?.provider_name ?? base.provider;
	const title = result.source?.name ?? result.source?.title ?? base.title;
	const description = result.source?.description ?? base.description;
	const requires = result.search?.requires ?? result.capability?.requires;
	if (result.status === 'ready') {
		return {
			...base,
			status: 'ready',
			provider,
			canonical,
			feeds: feeds.length ? feeds : base.feeds,
			title,
			description,
			items,
			itemCount: result.preview?.item_count ?? items.length,
			duplicate,
			message: duplicate ? 'Already in this paper.' : result.search?.message ?? base.message,
			warnings,
			partial: result.preview?.partial,
			requires,
			submitAllowed: !duplicate,
			submitLabel: duplicate ? 'Already added' : 'Add source'
		};
	}
	if (result.status === 'empty') {
		return {
			...base,
			status: 'empty',
			provider,
			canonical,
			feeds: feeds.length ? feeds : base.feeds,
			title,
			description,
			items: [],
			itemCount: 0,
			duplicate,
			message: result.error?.message ?? result.search?.message ?? 'No items found for this source.',
			warnings,
			requires,
			submitAllowed: false,
			submitLabel: 'No items found'
		};
	}
	if (result.status === 'unsupported') {
		return {
			...base,
			status: 'unsupported',
			provider,
			canonical,
			feeds: feeds.length ? feeds : base.feeds,
			title,
			description,
			items,
			itemCount: result.preview?.item_count,
			duplicate,
			message: result.error?.message ?? result.search?.message ?? 'This preview is not supported for this source.',
			warnings,
			requires,
			submitAllowed: false,
			submitLabel: 'Preview unavailable'
		};
	}
	const message = result.error?.message ?? 'The preview could not be loaded. Add will still verify this source on the server.';
	return {
		...base,
		status: 'try',
		provider,
		canonical,
		feeds: feeds.length ? feeds : base.feeds,
		title,
		description,
		items,
		itemCount: result.preview?.item_count,
		duplicate,
		message,
		warnings: [...warnings, ...(result.error?.code ? ['Error: ' + result.error.code] : [])],
		requires,
		submitAllowed: !duplicate && base.submitAllowed,
		submitLabel: duplicate ? 'Already added' : base.submitLabel || 'Try adding'
	};
}

export function quickAddResult(form: ActionResultLike | null | undefined): { kind: 'error' | 'ok'; text: string } | null {
	if (!form || typeof form.action !== 'string') return null;
	if (form.action === 'addSource') {
		if ('message' in form && typeof form.message === 'string') return { kind: 'error', text: form.message };
		if ('added' in form && typeof form.added === 'string') {
			return { kind: 'ok', text: form.already ? 'Already following ' + form.added + '.' : 'Following ' + form.added + '. It is fetched before your next edition.' };
		}
	}
	if (form.action === 'setupSource' && 'message' in form && typeof form.message === 'string') {
		return { kind: 'error', text: form.message };
	}
	return null;
}
