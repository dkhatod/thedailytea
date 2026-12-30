<script lang="ts">
	import { onDestroy, untrack } from 'svelte';
	import { cx, clothKeyFor, defaultClothFor } from './cloth';
	import {
		loadExtras, saveExtras, PALETTES,
		type AppearanceMode, type DeviceExtras, type DeviceSection, type Palette, type TextSize
	} from './device';
	import { IC } from './icons';
	import { nextDelivery } from './delivery';
	import { vigKey } from './room';
	import { TERMS } from './terms';
	import {
		essentialsOf, KIND_LABELS,
		type AddNewResult, type SectionRow, type SourceRow
	} from './types';
	import { conditionLine, sweepUnsorted, type RuleMatch, type ShelfRule } from './rules';
	import Popover from './Popover.svelte';
	import ShelfTree from './ShelfTree.svelte';
	import ShelfBand from './ShelfBand.svelte';
	import SourceList from './SourceList.svelte';
	import SourceSlip from './SourceSlip.svelte';
	import BulkBar from './BulkBar.svelte';
	import AddSourceDialog from './AddSourceDialog.svelte';
	import ShelfSettingsPanel from './ShelfSettingsPanel.svelte';
	import DeliveryPane from './DeliveryPane.svelte';
	import AppearancePane from './AppearancePane.svelte';
	import RoutingPreviewPane from './RoutingPreviewPane.svelte';
	import {
		customSectionRow, draftConfig, moveSectionAmongSiblings, orderSectionsForTree, receiptLines, reorderSectionAmongSiblings, savedDraftState,
		type PaperSectionConfig, type PreviewResult, type RoutingPreview as RoutingPreviewData,
		type SavedSections, type SectionGraph, type SourceRoute
	} from './sections';

	export interface SourceChangeInput {
		desk?: string | null;
		treatment?: 'always_feature' | 'list_only' | null;
		muted?: boolean;
	}
	export interface RestoreSourceInput extends SourceChangeInput {
		alias?: string | null;
	}
	export type RemoveSourceOutcome = 'removed' | 'gone' | 'failed';
	export interface PaperSettingsCallbacks {
		saveSourceChange: (id: string, change: SourceChangeInput) => Promise<boolean>;
		removeSource: (id: string) => Promise<RemoveSourceOutcome>;
		restoreSource: (id: string, restore: RestoreSourceInput) => Promise<boolean>;
		saveSections: (config: PaperSectionConfig) => Promise<SavedSections>;
		previewSections: (config: PaperSectionConfig) => Promise<PreviewResult>;
		saveSchedule: (days: number[], time: string) => Promise<boolean>;
		addNew: (typed: string, deskId: string | null) => Promise<AddNewResult>;
		fetchNow: (id: string) => Promise<boolean>;
		setTags?: (id: string, tags: string[]) => Promise<boolean>;
	}

	interface Props {
		slug: string;
		paperName: string;
		homeHref: string;
		timezone: string;
		initialSections: SectionRow[];
		initialRoutes?: SourceRoute[];
		initialGraph?: SectionGraph;
		initialSources: SourceRow[];
		initialDays: number[];
		initialTime: string;
		initialTab?: string;
		initialDesk?: string;
		dataVersion?: number;
		callbacks: PaperSettingsCallbacks;
	}

	let {
		slug, paperName, homeHref, timezone, initialSections, initialRoutes = [], initialGraph, initialSources,
		initialDays, initialTime, initialTab = 'settings', initialDesk = 'all',
		dataVersion = 0, callbacks
	}: Props = $props();

	let sections = $state<SectionRow[]>(untrack(() => initialSections.map((s) => ({ ...s }))));
	let extraRoutes = $state<SourceRoute[]>(untrack(() => initialRoutes.filter((r) => r.relation !== 'home').map((r) => ({ ...r }))));
	let graph = $state<SectionGraph | undefined>(untrack(() => initialGraph));
	let configVersion = $state(0);
	let preview = $state<RoutingPreviewData | null>(null);
	let previewVersion = $state(-1);
	let previewBusy = $state(false);
	let previewError = $state('');
	const previewStale = $derived(preview !== null && previewVersion !== configVersion);
	let savedDays = $state<number[]>(untrack(() => [...initialDays]));
	let savedTime = $state(untrack(() => initialTime));

	let alive = true;
	onDestroy(() => { alive = false; });

	let extras = $state<DeviceExtras>(untrack(() => loadExtras(slug)));
	let sources = $state<SourceRow[]>(
		untrack(() => initialSources.map((s) => ({ ...s, later: extras.later[s.id] })))
	);
	let seenVersion = 0;

	let tab = $state<'following' | 'settings'>(
		untrack(() => (initialTab === 'following' ? 'following' : 'settings'))
	);
	const PSEUDO = ['all', 'unsorted', 'attention', 'later'];
	let deskSel = $state(untrack(() => (PSEUDO.includes(initialDesk) || initialSections.some((s) => s.id === initialDesk) || extras.deviceSections.some((d) => d.id === initialDesk) ? initialDesk : 'all')));
	let q = $state('');
	let kindFilters = $state<string[]>([]);
	let tagFilters = $state<string[]>([]);
	let attentionOnly = $state(false);
	let sort = $state<'name' | 'essential' | 'look'>('name');
	const SORTS: Record<string, string> = { name: 'A to Z', essential: 'Essential first', look: 'Needs a look first' };

	let selIds = $state<string[]>([]);
	let anchorId = $state<string | null>(null);
	let focusId = $state<string | null>(null);
	let kbd = $state(false);
	let slipId = $state<string | null>(null);
	let dragIds = $state<string[] | null>(null);
	let arriveIds = $state<string[]>([]);
	let openList = $state<string[]>([]);
	let drawerOpen = $state(false);
	let shrunk = $state(false);
	let deliveryDirty = $state(false);

	let addOpen = $state(false);
	let addReturnFocus: HTMLElement | null = null;
	let settingsSectionId = $state<string | null>(null);
	type Pop =
		| { kind: 'picker'; anchor: HTMLElement; ids: string[] }
		| { kind: 'menu'; anchor: HTMLElement; id: string }
		| { kind: 'sort'; anchor: HTMLElement }
		| { kind: 'filters'; anchor: HTMLElement }
		| { kind: 'label'; anchor: HTMLElement; ids: string[] };
	let pop = $state<Pop | null>(null);
	let clothPreview = $state<string | null>(null);
	let clothPreviewTop = $state<string | null>(null);

	type ToastPart = string | { b: string };
	interface ToastItem { id: number; parts: ToastPart[]; actions?: { label: string; run: () => void }[] }
	let toasts = $state<ToastItem[]>([]);
	let toastSeq = 0;
	const toastTimers = new Map<number, ReturnType<typeof setTimeout>>();
	interface UndoEntry { label: string; short: string; run: () => void | boolean | Promise<void | boolean> }
	let undoStack = $state<UndoEntry[]>([]);

	const paperCloth = $derived(clothKeyFor(paperName));
	const allSections = $derived<SectionRow[]>([
		...sections,
		...extras.deviceSections.map((d) => ({ id: d.id, name: d.name, parent: d.parentId, room: 'usual' as const, hidden: false, position: null, cloth: null, isReader: false }))
	]);
	const deviceById = (id: string | null) => (id ? extras.deviceSections.find((d) => d.id === id) : undefined);
	const effectiveDeskOf = (s: SourceRow): string | null => extras.deviceDesk[s.id] ?? s.desk;
	const displaySources = $derived(
		sources.map((s) => { const ed = effectiveDeskOf(s); return ed === s.desk ? s : { ...s, desk: ed }; })
	);
	const inPaper = $derived(displaySources.filter((s) => s.inPaper));
	const deskOf = (id: string | null) => (id ? allSections.find((s) => s.id === id) : undefined);
	const kidsOf = (id: string) => allSections.filter((s) => s.parent === id);
	const tops = $derived(allSections.filter((s) => !s.parent || !deskOf(s.parent)));
	const topOf = (id: string) => {
		let d = deskOf(id);
		while (d?.parent && deskOf(d.parent)) d = deskOf(d.parent);
		return d;
	};
	function clothOf(sectionId: string | null): string {
		if (clothPreview && sectionId && topOf(sectionId)?.id === clothPreviewTop) return clothPreview;
		if (!sectionId) return extras.clothByTop['__paper__'] ?? paperCloth;
		let cur = deskOf(sectionId);
		const seenCloth = new Set<string>();
		while (cur && !seenCloth.has(cur.id)) {
			if (cur.cloth) return cur.cloth;
			seenCloth.add(cur.id);
			cur = cur.parent ? deskOf(cur.parent) : undefined;
		}
		const t = topOf(sectionId);
		if (!t) return paperCloth;
		return extras.clothByTop[t.id] ?? defaultClothFor(t.id, Math.max(0, tops.findIndex((x) => x.id === t.id)));
	}
	function sectionPath(sectionId: string | null): string {
		if (!sectionId) return 'Unsorted';
		const d = deskOf(sectionId);
		if (!d) return 'Unsorted';
		const p = d.parent ? deskOf(d.parent) : null;
		return p ? `${p.name} › ${d.name}` : d.name;
	}
	const withKids = (id: string) => [id, ...kidsOf(id).map((k) => k.id)];
	function railDrops(id: string) {
		return {
			ondragover: (e: DragEvent) => {
				if ((e.dataTransfer?.types ?? []).includes('text/plain')) {
					e.preventDefault();
					(e.currentTarget as HTMLElement).classList.add('drop');
				}
			},
			ondragleave: (e: DragEvent) => { (e.currentTarget as HTMLElement).classList.remove('drop'); },
			ondrop: (e: DragEvent) => {
				e.preventDefault();
				(e.currentTarget as HTMLElement).classList.remove('drop');
				const ids = dragIds ?? [];
				dragIds = null;
				if (ids.length) moveSources(ids, id);
			}
		};
	}
	const isAttention = (s: SourceRow) => s.failing && !s.later;
	const attentionN = $derived(inPaper.filter(isAttention).length);
	const unsortedN = $derived(inPaper.filter((s) => !s.desk).length);
	const laterN = $derived(inPaper.filter((s) => s.later).length);
	const todoN = $derived(unsortedN + attentionN);
	const sectionCount = (id: string) => {
		const set = new Set(withKids(id));
		return inPaper.filter((s) => s.desk && set.has(s.desk)).length;
	};
	const sectionCounts = $derived(new Map(sections.map((s) => [s.id, sectionCount(s.id)])));
	const isInboxSel = $derived(PSEUDO.includes(deskSel));

	const viewRows = $derived.by(() => {
		let v = inPaper;
		if (deskSel === 'attention') v = v.filter(isAttention);
		else if (deskSel === 'unsorted') v = v.filter((s) => !s.desk);
		else if (deskSel === 'later') v = v.filter((s) => s.later);
		else if (deskSel !== 'all') {
			const set = new Set(withKids(deskSel));
			v = v.filter((s) => s.desk !== null && set.has(s.desk));
		}
		if (kindFilters.length) v = v.filter((s) => s.kinds.some((k) => kindFilters.includes(k)));
		if (tagFilters.length) v = v.filter((s) => s.tags.some((t) => tagFilters.includes(t)));
		if (attentionOnly) v = v.filter(isAttention);
		const toks = q.toLowerCase().split(/\s+/).filter(Boolean);
		if (toks.length) {
			v = v.filter((s) => {
				const hay = `${s.name} ${s.alias ?? ''} ${s.kinds.join(' ')} ${s.kinds.map((k) => KIND_LABELS[k] ?? '').join(' ')} ${s.tags.join(' ')} ${sectionPath(s.desk)}`.toLowerCase();
				return toks.every((t) => hay.includes(t));
			});
		}
		v = [...v];
		const byName = (a: SourceRow, b: SourceRow) => a.name.localeCompare(b.name);
		if (sort === 'name') v.sort(byName);
		else if (sort === 'essential') v.sort((a, b) => Number(essentialsOf(b)) - Number(essentialsOf(a)) || byName(a, b));
		else v.sort((a, b) => Number(isAttention(b)) - Number(isAttention(a)) || byName(a, b));
		return v;
	});
	const filtered = $derived(!!q || kindFilters.length > 0 || tagFilters.length > 0 || attentionOnly);
	const showPath = $derived(isInboxSel || filtered);
	const folioTotal = $derived(
		deskSel === 'all' ? inPaper.length
		: deskSel === 'unsorted' ? unsortedN
		: deskSel === 'attention' ? attentionN
		: deskSel === 'later' ? laterN
		: sectionCount(deskSel)
	);
	const folioNum = (n: number) => n.toLocaleString('en-GB');
	const folioText = $derived(viewRows.length === folioTotal ? folioNum(folioTotal) : `${folioNum(viewRows.length)} of ${folioNum(folioTotal)}`);
	const folioEssential = $derived(viewRows.filter(essentialsOf).length);
	const allKinds = $derived([...new Set(inPaper.flatMap((s) => s.kinds))].sort());
	const allTags = $derived([...new Set(inPaper.flatMap((s) => s.tags))].sort());
	const slipSource = $derived(slipId ? displaySources.find((s) => s.id === slipId) : undefined);
	const settingsSection = $derived(settingsSectionId ? deskOf(settingsSectionId) : undefined);
	const remPx = $derived({ s: 15, m: 16, l: 18, xl: 20 }[extras.text]);
	let mobile = $state(false);
	const rowH = $derived(remPx * (mobile ? 4.75 : 4.25));

	let rootEl = $state<HTMLDivElement | null>(null);
	const params = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
	const hourOverride = params?.get('hour') != null ? Number(params.get('hour')) : null;
	const rmForced = params?.get('rm') === '1';
	let nowTick = $state(0);
	const nowHour = $derived.by(() => {
		void nowTick;
		if (hourOverride != null) return hourOverride;
		const d = new Date();
		return d.getHours() + d.getMinutes() / 60;
	});
	const darkFor = (h: number) => (h >= 7 && h < 17 ? 0 : h >= 17 && h < 20 ? ((h - 17) / 3) * 100 : h >= 20 || h < 5 ? 100 : 100 - ((h - 5) / 2) * 100);
	function applyLight() {
		const el = rootEl;
		if (!el) return;
		const dark = extras.ap === 'day' ? 0 : extras.ap === 'night' ? 100 : darkFor(nowHour);
		const theme = dark >= 55 ? 'night' : 'day';
		const root = el;
		if (root.dataset.theme && root.dataset.theme !== theme && !rmForced) {
			root.classList.add('flip');
			setTimeout(() => root.classList.remove('flip'), 400);
		}
		root.dataset.theme = theme;
		const warm = theme === 'day' && extras.ap === 'auto' ? Math.min(40, (dark / 55) * 40) : 0;
		root.style.setProperty('--warm', warm.toFixed(1));
		const bump = theme === 'day' ? warm / 40 : 0;
		root.style.setProperty('--lamp', (theme === 'night' ? 0.4 : bump * 0.5).toFixed(2));
		const dl = theme === 'day' ? Math.max(0.35, Math.sin((Math.PI * (nowHour - 6)) / 13)) : 0;
		root.style.setProperty('--so', dl.toFixed(2));
		root.style.setProperty('--sx', (78 - (Math.max(6, Math.min(19, nowHour)) - 6) / 13 * 56).toFixed(1) + '%');
		root.style.setProperty('--lo', (theme === 'night' ? 0.6 : (warm / 40) * 0.35).toFixed(2));
		root.dataset.text = extras.text;
		root.dataset.palette = extras.pal;
		root.classList.toggle('rm', rmForced || window.matchMedia('(prefers-reduced-motion: reduce)').matches);
	}
	$effect(() => {
		// eslint-disable-next-line @typescript-eslint/no-unused-expressions
		void nowHour; void extras.ap; void extras.pal; void extras.text;
		applyLight();
	});

	let mountDone = false;
	$effect(() => {
		if (mountDone) return;
		mountDone = true;
		untrack(() => {
			mobile = window.matchMedia('(max-width: 720px)').matches;
			const p = params;
			if (p) {
				const pal = p.get('pal');
				const ap = p.get('ap');
				const text = p.get('text');
				extras = {
					...extras,
					pal: pal && (PALETTES as readonly string[]).includes(pal) ? (pal as Palette) : extras.pal,
					ap: ap === 'day' || ap === 'night' || ap === 'auto' ? ap : extras.ap,
					text: text === 's' || text === 'm' || text === 'l' || text === 'xl' ? text : extras.text,
					collapsed: p.get('collapsed') != null ? p.get('collapsed') === '1' : extras.collapsed
				};
			}
			const d0 = deskOf(deskSel);
			const t0 = d0 ? topOf(deskSel) : undefined;
			if (t0 && kidsOf(t0.id).length) openList = [...new Set([...openList, t0.id])];
		});
		const mq = window.matchMedia('(max-width: 720px)');
		const onMq = () => { mobile = mq.matches; };
		mq.addEventListener('change', onMq);
		const iv = setInterval(() => { nowTick++; }, 60000);
		return () => { mq.removeEventListener('change', onMq); clearInterval(iv); };
	});
	$effect(() => {
		if (dataVersion !== seenVersion) {
			const before = new Set(sources.map((s) => s.id));
			seenVersion = dataVersion;
			sources = untrack(() => initialSources.map((s) => ({ ...s, later: extras.later[s.id] })));
			const added = sources.filter((s) => !before.has(s.id) && s.inPaper).map((s) => s.id);
			if (added.length) arriveIds = added;
		}
	});

	function persistExtras() { saveExtras(slug, extras); }

	function toast(parts: ToastPart[] | string, actions?: ToastItem['actions']) {
		const norm: ToastPart[] = typeof parts === 'string' ? [parts] : parts;
		const id = ++toastSeq;
		toasts = [...toasts.slice(-2), { id, parts: norm, actions }];
		const arm = () => {
			clearTimeout(toastTimers.get(id));
			toastTimers.set(id, setTimeout(() => killToast(id), 8000));
		};
		const killToast = (tid: number) => {
			clearTimeout(toastTimers.get(tid));
			toastTimers.delete(tid);
			toasts = toasts.filter((t) => t.id !== tid);
		};
		toastTimers.set(id, setTimeout(() => killToast(id), 8000));
		return { kill: () => killToast(id), arm, clear: () => clearTimeout(toastTimers.get(id)) };
	}
	function pushUndo(label: string, short: string, run: UndoEntry['run']) {
		undoStack = [...undoStack, { label, short, run }];
	}
	function dismissUndoToast() {
		const hit = [...toasts].reverse().find((t) => t.actions?.some((a) => a.label === 'Undo'));
		if (!hit) return;
		clearTimeout(toastTimers.get(hit.id));
		toastTimers.delete(hit.id);
		toasts = toasts.filter((t) => t.id !== hit.id);
	}
	async function doUndo() {
		const u = undoStack[undoStack.length - 1];
		if (!u) return;
		undoStack = undoStack.slice(0, -1);
		dismissUndoToast();
		let ok = true;
		try {
			const result = await u.run();
			ok = result !== false;
		} catch {
			ok = false;
		}
		toast(ok ? `Undid: ${u.label}` : `Couldn’t undo: ${u.label}.`);
	}
	const undoTop = $derived(undoStack[undoStack.length - 1]);

	const sourceOf = (id: string) => sources.find((s) => s.id === id);
	function patchSource(id: string, patch: Partial<SourceRow>) {
		sources = sources.map((s) => (s.id === id ? { ...s, ...patch } : s));
		configVersion += 1;
	}
	async function persistSource(id: string, change: SourceChangeInput, prev: SourceChangeInput): Promise<boolean> {
		const ok = await callbacks.saveSourceChange(id, change);
		if (!ok && alive) {
			patchSource(id, prev as Partial<SourceRow>);
			toast('Couldn’t save that change.');
			return false;
		}
		return true;
	}
	const snapChange = (s: SourceRow): SourceChangeInput => ({ desk: s.desk, treatment: s.treatment, muted: s.muted });

	interface DeskSnap { desk: string | null; overlay: string | undefined }
	const snapDesk = (id: string): DeskSnap => ({ desk: sourceOf(id)?.desk ?? null, overlay: extras.deviceDesk[id] });
	function setOverlay(id: string, devId: string | undefined) {
		const next = { ...extras.deviceDesk };
		if (devId) next[id] = devId; else delete next[id];
		extras = { ...extras, deviceDesk: next };
		persistExtras();
	}
	function applyDeskLocal(id: string, effectiveId: string | null) {
		const dev = deviceById(effectiveId);
		patchSource(id, { desk: dev ? dev.parentId : effectiveId });
		setOverlay(id, dev?.id);
	}
	function restoreDeskSnap(id: string, snap: DeskSnap) {
		patchSource(id, { desk: snap.desk });
		setOverlay(id, snap.overlay);
	}
	const serverDeskOf = (effectiveId: string | null): string | null => deviceById(effectiveId)?.parentId ?? effectiveId;
	async function persistDesk(id: string, effectiveId: string | null): Promise<boolean> {
		return callbacks.saveSourceChange(id, { desk: serverDeskOf(effectiveId) });
	}

	function moveSources(ids: string[], deskId: string | null, quiet = false) {
		const targets = ids.filter((id) => { const s = sourceOf(id); return s && effectiveDeskOf(s) !== deskId; });
		if (!targets.length) return;
		const prevs = targets.map((id) => [id, snapDesk(id)] as const);
		for (const id of targets) applyDeskLocal(id, deskId);
		selIds = [];
		arriveIds = [...targets];
		setTimeout(() => { arriveIds = arriveIds.filter((x) => !targets.includes(x)); }, 900);
		pushUndo(`Moved ${targets.length === 1 ? sourceOf(targets[0])?.name ?? 'source' : `${targets.length} sources`} to ${sectionPath(deskId)}`, 'move', async () => {
			let ok = true;
			for (const [id, prev] of prevs) {
				const saved = await callbacks.saveSourceChange(id, { desk: prev.desk });
				if (saved) restoreDeskSnap(id, prev);
				else ok = false;
			}
			return ok;
		});
		void (async () => {
			for (const [id, prev] of prevs) {
				const ok = await persistDesk(id, deskId);
				if (!ok && alive) restoreDeskSnap(id, prev);
			}
		})();
		if (!quiet) {
			const nm = targets.length === 1 ? (sourceOf(targets[0])?.name ?? 'source') : `${targets.length} sources`;
			toast(['Moved ', { b: nm }, ` to ${sectionPath(deskId)}.`], [{ label: 'Undo', run: () => void doUndo() }]);
		}
	}

	function setTreatment(id: string, treatment: SourceRow['treatment'], quiet = false) {
		const s = sourceOf(id);
		if (!s || s.treatment === treatment) return;
		const prev = snapChange(s);
		patchSource(id, { treatment });
		pushUndo(`${treatment === 'always_feature' ? 'Made' : 'Took'} ${s.name} ${treatment ? (treatment === 'always_feature' ? 'Essential' : 'List only') : 'back to the usual'}`, treatment === 'always_feature' ? 'Essential' : 'treatment', async () => {
			const ok = await callbacks.saveSourceChange(id, prev);
			if (ok) patchSource(id, prev as Partial<SourceRow>);
			return ok;
		});
		void persistSource(id, { treatment }, prev);
		if (!quiet && treatment === 'always_feature') arriveIds = [id];
	}
	function setMuted(id: string, muted: boolean) {
		const s = sourceOf(id);
		if (!s) return;
		const prev = snapChange(s);
		patchSource(id, { muted });
		pushUndo(`${muted ? 'Muted' : 'Unmuted'} ${s.name}`, 'mute', async () => {
			const ok = await callbacks.saveSourceChange(id, prev);
			if (ok) patchSource(id, prev as Partial<SourceRow>);
			return ok;
		});
		void persistSource(id, { muted }, prev);
	}
	function setLater(id: string, on: boolean, why: 'look' | 'fix' = 'look') {
		const s = sourceOf(id);
		if (!s) return;
		const was = s.later;
		const apply = (v: { why: 'look' | 'fix' } | undefined) => {
			patchSource(id, { later: v });
			extras = { ...extras, later: { ...extras.later, [id]: v as never } };
			if (!v) { const l = { ...extras.later }; delete l[id]; extras = { ...extras, later: l }; }
			persistExtras();
		};
		apply(on ? { why: why ?? (s.failing ? 'fix' : 'look') } : undefined);
		pushUndo(`${on ? 'Parked' : 'Took back'} ${s.name}`, 'later', async () => apply(was));
		toast([{ b: s.name }, on ? ' is parked in Later.' : ' is back in your inbox.'], [{ label: 'Undo', run: () => void doUndo() }]);
	}
	function removeSources(ids: string[]) {
		const snaps = ids.map((id) => sourceOf(id)).filter((s): s is SourceRow => !!s);
		if (!snaps.length) return;
		const removed = snaps.map((s) => s.id);
		if (slipId && removed.includes(slipId)) slipId = null;
		selIds = selIds.filter((x) => !removed.includes(x));
		for (const id of removed) patchSource(id, { inPaper: false });
		const label = `Removed ${snaps.length === 1 ? snaps[0].name : `${snaps.length} sources`}`;
		void (async () => {
			const failed: SourceRow[] = [];
			const gone: SourceRow[] = [];
			for (const s of snaps) {
				const outcome = await callbacks.removeSource(s.id);
				if (outcome === 'failed') {
					failed.push(s);
					if (alive) patchSource(s.id, { inPaper: true });
				} else if (outcome === 'gone') {
					gone.push(s);
				}
			}
			if (!alive) return;
			if (failed.length) {
				toast(['Couldn’t remove ', { b: failed.length === 1 ? failed[0].name : `${failed.length} sources` }, '. Try again.']);
				return;
			}
			pushUndo(label, 'remove', async () => {
				let ok = true;
				const restored: string[] = [];
				for (const s of snaps) {
					const accepted = await callbacks.restoreSource(s.id, {
						alias: s.alias,
						desk: s.desk,
						treatment: s.treatment,
						muted: s.muted
					});
					if (!accepted) {
						ok = false;
						continue;
					}
					patchSource(s.id, { inPaper: true, desk: s.desk, treatment: s.treatment, muted: s.muted });
					restored.push(s.id);
				}
				if (restored.length) arriveIds = restored;
				return ok;
			});
			const names = snaps.length === 1 ? snaps[0].name : `${snaps.length} sources`;
			const undo = [{ label: 'Undo', run: () => void doUndo() }];
			if (gone.length === snaps.length) toast(['Already removed ', { b: names }, '.'], undo);
			else if (gone.length) {
				toast(['Removed ', { b: names }, `; ${gone.length} ${gone.length === 1 ? 'was' : 'were'} already removed.`], undo);
			} else toast(['Removed ', { b: names }, '.'], undo);
		})();
	}
	async function retrySource(id: string) {
		const s = sourceOf(id);
		if (!s) return;
		const ok = await callbacks.fetchNow(id);
		if (ok) {
			patchSource(id, { failing: false, health: 'ok' });
			toast(['Checked ', { b: s.name }, ' just now.']);
		} else {
			toast(['Couldn’t check ', { b: s.name }, ' just now. Try again in a bit.']);
		}
	}

	function followExisting(id: string, deskId: string | null, reason?: RuleMatch | null) {
		const s = sourceOf(id);
		if (!s) return;
		const prev = snapChange(s);
		const prevOverlay = extras.deviceDesk[id];
		const wasIn = s.inPaper;
		patchSource(id, { inPaper: true });
		applyDeskLocal(id, deskId);
		arriveIds = [id];
		setTimeout(() => { arriveIds = arriveIds.filter((x) => x !== id); }, 900);
		pushUndo(`Followed ${s.name} in ${paperName}`, 'follow', async () => {
			if (wasIn) {
				const ok = await callbacks.saveSourceChange(id, prev);
				if (ok) { patchSource(id, prev as Partial<SourceRow>); setOverlay(id, prevOverlay); }
				return ok;
			}
			const outcome = await callbacks.removeSource(id);
			if (outcome === 'failed') return false;
			patchSource(id, { inPaper: false });
			setOverlay(id, undefined);
			return true;
		});
		void (async () => {
			const ok = wasIn
				? await callbacks.saveSourceChange(id, { desk: serverDeskOf(deskId) })
				: await callbacks.restoreSource(id, {
						alias: s.alias,
						desk: serverDeskOf(deskId),
						treatment: s.treatment,
						muted: s.muted
					});
			if (!ok && alive) { patchSource(id, { inPaper: wasIn, ...prev }); setOverlay(id, prevOverlay); }
		})();
		if (reason) {
			const why = reason.params.conditions.map(conditionLine).join(' · ');
			toast(['Filed ', { b: s.name }, ` in ${sectionPath(reason.params.sectionId)} by rule (${why}).`], [{ label: 'Undo', run: () => void doUndo() }]);
		} else {
			toast(['Following ', { b: s.name }, ` in ${paperName}.`], [
				{ label: 'Undo', run: () => void doUndo() },
				{ label: 'Show', run: () => jumpTo(id) }
			]);
		}
	}
	async function followNew(typed: string, deskId: string | null): Promise<AddNewResult> {
		const result = await callbacks.addNew(typed, deskId);
		if (result.ok) toast('Following in this paper.');
		return result;
	}
	function visibleAddTrigger(): HTMLElement | null {
		return (
			Array.from(rootEl?.querySelectorAll<HTMLElement>('.addtop, .fab') ?? []).find(
				(el) => el.getClientRects().length > 0
			) ?? null
		);
	}
	function openAdd(trigger?: HTMLElement | null) {
		const active =
			document.activeElement instanceof HTMLElement && document.activeElement !== document.body
				? document.activeElement
				: null;
		addReturnFocus = trigger ?? active;
		addOpen = true;
	}
	function closeAdd() {
		addOpen = false;
		const target =
			addReturnFocus && document.contains(addReturnFocus) ? addReturnFocus : visibleAddTrigger();
		addReturnFocus = null;
		if (target) {
			requestAnimationFrame(() => {
				if (document.contains(target)) target.focus({ preventScroll: true });
			});
		}
	}

	function setTagsLocal(id: string, tags: string[]) {
		const s = sourceOf(id);
		if (!s) return;
		const prev = [...s.tags];
		patchSource(id, { tags });
		pushUndo(`Labels on ${s.name}`, 'label', async () => {
			if (!callbacks.setTags) { patchSource(id, { tags: prev }); return true; }
			const ok = await callbacks.setTags(id, prev);
			if (ok) patchSource(id, { tags: prev });
			return ok;
		});
		if (callbacks.setTags) void callbacks.setTags(id, tags);
	}

	function snap() {
		return {
			sections: sections.map((s) => ({ ...s })),
			routes: extraRoutes.map((r) => ({ ...r })),
			graph: graph ? $state.snapshot(graph) : undefined,
			sources: sources.map((s) => ({ ...s }))
		};
	}
	type Snap = ReturnType<typeof snap>;
	function restore(prev: Snap) {
		sections = prev.sections;
		extraRoutes = prev.routes;
		graph = prev.graph;
		sources = prev.sources;
		configVersion += 1;
	}
	function draft() {
		return draftConfig(sections, extraRoutes, graph, sources);
	}
	function applySaved(config: NonNullable<SavedSections['sections']>) {
		const next = savedDraftState(sources, config);
		sections = next.sections;
		extraRoutes = next.extraRoutes;
		graph = next.graph;
		sources = next.sources;
		configVersion += 1;
	}
	async function undoSections(prev: Snap): Promise<boolean> {
		const before = snap();
		restore(prev);
		const saved = await persistSections(prev);
		if (!saved) restore(before);
		return saved;
	}
	async function persistSections(prev: Snap) {
		const names = Object.fromEntries([...prev.sections, ...sections].map((s) => [s.id, s.name]));
		const result = await callbacks.saveSections(draft());
		if (!result.ok || !result.sections) {
			restore(prev);
			toast('Couldn’t save those section choices.');
			return false;
		}
		applySaved(result.sections);
		const lines = receiptLines(result.receipt, names);
		if (lines.length) toast([{ b: 'Saved' }, `: ${lines.join(' · ')}`], [{ label: 'Undo', run: () => void doUndo() }]);
		else toast('Saved.');
		return true;
	}
	async function runPreview() {
		previewBusy = true;
		previewError = '';
		const result = await callbacks.previewSections(draft());
		previewBusy = false;
		if (!result.ok || !result.preview) {
			previewError = result.message ?? 'Could not preview this paper’s routing.';
			return;
		}
		preview = result.preview;
		previewVersion = configVersion;
	}
	function moveSection(id: string, direction: -1 | 1) {
		const sec = deskOf(id);
		if (!sec || deviceById(id)) return;
		const next = moveSectionAmongSiblings(sections, id, direction);
		if (!next) return;
		const prev = snap();
		sections = next;
		configVersion += 1;
		const label = `Moved ${sec.name} ${direction < 0 ? 'up' : 'down'}`;
		pushUndo(label, 'order', () => undoSections(prev));
		toast([{ b: sec.name }, direction < 0 ? ' moved up.' : ' moved down.'], [{ label: 'Undo', run: () => void doUndo() }]);
		void persistSections(prev);
	}
	function moveSectionTo(id: string, targetIndex: number) {
		const sec = deskOf(id);
		if (!sec || deviceById(id)) return;
		const next = reorderSectionAmongSiblings(sections, id, targetIndex);
		if (!next) return;
		const prev = snap();
		sections = next;
		configVersion += 1;
		pushUndo(`Moved ${sec.name}`, 'order', () => undoSections(prev));
		toast([{ b: sec.name }, ' moved.'], [{ label: 'Undo', run: () => void doUndo() }]);
		void persistSections(prev);
	}
	function setRoom(id: string, room: SectionRow['room']) {
		const prev = snap();
		sections = sections.map((s) => (s.id === id ? { ...s, room } : s));
		configVersion += 1;
		pushUndo(`Room for ${deskOf(id)?.name ?? 'section'}`, 'room', () => undoSections(prev));
		void persistSections(prev);
	}
	function setHidden(id: string, hidden: boolean) {
		const prev = snap();
		sections = sections.map((s) => (s.id === id ? { ...s, hidden } : s));
		configVersion += 1;
		pushUndo(`${hidden ? 'Hid' : 'Showed'} ${deskOf(id)?.name ?? 'section'}`, 'hide', () => undoSections(prev));
		void persistSections(prev);
	}
	function setCloth(topId: string, key: string) {
		const had = extras.clothByTop[topId];
		extras = { ...extras, clothByTop: { ...extras.clothByTop, [topId]: key } };
		persistExtras();
		pushUndo(`Recoloured ${deskOf(topId)?.name ?? 'section'}`, 'colour', async () => {
			const clothByTop = { ...extras.clothByTop };
			if (had === undefined) delete clothByTop[topId];
			else clothByTop[topId] = had;
			extras = { ...extras, clothByTop };
			persistExtras();
		});
	}

	function saveRule(rule: ShelfRule) {
		const exists = extras.rules.some((r) => r.id === rule.id);
		extras = { ...extras, rules: exists ? extras.rules.map((r) => (r.id === rule.id ? rule : r)) : [...extras.rules, rule] };
		persistExtras();
		if (rule.mode === 'auto' && rule.enabled) {
			const moves = sweepUnsorted(extras.rules, displaySources);
			if (moves.length) {
				const bySection = new Map<string, string[]>();
				for (const m of moves) bySection.set(m.sectionId, [...(bySection.get(m.sectionId) ?? []), m.sourceId]);
				for (const [sectionId, ids] of bySection) moveSources(ids, sectionId, true);
				toast(['Filed ', { b: String(moves.length) }, ` Unsorted source${moves.length === 1 ? '' : 's'} into ${sectionPath(rule.sectionId)} by rule.`], [{ label: 'Undo', run: () => void doUndo() }]);
			}
		}
	}

	function createSubSection(parentId: string, name: string) {
		const clean = name.trim();
		if (!clean) return;
		const prev = snap();
		sections = [...sections, customSectionRow(parentId, clean, sections)];
		openList = [...new Set([...openList, parentId])];
		configVersion += 1;
		pushUndo(`Added sub-section ${clean}`, 'sub-section', () => undoSections(prev));
		void persistSections(prev);
	}
	function renameSubSection(id: string, name: string) {
		const clean = name.trim();
		if (!clean) return;
		if (deviceById(id)) {
			extras = { ...extras, deviceSections: extras.deviceSections.map((d) => (d.id === id ? { ...d, name: clean } : d)) };
			persistExtras();
			return;
		}
		const prev = snap();
		sections = sections.map((s) => (s.id === id ? { ...s, name: clean } : s));
		configVersion += 1;
		pushUndo(`Renamed sub-section to ${clean}`, 'rename', () => undoSections(prev));
		void persistSections(prev);
	}
	function deleteSubSection(id: string) {
		const sec = deskOf(id);
		if (!sec) return;
		if (deviceById(id)) {
			const overlaySnap = Object.entries(extras.deviceDesk).filter(([, v]) => v === id);
			for (const [srcId] of overlaySnap) setOverlay(srcId, undefined);
			extras = { ...extras, deviceSections: extras.deviceSections.filter((d) => d.id !== id) };
			persistExtras();
			if (deskSel === id) deskSel = sec.parent ?? 'all';
			pushUndo(`Deleted sub-section ${sec.name}`, 'sub-section', async () => {
				extras = { ...extras, deviceSections: [...extras.deviceSections, { id: sec.id, name: sec.name, parentId: sec.parent ?? '' }] };
				for (const [srcId, devId] of overlaySnap) setOverlay(srcId, devId);
				persistExtras();
			});
			toast(['Deleted sub-section ', { b: sec.name }, '.']);
			return;
		}
		if (!sec.isReader) return;
		const prev = snap();
		const parent = sec.parent ?? 'all';
		sections = sections.filter((s) => s.id !== id);
		if (deskSel === id) deskSel = parent;
		configVersion += 1;
		pushUndo(`Deleted sub-section ${sec.name}`, 'sub-section', () => undoSections(prev));
		void persistSections(prev);
	}

	function deleteRule(id: string) {
		extras = { ...extras, rules: extras.rules.filter((r) => r.id !== id) };
		persistExtras();
	}
	function toggleRule(id: string, enabled: boolean) {
		const rule = extras.rules.find((r) => r.id === id);
		if (!rule) return;
		saveRule({ ...rule, enabled });
	}

	function toggleSel(id: string) {
		selIds = selIds.includes(id) ? selIds.filter((x) => x !== id) : [...selIds, id];
		anchorId = id;
	}
	function rangeSel(id: string) {
		const v = viewRows;
		const anchor = anchorId ?? focusId;
		const a = v.findIndex((l) => l.id === anchor);
		const b = v.findIndex((l) => l.id === id);
		if (a < 0 || b < 0) { toggleSel(id); return; }
		const [lo, hi] = a < b ? [a, b] : [b, a];
		const range = v.slice(lo, hi + 1).map((l) => l.id);
		selIds = [...new Set([...selIds, ...range])];
	}
	function selectAllView() {
		const all = viewRows.map((s) => s.id);
		selIds = all.length && all.every((id) => selIds.includes(id)) ? [] : all;
	}

	function goDesk(id: string) {
		deskSel = id;
		selIds = [];
		q = '';
		if (mobile) drawerOpen = false;
		const d = deskOf(id);
		if (d?.parent) openList = [...new Set([...openList, d.parent])];
	}
	function syncTabUrl(t: 'following' | 'settings') {
		if (typeof window === 'undefined') return;
		const url = new URL(window.location.href);
		if (t === 'settings') url.searchParams.delete('tab');
		else url.searchParams.set('tab', t);
		history.replaceState(history.state, '', `${url.pathname}${url.search}${url.hash}`);
	}
	function goTab(t: 'following' | 'settings') {
		tab = t;
		if (t === 'following') { deskSel = 'all'; selIds = []; q = ''; }
		syncTabUrl(t);
	}
	function jumpTo(id: string) {
		tab = 'following';
		syncTabUrl('following');
		const s = sourceOf(id);
		deskSel = 'all';
		q = ''; kindFilters = []; tagFilters = []; attentionOnly = false;
		if (s?.desk) { const p = deskOf(s.desk)?.parent; if (p) openList = [...new Set([...openList, p])]; }
		focusId = id;
		slipId = id;
		arriveIds = [id];
		requestAnimationFrame(() => {
			const listEl = rootEl?.querySelector('#list');
			const rowEl = rootEl?.querySelector(`#row-${CSS.escape(id)}`);
			if (listEl && rowEl) (listEl as HTMLElement).scrollTop = Math.max(0, (rowEl as HTMLElement).offsetTop - (listEl as HTMLElement).clientHeight / 2);
		});
	}
	function openSlip(id: string) { slipId = id; focusId = id; }
	function closeSlip() {
		const id = slipId;
		slipId = null;
		if (id) focusId = id;
	}

	function openPicker(anchor: HTMLElement, ids: string[]) { pop = { kind: 'picker', anchor, ids }; }
	function openMenuFor(id: string, anchor: HTMLElement) { pop = { kind: 'menu', anchor, id }; }
	function openLabelFor(anchor: HTMLElement, ids: string[]) { pop = { kind: 'label', anchor, ids }; }
	function closePop() {
		const anchor = pop?.anchor;
		pop = null;
		const focusable = anchor?.matches('a[href],button,input,select,textarea,[tabindex]') ?? false;
		const target = focusable && anchor ? anchor : (rootEl?.querySelector('#list') as HTMLElement | null);
		if (target && document.contains(target)) target.focus({ preventScroll: true });
	}
	function menuKeys(e: KeyboardEvent) {
		if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
		const menu = e.currentTarget as HTMLElement;
		const items = Array.from(menu.querySelectorAll<HTMLElement>('[role="menuitem"]:not([disabled])'));
		if (!items.length) return;
		e.preventDefault();
		const at = items.indexOf(document.activeElement as HTMLElement);
		const next =
			e.key === 'ArrowDown'
				? at < 0
					? 0
					: (at + 1) % items.length
				: e.key === 'ArrowUp'
					? at <= 0
						? items.length - 1
						: at - 1
					: e.key === 'Home'
						? 0
						: items.length - 1;
		items[next]?.focus();
	}

	let pickerQ = $state('');
	let pickerAct = $state(0);
	const pickerItems = $derived.by(() => {
		const qq = pickerQ.trim().toLowerCase();
		const items: { section: SectionRow; path: string }[] = [];
		for (const t of tops) for (const d of [t, ...kidsOf(t.id)]) {
			const path = sectionPath(d.id);
			if (!qq || path.toLowerCase().includes(qq)) items.push({ section: d, path });
		}
		return items;
	});
	$effect(() => { if (pop?.kind === 'picker') { pickerQ = ''; pickerAct = 0; } });
	$effect(() => {
		if (pop?.kind === 'picker') {
			(rootEl?.querySelector('.pop input') as HTMLElement | null)?.focus({ preventScroll: true });
		}
	});
	function pickerPick(i: number) {
		if (!pop || pop.kind !== 'picker') return;
		const it = pickerItems[i];
		const ids = pop.ids;
		closePop();
		if (!it) return;
		const current = ids.length === 1 ? sourceOf(ids[0])?.desk : null;
		if (ids.length === 1 && it.section.id === current) return;
		moveSources(ids, it.section.id);
	}

	let labelQ = $state('');
	$effect(() => { if (pop?.kind === 'label') labelQ = ''; });
	function applyLabel(tag: string) {
		if (!pop || pop.kind !== 'label' || !tag.trim()) return;
		const ids = pop.ids;
		closePop();
		const changed = ids.filter((id) => { const s = sourceOf(id); return s && !s.tags.includes(tag.trim()); });
		if (changed.length) {
			const prevs: [string, string[]][] = changed.map((id) => [id, [...sourceOf(id)!.tags]]);
			for (const [id, prev] of prevs) patchSource(id, { tags: [...prev, tag.trim()] });
			pushUndo(`Labelled ${changed.length} ${tag.trim()}`, 'label', async () => {
				if (!callbacks.setTags) {
					for (const [id, prev] of prevs) patchSource(id, { tags: [...prev] });
					return true;
				}
				let ok = true;
				for (const [id, prev] of prevs) {
					const saved = await callbacks.setTags(id, [...prev]);
					if (saved) patchSource(id, { tags: [...prev] });
					else ok = false;
				}
				return ok;
			});
			if (callbacks.setTags) void (async () => { for (const [id, prev] of prevs) await callbacks.setTags!(id, [...prev, tag.trim()]); })();
		}
		toast(['Labelled ', { b: String(ids.length) }, ' sources.'], [{ label: 'Undo', run: () => void doUndo() }]);
	}

	$effect(() => {
		const onKey = (e: KeyboardEvent) => {
			kbd = true;
			const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName) || (e.target as HTMLElement).isContentEditable;
			const layerOpen = !!pop || addOpen || !!settingsSectionId;
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
				e.preventDefault();
				if (!layerOpen) openAdd();
				return;
			}
			if (e.key === 'Escape') {
				if (addOpen) { closeAdd(); e.preventDefault(); }
				else if (settingsSectionId) { settingsSectionId = null; clothPreview = null; clothPreviewTop = null; e.preventDefault(); }
				else if (pop) { closePop(); e.preventDefault(); }
				else if (selIds.length && !typing) { selIds = []; }
				else if (slipId && !typing) closeSlip();
				else if (drawerOpen) drawerOpen = false;
				return;
			}
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z' && !typing && !layerOpen) {
				e.preventDefault();
				void doUndo();
				return;
			}
			if (typing || layerOpen || e.metaKey || e.ctrlKey || e.altKey) return;
			if (e.key === '/') {
				e.preventDefault();
				tab = 'following';
				requestAnimationFrame(() => (rootEl?.querySelector('#q') as HTMLElement | null)?.focus());
			} else if (e.key === '[') {
				toggleCollapse();
			} else if (e.key.toLowerCase() === 'p') {
				const i = PALETTES.indexOf(extras.pal as Palette);
				setPalette(PALETTES[(i + 1) % PALETTES.length]);
			}
		};
		const onPointer = () => { kbd = false; };
		window.addEventListener('keydown', onKey);
		window.addEventListener('pointerdown', onPointer);
		return () => {
			window.removeEventListener('keydown', onKey);
			window.removeEventListener('pointerdown', onPointer);
		};
	});

	function toggleCollapse() {
		extras = { ...extras, collapsed: !extras.collapsed };
		persistExtras();
	}
	function setAp(v: AppearanceMode) { extras = { ...extras, ap: v }; persistExtras(); }
	function setPalette(v: Palette) {
		extras = { ...extras, pal: v };
		persistExtras();
		toast(['Palette: ', { b: v }]);
	}
	function setTextSize(v: TextSize) { extras = { ...extras, text: v }; persistExtras(); }

	let inkLeft = $state(0);
	let inkW = $state(0);
	$effect(() => {
		void tab;
		requestAnimationFrame(() => {
			const b = rootEl?.querySelector(`.tabs [data-tab="${tab}"]`) as HTMLElement | null;
			if (b) { inkLeft = b.offsetLeft; inkW = b.offsetWidth; }
		});
	});

	let bandWrapEl = $state<HTMLDivElement | null>(null);
	function onListScroll(st: number, sh: number, ch: number) {
		const bh = bandWrapEl?.offsetHeight ?? 0;
		if (!shrunk && st > 56 && sh - ch > bh + 160) shrunk = true;
		else if (shrunk && st < 6) shrunk = false;
	}
	function scrollListTop() {
		const listEl = rootEl?.querySelector('#list') as HTMLElement | null;
		listEl?.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
	}

	function onSearchKey(e: KeyboardEvent) {
		if (e.key !== 'ArrowDown' && e.key !== 'Enter') {
			if (e.key === 'Escape' && q) q = '';
			return;
		}
		if (!viewRows.length) return;
		e.preventDefault();
		focusId = viewRows[0].id;
		kbd = true;
		(rootEl?.querySelector('#list') as HTMLElement | null)?.focus({ preventScroll: true });
		if (e.key === 'Enter' && viewRows.length === 1) slipId = viewRows[0].id;
	}

	const bandSection = $derived(deskOf(deskSel));
	const bandKick = $derived(isInboxSel ? paperName : (bandSection?.parent ? deskOf(bandSection.parent)?.name ?? TERMS.shelf : TERMS.shelf));
	const bandTitle = $derived(isInboxSel ? (deskSel === 'all' ? 'Inbox' : deskSel === 'unsorted' ? 'Unsorted' : deskSel === 'attention' ? 'Needs a look' : 'Later') : (bandSection?.name ?? ''));
	const bandKey = $derived(isInboxSel ? paperCloth : clothOf(deskSel));
	const vig = $derived(vigKey(deskSel, bandSection?.name ?? ''));
	const nextLine = $derived(nextDelivery(savedDays, savedTime, new Date(Date.now() + (nowTick - nowTick))));

	const SEC_ICONS = {
		following: '<svg class="i ti" viewBox="0 0 16 16"><path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h7"/></svg>',
		settings: '<svg class="i ti" viewBox="0 0 16 16"><circle cx="8" cy="8" r="2.8"/><path d="M8 1.8v1.6M8 12.6v1.6M1.8 8h1.6M12.6 8h1.6M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M3.6 12.4l1.1-1.1M11.3 4.7l1.1-1.1"/></svg>'
	};
</script>

<div
	bind:this={rootEl}
	class="ps-root"
	class:rm={rmForced}
	class:selecting={selIds.length > 0}
	data-theme="day"
	data-palette={extras.pal}
	data-text={extras.text}
>
	<div class="app" data-collapsed={extras.collapsed} data-drawer={drawerOpen && mobile ? 'open' : 'closed'}>
		<aside class="side" aria-label="This paper’s sections">
			<div class="side-top">
				<a class="home" href={homeHref} aria-label="Back to home">
					<svg class="i" viewBox="0 0 16 16"><path d="M10 3 5 8l5 5"/></svg><span>Home</span>
				</a>
				<button class="iconbtn" aria-label="{extras.collapsed ? 'Expand' : 'Collapse'} sections" aria-expanded={!extras.collapsed} title="{extras.collapsed ? 'Expand sections' : 'Collapse sections'}  [" onclick={toggleCollapse}>
					<svg class="i" viewBox="0 0 16 16"><rect x="2" y="3" width="12" height="10" rx="2"/><path d="M6 3v10"/></svg>
				</button>
			</div>
			<nav class="secnav" aria-label="Paper settings">
				{#each (['following', 'settings'] as const) as t (t)}
					<button
						class="sec"
						data-tab={t}
						aria-current={tab === t ? 'page' : undefined}
						onclick={() => goTab(t)}
					>
						{@html SEC_ICONS[t]}
						<span class="sl">{t === 'following' ? 'Following' : 'Settings'}</span>
						{#if t === 'following' && todoN > 0}
							<small class="todo" data-todo="1" title="{todoN} to look at in the Inbox">{todoN}</small>
						{:else if t === 'settings' && deliveryDirty}
							<small><span class="dirtydot" aria-hidden="true">•</span><span class="sr">Unsaved changes</span></small>
						{/if}
					</button>
				{/each}
			</nav>
			{#if tab === 'following'}
				<ShelfTree
					sections={allSections}
					deviceIds={new Set(extras.deviceSections.map((d) => d.id))}
					counts={sectionCounts}
					{clothOf}
					selectedId={deskSel}
					openIds={new Set(openList)}
					onSelect={goDesk}
					onToggleOpen={(id) => { openList = openList.includes(id) ? openList.filter((x) => x !== id) : [...openList, id]; }}
					onDropSection={(id) => { const ids = dragIds ?? []; dragIds = null; if (ids.length) moveSources(ids, id); }}
					onReorderSection={moveSectionTo}
				/>
			{/if}
			<div class="side-bottom">
				<button class="door" aria-label="Atlas" onclick={() => toast('The Atlas isn’t part of this page yet.')}>
					<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="10" r="2.6" fill="var(--brick)" stroke="none"/><circle cx="22" cy="7" r="1.8"/><circle cx="25" cy="21" r="3" fill="var(--teal)" stroke="none"/><circle cx="11" cy="25" r="2"/><path d="M10 10.5 20.3 7.6M9.4 12.4 10.6 23M23.3 8.6l1.3 9.5M13 24.5l9.2-2.6M9.8 11.6l13.4 8"/></svg>
					<span><b>Atlas</b><small>How this paper connects</small></span>
				</button>
			</div>
		</aside>

		<main class="sheet" style={cx(bandKey)}>
			<header class="mast">
				<div class="mast-row">
					<button
						class="swatchbtn"
						aria-label="Menu: sections, Atlas"
						onclick={() => { if (mobile) drawerOpen = !drawerOpen; }}
					>
						<span class="swatch" style="background:var(--k-{paperCloth})" aria-hidden="true">{paperName.trim()[0] ?? '?'}</span>
					</button>
					<div><span class="kick">Settings</span><h1>{paperName}</h1></div>
					<div class="nextline">
						{#if nextLine}
							Next paper: <button onclick={() => goTab('settings')}>{nextLine.text}</button>{#if deliveryDirty} · <b>unsaved changes</b>{/if}
						{:else}
							<button onclick={() => goTab('settings')}>No delivery days chosen</button>
						{/if}
					</div>
					<button class="btn primary addtop" title="Add source  (Ctrl or ⌘ K)" onclick={(e) => { openAdd(e.currentTarget); }}>
						<svg class="i" viewBox="0 0 16 16" stroke-width="2"><path d="M8 3v10M3 8h10"/></svg>Add source
					</button>
				</div>
			</header>
			<div class="tabs" role="tablist" aria-label="Paper settings">
				{#each (['following', 'settings'] as const) as t (t)}
					<button
						role="tab"
						data-tab={t}
						aria-selected={tab === t}
						aria-current={tab === t ? 'page' : undefined}
						tabindex={tab === t ? 0 : -1}
						onclick={() => goTab(t)}
						onkeydown={(e) => {
							if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
							e.preventDefault();
							const order = ['following', 'settings'] as const;
							const i = order.indexOf(tab);
							const n = order[(i + (e.key === 'ArrowRight' ? 1 : order.length - 1)) % order.length];
							goTab(n);
							requestAnimationFrame(() => (rootEl?.querySelector(`.tabs [data-tab="${n}"]`) as HTMLElement | null)?.focus());
						}}
					>
						{@html SEC_ICONS[t]}
						<span class="tl">{t === 'following' ? 'Following' : 'Settings'}{#if t === 'settings' && deliveryDirty}<span class="sr"> (unsaved changes)</span><span class="dirtydot" aria-hidden="true"> •</span>{/if}</span>
					</button>
				{/each}
				<i class="ink" style="left:{inkLeft}px;width:{inkW}px"></i>
			</div>


			<div class="panes">
				<!-- svelte-ignore a11y_no_noninteractive_element_to_interactive_role -->
				<section id="pane-following" class="pane" role="tabpanel" aria-labelledby="tab-following" hidden={tab !== 'following'}>
					<div class="fol" data-slip={slipId ? 'open' : 'closed'}>
						<div class="listcol" data-shrunk={shrunk ? '1' : '0'}>
							<nav class="deskrail" aria-label="Sections">
								<div class="rail1">
									<button class="dchip" style={cx(paperCloth)} data-desk="all" aria-current={isInboxSel ? 'true' : undefined} onclick={() => goDesk('all')}>Inbox{#if todoN}<small>{todoN}</small>{/if}</button>
									{#each tops as t (t.id)}
										<button class="dchip" style={cx(clothOf(t.id))} data-desk={t.id} aria-current={deskSel === t.id || deskOf(deskSel)?.parent === t.id ? 'true' : undefined} onclick={() => goDesk(t.id)} {...railDrops(t.id)}>{t.name}{#if sectionCounts.get(t.id)}<small>{sectionCounts.get(t.id)}</small>{/if}</button>
									{/each}
								</div>
								{#if bandSection && topOf(deskSel)}
									{@const top = topOf(deskSel)!}
									<div class="rail2">
										<button class="dchip" style={cx(clothOf(top.id))} data-desk={top.id} aria-current={deskSel === top.id ? 'true' : undefined} onclick={() => goDesk(top.id)} {...railDrops(top.id)}>All {top.name}{#if sectionCounts.get(top.id)}<small>{sectionCounts.get(top.id)}</small>{/if}</button>
										{#each kidsOf(top.id) as k (k.id)}
											<button class="dchip" style={cx(clothOf(k.id))} data-desk={k.id} aria-current={deskSel === k.id ? 'true' : undefined} onclick={() => goDesk(k.id)} {...railDrops(k.id)}>{k.name}{#if sectionCounts.get(k.id)}<small>{sectionCounts.get(k.id)}</small>{/if}</button>
										{/each}
									</div>
								{/if}
							</nav>
							<div bind:this={bandWrapEl}>
								<ShelfBand
									kick={bandKick}
									title={bandTitle}
									clothKey={bandKey}
									vigKey={vig}
									sourcesText={folioText}
									todo={isInboxSel && deskSel === 'all' ? todoN : 0}
									essential={folioEssential}
									showActions={!isInboxSel && !!bandSection}
									onSettings={() => { if (bandSection) settingsSectionId = bandSection.id; }}
								>
									{#if bandSection && deviceById(bandSection.id)}
											<span>On this device — prints in {deskOf(bandSection.parent)?.name ?? 'its section'}</span>
									{/if}
								</ShelfBand>
							</div>
							{#if isInboxSel}
								<div class="itabs" role="tablist" aria-label="Inbox">
									{#each (['all', 'unsorted', 'attention', 'later'] as const) as it (it)}
										{@const n = it === 'all' ? inPaper.length : it === 'unsorted' ? unsortedN : it === 'attention' ? attentionN : laterN}
										<button
											role="tab"
											data-itab={it}
											aria-selected={deskSel === it}
											class:warn={it === 'attention' && n > 0}
											onclick={() => goDesk(it)}
										>{it === 'all' ? 'Everything' : it === 'unsorted' ? 'Unsorted' : it === 'attention' ? 'Needs a look' : 'Later'}<small>{n}</small></button>
									{/each}
								</div>
							{/if}
							<div class="tools">
								<div class="searchrow">
									<button
										class="selall" id="selall"
										role="checkbox"
										aria-checked={selIds.length === 0 ? 'false' : selIds.length >= viewRows.length && viewRows.length > 0 ? 'true' : 'mixed'}
										data-state={selIds.length === 0 ? 'false' : selIds.length >= viewRows.length && viewRows.length > 0 ? 'true' : 'mixed'}
										aria-label="Select all in this view"
										title="Select all"
										disabled={!viewRows.length}
										onclick={selectAllView}
									>{@html IC.check}</button>
									<label class="field">
										<span class="sr">Find a source</span>
										{@html IC.search}
										<input id="q" type="search" autocomplete="off" placeholder="Find a source" bind:value={q} onkeydown={onSearchKey} oninput={() => { const l = rootEl?.querySelector('#list') as HTMLElement | null; if (l) l.scrollTop = 0; }} />
									</label>
									<button class="btn" aria-haspopup="dialog" onclick={(e) => { pop = { kind: 'filters', anchor: e.currentTarget }; }} aria-label="Filters">
										<svg class="i" viewBox="0 0 16 16"><path d="M2.5 4h11M4.5 8h7M6.5 12h3"/></svg>Filters{#if kindFilters.length + tagFilters.length + (attentionOnly ? 1 : 0)}<span class="chip on">{kindFilters.length + tagFilters.length + (attentionOnly ? 1 : 0)}</span>{/if}
									</button>
									<button class="btn quiet" aria-haspopup="menu" onclick={(e) => { pop = { kind: 'sort', anchor: e.currentTarget }; }}>Sort: {SORTS[sort]}</button>
									<span class="grow">
										{#if shrunk}
											<button class="tocrumb" style={cx(bandKey)} tabindex="-1" aria-label="Back to the top of this section" onclick={scrollListTop}><i></i>{bandTitle}</button>
										{/if}
									</span>
									<button class="iconbtn" disabled={!undoTop} title={undoTop ? `Undo: ${undoTop.label}` : 'Nothing to undo'} aria-label={undoTop ? `Undo: ${undoTop.label}` : 'Nothing to undo'} onclick={() => void doUndo()}>{@html IC.undo}</button>
								</div>
								{#if filtered}
									<div class="chips" aria-label="Active filters">
										{#each kindFilters as k (k)}<button class="chip on" aria-label="Remove filter {KIND_LABELS[k] ?? k}" onclick={() => { kindFilters = kindFilters.filter((x) => x !== k); }}>{KIND_LABELS[k] ?? k} {@html IC.x}</button>{/each}
										{#each tagFilters as t (t)}<button class="chip on" aria-label="Remove filter {t}" onclick={() => { tagFilters = tagFilters.filter((x) => x !== t); }}>{t} {@html IC.x}</button>{/each}
										{#if attentionOnly}<button class="chip on" aria-label="Remove filter Needs a look" onclick={() => { attentionOnly = false; }}>Needs a look {@html IC.x}</button>{/if}
									</div>
								{/if}
							</div>
							<SourceList
								rows={viewRows}
								{rowH}
								{deskSel}
								{showPath}
								isInbox={isInboxSel}
								{filtered}
								query={q}
								inPaperCount={inPaper.length}
								deskName={bandTitle}
								selIds={selIds}
								{focusId}
								kbdFocus={kbd}
								slipId={slipId}
								{arriveIds}
								{clothOf}
								{sectionPath}
								laterWhy={(s) => (s.later?.why === 'fix' ? 'Broken · parked to fix later' : 'Saved for later')}
								onFocus={(id) => { focusId = id; }}
								onOpenSlip={openSlip}
								onToggleSlip={(id) => { if (slipId === id) closeSlip(); else openSlip(id); }}
								onToggleSel={toggleSel}
								onRangeSel={rangeSel}
								onSelectAll={selectAllView}
								onClearSel={() => { selIds = []; }}
								onMenu={openMenuFor}
								onMoveRequest={(ids, anchor) => openPicker(anchor, ids)}
								onToggleEssential={(id) => { const s = sourceOf(id); if (s) setTreatment(id, essentialsOf(s) ? null : 'always_feature'); }}
								onDragStart={(ids) => { dragIds = ids; }}
								onAdd={() => { openAdd(); }}
								onClearFilters={() => { q = ''; kindFilters = []; tagFilters = []; attentionOnly = false; }}
								onListScroll={onListScroll}
							/>
							{#if selIds.length}
								<BulkBar
									count={selIds.length}
									allEssential={selIds.every((id) => { const s = sourceOf(id); return s ? essentialsOf(s) : false; })}
									onClear={() => { selIds = []; }}
									onMove={(anchor) => openPicker(anchor, [...selIds])}
									onEssential={() => {
									const ids = [...selIds];
									const on = !ids.every((id) => { const s = sourceOf(id); return s ? essentialsOf(s) : false; });
									const prevs = ids.map((id) => [id, snapChange(sourceOf(id)!)] as const).filter(([id]) => sourceOf(id));
									for (const id of ids) patchSource(id, { treatment: on ? 'always_feature' : null });
									pushUndo(`${on ? 'Made' : 'Took'} ${ids.length} Essential`, 'Essential', async () => {
										let ok = true;
										for (const [id, prev] of prevs) {
											const saved = await callbacks.saveSourceChange(id, prev);
											if (saved) patchSource(id, prev as Partial<SourceRow>);
											else ok = false;
										}
										return ok;
									});
									void (async () => { for (const id of ids) await callbacks.saveSourceChange(id, { treatment: on ? 'always_feature' : null }); })();
									toast([`${on ? 'Made' : 'Took'} `, { b: String(ids.length) }, ' Essential.'], [{ label: 'Undo', run: () => void doUndo() }]);
								}}
								onLabel={(anchor) => openLabelFor(anchor, [...selIds])}
									onRemove={() => removeSources([...selIds])}
								/>
							{/if}
						</div>
						<!-- svelte-ignore a11y_click_events_have_key_events -->
						<div class="slipscrim" role="presentation" onclick={() => { if (mobile) closeSlip(); }}></div>
						{#if slipSource}
							<aside class="slip" aria-label="Source details" tabindex="-1">
								<SourceSlip
									source={slipSource}
									sections={allSections}
									{paperName}
									{clothOf}
									{sectionPath}
									onClose={closeSlip}
									onMove={(anchor) => openPicker(anchor, [slipSource.id])}
									onSetTreatment={(t) => setTreatment(slipSource.id, t)}
									onSetMuted={(m) => setMuted(slipSource.id, m)}
									onSetLater={(on, why) => setLater(slipSource.id, on, why)}
									onRetry={() => void retrySource(slipSource.id)}
									onRemove={() => removeSources([slipSource.id])}
									onAddTag={callbacks.setTags ? (tag) => setTagsLocal(slipSource.id, [...new Set([...slipSource.tags, tag])]) : undefined}
									onRemoveTag={callbacks.setTags ? (tag) => setTagsLocal(slipSource.id, slipSource.tags.filter((x) => x !== tag)) : undefined}
								/>
							</aside>
						{/if}
					</div>
				</section>

				<!-- svelte-ignore a11y_no_noninteractive_element_to_interactive_role -->
				<section id="pane-settings" class="pane" role="tabpanel" aria-labelledby="tab-settings" hidden={tab !== 'settings'}>
					<div class="ps-settings-scroll">
						<DeliveryPane
							bare
							{paperName}
							initialDays={savedDays}
							initialTime={savedTime}
							{timezone}
							clothKey={paperCloth}
							onDirtyChange={(d) => { deliveryDirty = d; }}
							onSave={async (days, time) => {
								const ok = await callbacks.saveSchedule(days, time);
								if (ok) { savedDays = [...days]; savedTime = time; deliveryDirty = false; }
								return ok;
							}}
						/>
						<RoutingPreviewPane
							{preview}
							busy={previewBusy}
							stale={previewStale}
							error={previewError}
							{sections}
							onPreview={() => void runPreview()}
						/>
						<AppearancePane
							bare
							{paperName}
							ap={extras.ap}
							pal={extras.pal}
							text={extras.text}
							hourNow={nowHour}
							onAp={setAp}
							onPal={setPalette}
							onText={setTextSize}
						/>
					</div>
				</section>
			</div>
		</main>

		{#if tab === 'following'}
			<button class="fab" aria-label="Add source" onclick={(e) => { openAdd(e.currentTarget); }}>
				<svg class="i" viewBox="0 0 16 16" stroke-width="2"><path d="M8 3v10M3 8h10"/></svg>
			</button>
		{/if}
	</div>

	{#if addOpen}
		<AddSourceDialog
			open={addOpen}
			{paperName}
			sources={displaySources}
			sections={allSections}
			rules={extras.rules}
			currentSectionId={PSEUDO.includes(deskSel) ? null : deskSel}
			onClose={closeAdd}
			onJump={(id) => { addOpen = false; jumpTo(id); }}
			onJumpSection={(id) => { addOpen = false; goDesk(id); }}
			onAddExisting={(id, deskId) => { addOpen = false; followExisting(id, deskId); }}
			onAddNew={(typed, deskId) => followNew(typed, deskId)}
			onAutoFile={(id, match) => { addOpen = false; followExisting(id, match.params.sectionId, match); }}
		/>
	{/if}

	{#if settingsSection}
		{@const settingsMove = (() => {
			if (deviceById(settingsSection.id)) return { canMoveUp: false, canMoveDown: false };
			const sec = deskOf(settingsSection.id);
			const siblings = orderSectionsForTree(sections).filter((s) => s.parent === (sec?.parent ?? null));
			const at = siblings.findIndex((s) => s.id === settingsSection.id);
			return { canMoveUp: at > 0, canMoveDown: at >= 0 && at < siblings.length - 1 };
		})()}
		<ShelfSettingsPanel
			open={!!settingsSection}
			section={settingsSection}
			{sections}
			sources={displaySources}
			rules={extras.rules.filter((r) => r.sectionId === settingsSection.id)}
			clothKey={clothOf(settingsSection.id)}
			clothOwn={extras.clothByTop[topOf(settingsSection.id)?.id ?? settingsSection.id] ?? null}
			topSectionId={topOf(settingsSection.id)?.id ?? settingsSection.id}
			onClose={() => { settingsSectionId = null; clothPreview = null; clothPreviewTop = null; }}
			onSaveRule={saveRule}
			onDeleteRule={deleteRule}
			onToggleRule={toggleRule}
			onSetCloth={(key) => setCloth(topOf(settingsSection.id)?.id ?? settingsSection.id, key)}
			onLiveCloth={(hex) => { clothPreview = hex; clothPreviewTop = settingsSection ? (topOf(settingsSection.id)?.id ?? null) : null; }}
			onSetRoom={(room) => setRoom(settingsSection.id, room)}
			onSetHidden={(hidden) => setHidden(settingsSection.id, hidden)}
			onMove={deviceById(settingsSection.id) ? undefined : (direction) => moveSection(settingsSection.id, direction)}
			canMoveUp={settingsMove.canMoveUp}
			canMoveDown={settingsMove.canMoveDown}
			isDevice={!!deviceById(settingsSection.id)}
			isReader={!!settingsSection.isReader}
			deviceParentName={deskOf(settingsSection.parent)?.name ?? ''}
			deviceSections={[
				...extras.deviceSections.filter((d) => d.parentId === settingsSection.id),
				...sections.filter((s) => s.isReader && s.parent === settingsSection.id).map((s) => ({ id: s.id, name: s.name, parentId: s.parent ?? '', real: true }))
			]}
			onCreateDeviceSection={(name) => createSubSection(settingsSection.id, name)}
			onRenameDeviceSection={renameSubSection}
			onDeleteDeviceSection={deleteSubSection}
		/>
	{/if}

	{#if pop}
		{#key pop.kind}
		<Popover
			open={true}
			anchorEl={pop.anchor}
			label={pop.kind === 'picker' ? 'Move to…' : pop.kind === 'menu' ? 'Source actions' : pop.kind === 'sort' ? 'Sort sources' : pop.kind === 'filters' ? 'Filters' : 'Add a label'}
			width={pop.kind === 'filters' ? '22rem' : pop.kind === 'menu' ? '15rem' : pop.kind === 'picker' ? '19rem' : undefined}
			scrim={false}
			sheet={true}
			onClose={closePop}
		>
			{#if pop.kind === 'picker'}
				<div class="cmd-in">
					{@html IC.search}
					<input aria-label="Move to…" placeholder="Move to…" autocomplete="off" bind:value={pickerQ} oninput={() => { pickerAct = 0; }}
						onkeydown={(e) => {
							if (e.key === 'ArrowDown') { e.preventDefault(); pickerAct = Math.min(pickerItems.length - 1, pickerAct + 1); }
							else if (e.key === 'ArrowUp') { e.preventDefault(); pickerAct = Math.max(0, pickerAct - 1); }
							else if (e.key === 'Enter') { e.preventDefault(); pickerPick(pickerAct); }
						}} />
				</div>
				<div class="ptree" role="listbox" aria-label="Sections">
					{#each pickerItems as it, i (it.section.id)}
						<button
							role="option"
							aria-selected={i === pickerAct}
							class={i === pickerAct ? 'act' : ''}
							class:l1={!!it.section.parent}
							onclick={() => pickerPick(i)}
						>
							<span>{it.section.name}</span>
							<span class="cur">{pop.ids.length === 1 && effectiveDeskOf(sourceOf(pop.ids[0])!) === it.section.id ? 'Here now' : deviceById(it.section.id) ? 'On this device' : ''}</span>
						</button>
					{/each}
					{#if !pickerItems.length}
						<div class="cmd-hint">No sections match “{pickerQ}”.</div>
					{/if}
				</div>
			{:else if pop.kind === 'menu'}
				{@const s = sourceOf(pop.id)}
				{#if s}
					{@const menuAnchor = pop.anchor}
					{@const menuItems = [
						{ label: 'Open details', run: () => openSlip(s.id) },
						{ label: 'Move…', run: () => openPicker(menuAnchor, [s.id]) },
						{ label: essentialsOf(s) ? 'Take off Essential' : 'Make Essential', run: () => setTreatment(s.id, essentialsOf(s) ? null : 'always_feature') },
						{ label: selIds.includes(s.id) ? 'Deselect' : 'Select', run: () => toggleSel(s.id) },
						{ label: 'Stop following', run: () => removeSources([s.id]) }
					]}
					<div class="ptree" role="menu" onkeydown={menuKeys}>
						{#each menuItems as it (it.label)}
							<button
								role="menuitem"
								onclick={() => {
									if (it.label === 'Move…') { it.run(); return; }
									it.run();
									closePop();
								}}
							>{it.label}</button>
						{/each}
					</div>
				{/if}
			{:else if pop.kind === 'sort'}
				<div class="ptree" role="menu" onkeydown={menuKeys}>
					{#each Object.entries(SORTS) as [k, v] (k)}
						<button role="menuitem" onclick={() => { sort = k as typeof sort; closePop(); }}>{v}<span class="cur">{sort === k ? '✓' : ''}</span></button>
					{/each}
				</div>
			{:else if pop.kind === 'label'}
				<div class="cmd-in">
					{@html IC.tag}
					<input aria-label="Label" placeholder="Label name" autocomplete="off" bind:value={labelQ}
						onkeydown={(e) => { if (e.key === 'Enter') { e.preventDefault(); applyLabel(labelQ); } }} />
				</div>
				<div class="ptree">
					{#each allTags.filter((t) => t.toLowerCase().includes(labelQ.trim().toLowerCase())) as t (t)}
						<button onclick={() => applyLabel(t)}>{t}</button>
					{/each}
					{#if labelQ.trim() && !allTags.some((x) => x.toLowerCase() === labelQ.trim().toLowerCase())}
						<button onclick={() => applyLabel(labelQ)}>New label “{labelQ.trim()}”</button>
					{/if}
				</div>
			{:else if pop.kind === 'filters'}
				<div style="padding:1rem;display:grid;gap:1rem;overflow:auto">
					<div>
						<h4 style="margin:0 0 .5rem;font:600 .6875rem var(--sans);letter-spacing:.13em;text-transform:uppercase;color:var(--muted)">Kind</h4>
						<div class="chips">
							{#each allKinds as k (k)}
								<button class="chip" class:on={kindFilters.includes(k)} aria-pressed={kindFilters.includes(k)} onclick={() => { kindFilters = kindFilters.includes(k) ? kindFilters.filter((x) => x !== k) : [...kindFilters, k]; }}>{KIND_LABELS[k] ?? k}</button>
							{/each}
						</div>
					</div>
					<div>
						<h4 style="margin:0 0 .5rem;font:600 .6875rem var(--sans);letter-spacing:.13em;text-transform:uppercase;color:var(--muted)">Label</h4>
						<div class="chips">
							{#each allTags as t (t)}
								<button class="chip" class:on={tagFilters.includes(t)} aria-pressed={tagFilters.includes(t)} onclick={() => { tagFilters = tagFilters.includes(t) ? tagFilters.filter((x) => x !== t) : [...tagFilters, t]; }}>{t}</button>
							{/each}
							{#if !allTags.length}<span class="note">No labels yet.</span>{/if}
						</div>
					</div>
					<div class="switch">
						<span>Needs a look</span>
						<button class="sw" role="switch" aria-checked={attentionOnly} aria-label="Needs a look only" onclick={() => { attentionOnly = !attentionOnly; }}></button>
					</div>
					<div>
						<button class="btn quiet" onclick={() => { kindFilters = []; tagFilters = []; attentionOnly = false; }}>Clear all</button>
					</div>
				</div>
			{/if}
		</Popover>
		{/key}
	{/if}

	<div class="toasts" aria-live="polite">
		{#each toasts as t (t.id)}
			<div class="toast" role="presentation" onpointerenter={() => toastTimers.get(t.id) && clearTimeout(toastTimers.get(t.id))} onpointerleave={() => { toastTimers.set(t.id, setTimeout(() => { toasts = toasts.filter((x) => x.id !== t.id); }, 8000)); }}>
				<span>{#each t.parts as part, pi (pi)}{#if typeof part === 'string'}{part}{:else}<b>{part.b}</b>{/if}{/each}</span>
				{#if t.actions}
					{#each t.actions as a (a.label)}
						<button onclick={() => { a.run(); toasts = toasts.filter((x) => x.id !== t.id); }}>{a.label}</button>
					{/each}
				{/if}
			</div>
		{/each}
	</div>
</div>
