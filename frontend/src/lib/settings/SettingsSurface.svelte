<script lang="ts">
	import './desk.css';
	import { beforeNavigate } from '$app/navigation';
	import { onMount, untrack } from 'svelte';
	import { buttonClass, inputClass, labelClass } from '#lib';
	import { formatNextEdition, WEEKDAYS } from '../paper/schedule';
	import BackLink from '../nav/BackLink.svelte';
	import {
		CONTENTS_LOOK,
		DYNAMIC,
		DEFAULT_MARGINS,
		DEFAULT_RANK,
		RANK_CHOICES,
		ITEM_KINDS,
		MARGIN_MAX_MM,
		MARGIN_MIN_MM,
		PAGE_CHOICES,
		PAGE_EDGES,
		WINDOWS,
		composable,
		describeLayoutFault,
		pageOf as storedPageOf,
		type Block,
		type Layout,
		type PageMargins,
		type Section
	} from '../paper/layout';
	import {
		blockTitle,
		describeArchive,
		summarizeBlock,
		summarizeSection
	} from '../paper/summary';
	import { splitTags } from '../paper/layout';
	import PaperOutline from './PaperOutline.svelte';
	import BlockGeometry from './BlockGeometry.svelte';
	import { derivedNote } from './blockGeometry';
	import DeskResetDialog from './DeskResetDialog.svelte';
	import DrawnPreview from './DrawnPreview.svelte';
	import SourcePicker from './SourcePicker.svelte';
	import Autocomplete from './Autocomplete.svelte';
	import FillFact from './FillFact.svelte';
	import { createPreview, type PreviewState } from './preview';
	import { ceilingShortfall, pagesAsked, sketchNote } from './fill';
	import { blockId, blockRects, type BlockRect } from './blocks';
	import type { Edition } from '../layout/types';
	import { placedPages } from '../layout/page';
	import type { EditionItem } from '../layout/types';
	import type { DraftCoverage, PaperSettingsData } from './data';

	interface Props {
		/** The paper as the server read it: the draft's starting point. */
		data: PaperSettingsData;
		/** Where a save and a reset are posted, as form data (with JavaScript). */
		saveUrl: string;
		resetUrl: string;
		/**
		 * Where the plain form posts without JavaScript. The page's actions own
		 * that path.
		 */
		formAction?: string;
		resetFormAction?: string;
		/** The section whose controls are open, when the container owns that. */
		openSection?: string | null;
		/** Report an open section change to the container (a URL, or local). */
		onopen?: (key: string | null) => void;
		/** A result the container already has, e.g. a no-JavaScript form post. */
		form?: { action?: string; message?: string } | null;
	}

	let {
		data,
		saveUrl,
		resetUrl,
		formAction = saveUrl,
		resetFormAction = resetUrl,
		openSection: requested = null,
		onopen,
		form = null
	}: Props = $props();

	/**
	 * The saved paper, as a value the surface owns once it starts saving.
	 * `$state.raw` on purpose: a deep proxy cannot be structured-cloned, and a
	 * reload of the draft clones this.
	 */
	let saved = $state.raw(untrack(() => ({
		layout: data.layout,
		schedule: data.schedule
	})));
	let saving = $state(false);
	let resetting = $state(false);
	let settingsArea = $state<'sections' | 'delivery' | 'page'>('sections');
	/** Which bar button opened the open panel, so Escape returns focus to it. */
	let panelOpener = $state<HTMLElement | null>(null);
	function toggleArea(area: 'delivery' | 'page', opener: HTMLElement) {
		settingsArea = settingsArea === area ? 'sections' : area;
		panelOpener = settingsArea === area ? opener : null;
	}
	let folioWidth = $state(310);
	let resizeStart: { x: number; width: number } | null = null;
	function setFolioWidth(width: number) {
		folioWidth = Math.max(280, Math.min(640, Math.round(width)));
		try { localStorage.setItem('paper-desk-folio-width', String(folioWidth)); } catch { /* View preferences are optional. */ }
	}
	function resizeKey(event: KeyboardEvent) {
		if (event.key === 'ArrowLeft') setFolioWidth(folioWidth + 20);
		else if (event.key === 'ArrowRight') setFolioWidth(folioWidth - 20);
		else if (event.key === 'Home') setFolioWidth(280);
		else if (event.key === 'End') setFolioWidth(640);
		else return;
		event.preventDefault();
	}
	let enhanced = $state(false);
	onMount(() => {
		try {
			const savedWidth = Number(localStorage.getItem('paper-desk-folio-width'));
			if (savedWidth >= 280 && savedWidth <= 640) folioWidth = savedWidth;
		} catch { /* Use the default when storage is unavailable. */ }
		enhanced = true;
		function dismiss(event: MouseEvent) {
			const target = event.target;
			if (!(target instanceof Element) || settingsArea === 'sections') return;
			// Every bar button that opens a panel needs the exemption: the click
			// that opens one also reaches this handler, and without it the panel
			// closed in the same tick it opened.
			if (target.closest('.utility-panel, .utility-toggle')) return;
			settingsArea = 'sections';
		}
		function escape(event: KeyboardEvent) {
			if (event.key !== 'Escape' || settingsArea === 'sections') return;
			settingsArea = 'sections';
			panelOpener?.focus();
		}
		document.addEventListener('click', dismiss);
		document.addEventListener('keydown', escape);
		return () => { document.removeEventListener('click', dismiss); document.removeEventListener('keydown', escape); };
	});

	const schedule = $derived(saved.schedule);
	const timezone = $derived(schedule.timezone);

	// The draft the reader edits (TASK-DK0108). It is the single truth the page
	// draws from, so a Discard is one assignment and a dirty state is a
	// comparison, not a per-keystroke flag. It starts from the saved paper once;
	// `reloadDraft` re-reads it after a save.
	let days = $state<number[]>(untrack(() => [...schedule.days]));
	let time = $state(untrack(() => schedule.time));

	/* The page the paper prints on: the size it is set to, and its four margins.
	   It is part of the same draft, so one Save applies the paper and the page
	   together, and Discard returns both. */
	const savedPage = $derived(storedPageOf(saved.layout));
	let page = $state(untrack(() => storedPageOf(saved.layout).page));
	let margins = $state<PageMargins>(untrack(() => ({ ...storedPageOf(saved.layout).margin_mm })));
	/** What a section does with what it cannot fit (ADR-0047). An absent key is
	 *  `strict`, so a paper saved before the choice existed keeps its shape. */
	let overflow = $state<'strict' | 'continue'>(
		untrack(() => (saved.layout as { overflow?: string }).overflow) === 'continue'
			? 'continue'
			: 'strict'
	);
	const chosenPage = $derived(
		PAGE_CHOICES.find((choice) => choice.value === page) ?? PAGE_CHOICES[0]
	);
	/** What is left for type, in millimetres, or null while a box is empty. */
	const contentBox = $derived.by(() => {
		const edges = PAGE_EDGES.map(({ key }) => margins[key]);
		if (!edges.every((value) => Number.isFinite(value))) return null;
		const [top, right, bottom, left] = edges as number[];
		const width = chosenPage.width - left - right;
		const height = chosenPage.height - top - bottom;
		if (width <= 0 || height <= 0) return null;
		return `${width} × ${height} mm`;
	});
	const chosen = $derived(new Set(days));

	// The server merges the draft into the stored layout on save, so a control
	// this page does not offer is carried through untouched. `untrack` says that
	// starting from the saved copy is intended, not a stale read.
	let sections = $state<Section[]>(untrack(() => structuredClone(data.layout.sections)));

	// One save serves the whole surface (TASK-DK0108), so one message does too.
	// A refusal from the fetch path lands in `failure`; the no-JavaScript path
	// arrives as the container's `form` result.
	let failure = $state<string | null>(null);
	const message = $derived(failure ?? (form && 'message' in form ? String(form.message) : null));

	/** Re-read the whole draft from the saved paper (after a save). */
	function reloadDraft() {
		sections = draftOf(saved.layout);
		days = [...saved.schedule.days];
		time = saved.schedule.time;
		page = savedPage.page;
		margins = { ...savedPage.margin_mm };
	}

	/** Re-read only the layout. A Reset replaces the layout, not the schedule. */
	function reloadLayoutDraft() {
		sections = draftOf(saved.layout);
		page = savedPage.page;
		margins = { ...savedPage.margin_mm };
	}

	/**
	 * The draft a save or a reset answers with (ADR-0076). The answer arrives with
	 * it: both writes reply with the `resolved` a read does, so the surface copies
	 * the response rather than keeping an older answer alive. Carrying one was a bug:
	 * a block whose look stopped being predictable kept its old look on screen.
	 */
	function draftOf(layout: Layout): Section[] {
		return structuredClone(layout.sections);
	}

	/** The saved copy, serialized once: the base every comparison uses. */
	const savedLayout = $derived(JSON.stringify(saved.layout.sections));
	const savedSchedule = $derived(
		JSON.stringify({ days: [...saved.schedule.days].sort(), time: saved.schedule.time })
	);

	const layoutDirty = $derived(JSON.stringify(sections) !== savedLayout);
	const scheduleDirty = $derived(
		JSON.stringify({ days: [...days].sort(), time }) !== savedSchedule
	);
	const pageDirty = $derived(
		page !== savedPage.page ||
			PAGE_EDGES.some(({ key }) => margins[key] !== savedPage.margin_mm[key])
	);
	const dirty = $derived(layoutDirty || scheduleDirty || pageDirty);

	/** How many things are unsaved: the schedule, plus each changed section. */
	const changeCount = $derived.by(() => {
		const before = new Map(
			saved.layout.sections.map((one) => [one.key, JSON.stringify(one)])
		);
		const changedSections = sections.filter(
			(one) => before.get(one.key) !== JSON.stringify(one)
		).length;
		const removed = [...before.keys()].filter(
			(key) => !sections.some((one) => one.key === key)
		).length;
		return changedSections + removed + (scheduleDirty ? 1 : 0) + (pageDirty ? 1 : 0);
	});

	/** The same count, in the reader's words, for the one pair of actions they see. */
	const changeLabel = $derived(`${changeCount} ${changeCount === 1 ? 'change' : 'changes'}`);


	/** Back to the last saved paper. */
	function discard() {
		reloadDraft();
	}

	// A refresh, a closed tab and a link out all warn while a draft is unsaved.
	$effect(() => {
		if (!dirty) return;
		const warn = (event: BeforeUnloadEvent) => {
			event.preventDefault();
			event.returnValue = '';
		};
		addEventListener('beforeunload', warn);
		return () => removeEventListener('beforeunload', warn);
	});
	beforeNavigate(({ cancel }) => {
		if (!dirty) return;
		if (!confirm('You have unsaved changes to this paper. Leave without saving?')) cancel();
	});

	// The same range the validator enforces and the design documents (1–24).
	/**
	 * The page budget a reader can pick with one click. Four covers every paper
	 * worth printing; a section that already carries more keeps its number as an
	 * extra stop, so opening this page never silently shrinks a section.
	 */
	/** A look-back label, short enough to sit in a segmented control. */
	function pagesOf(section: Section, index: number): string {
		if (section.pages === DYNAMIC) return index === sections.length - 1 ? DYNAMIC : '1';
		return String(section.pages ?? 1);
	}


	const OVERFLOW_CHOICES = [
		{ value: 'continue' as const, label: 'Print the rest at the back' },
		{ value: 'strict' as const, label: 'Hold them for a later edition' }
	];

	/**
	 * What the tag field offers: the item kinds a source can carry, then the words
	 * the reader has put on a source.
	 *
	 * ADR-0046 dropped the kind *filter* and kept the kinds as a vocabulary, so a
	 * source that a plugin emits articles from arrives tagged `article`. Offering
	 * the four kinds first is how a reader learns the word exists without reading
	 * a manual (TASK-DK0122).
	 */
	const tagOptions = untrack(() => data.tags ?? []);

	const vocabulary = $derived.by(() => {
		const seen = new Map<string, string>();
		for (const kind of ITEM_KINDS) seen.set(kind.toLowerCase(), kind);
		for (const channel of tagOptions) {
			const key = channel.toLowerCase();
			if (!seen.has(key)) seen.set(key, channel);
		}
		return [...seen.values()];
	});

	/** A section's tags as one field: what the input shows and posts. */
	function tagsFieldOf(section: Section): string {
		return (section.feed?.tags ?? []).join(', ');
	}

	/** The committed tags shown as chips under the field. */
	function tagsOf(section: Section): string[] {
		return section.feed?.tags ?? [];
	}

	function setTags(section: Section, raw: string): void {
		section.feed = { ...(section.feed ?? {}), tags: splitTags(raw) };
	}

	// The server counts the entire paper, never just the visible search page.
	let coverage = $state<DraftCoverage | null>(untrack(() => data.coverage ?? null));
	let coverageStatus = $state<'checking' | 'error' | 'ready'>(untrack(() => data.coverage ? 'ready' : 'checking'));
	let coverageRetry = $state(0);
	let coverageVersion = 0;
	let coverageInitial = true;
	$effect(() => {
		if (!enhanced) return;
		void coverageRetry;
		const draft = sections.map((section) => ({
			key: section.key, aliases: [...(section.feed?.aliases ?? [])], tags: [...(section.feed?.tags ?? [])]
		}));
		if (coverageInitial) { coverageInitial = false; if (untrack(() => coverage) !== null) return; }
		const version = ++coverageVersion;
		coverage = null;
		coverageStatus = 'checking';
		const controller = new AbortController();
		const timer = setTimeout(async () => {
			try {
				const response = await fetch(`/papers/${encodeURIComponent(data.slug)}/settings/search/coverage`, {
					method: 'POST', headers: { 'content-type': 'application/json' },
					body: JSON.stringify({ sections: draft }), signal: controller.signal
				});
				if (!response.ok) throw new Error('Coverage unavailable');
				const result: DraftCoverage = await response.json();
				if (version === coverageVersion) { coverage = result; coverageStatus = 'ready'; }
			} catch {
				if (!controller.signal.aborted && version === coverageVersion) { coverage = null; coverageStatus = 'error'; }
			}
		}, 250);
		return () => { clearTimeout(timer); controller.abort(); };
	});

	function windowChoices(section: Section): { value: string; label: string }[] {
		const current = section.window ?? '7d';
		const extra = WINDOWS.some((one) => one.value === current)
			? []
			: [{ value: current, label: current }];
		return [...WINDOWS, ...extra];
	}

	function slug(text: string): string {
		const base = text
			.toLowerCase()
			.replace(/[^a-z0-9]+/g, '-')
			.replace(/^-|-$/g, '');
		return base || 'section';
	}

	function freshKey(title: string): string {
		const base = slug(title);
		let key = base;
		let n = 2;
		while (sections.some((section) => section.key === key)) key = `${base}-${n++}`;
		return key;
	}

	function addSection() {
		const template = data.presets.front_page?.sections?.at(-1);
		if (!template) return;
		// Only the last section may grow with its content, so the section that
		// stops being last gets a fixed budget.
		const last = sections.at(-1);
		if (last && last.pages === DYNAMIC) last.pages = 1;
		const section: Section = { ...structuredClone(template), key: freshKey('new-section'), title: 'New section' };
		section.pages = DYNAMIC;
		sections.push(section);
		// A new section arrives open: the reader's next act is to name it.
		openSection(section.key);
	}

	function removeSection(index: number) {
		if (sections.length === 1) return;
		sections.splice(index, 1);
	}

	function move<T>(list: T[], from: number, to: number) {
		if (to < 0 || to >= list.length) return;
		const [one] = list.splice(from, 1);
		list.splice(to, 0, one);
	}

	function blocksOf(section: Section): Block[] {
		return section.blocks ?? [];
	}
	/**
	 * Give a section a block to print in.
	 *
	 * The shape of a block is in the layout, so a reader who starts a section from
	 * nothing needs one before there is anything to shape. It arrives open, at the
	 * defaults of the preset's first block, because the next act is to give it a
	 * look and a cap.
	 */
	function addBlock(section: Section): void {
		const blocks = (section.blocks ??= []);
		if (blocks.length >= 4) return;
		const template = data.presets.front_page?.sections?.flatMap((one) => one.blocks ?? [])[0];
		const key = freshBlockKey(section, blocks.length + 1);
		const block: Block = template
			? { ...structuredClone(template), key }
			: { key, look: 'auto', max: 5 };
		blocks.push(block);
		openBlocks[section.key] = block.key;
	}
	function freshBlockKey(section: Section, at: number): string {
		const used = new Set(blocksOf(section).map((one) => one.key));
		let key = `block-${at}`;
		let n = at;
		while (used.has(key)) key = `block-${++n}`;
		return key;
	}

	/**
	 * The sections a contents block may name: this one and every section that
	 * prints after it (ADR-0045 §2). A pointer names a page the reader has not
	 * turned to yet, and the save path refuses an earlier one.
	 */
	function laterSections(section: Section): Section[] {
		const at = sections.findIndex((one) => one.key === section.key);
		return at === -1 ? [] : sections.slice(at);
	}

	/** Tick or untick one target. The boxes are in print order, so `from` is too. */
	function toggleFrom(block: Block, key: string, on: boolean): void {
		const from = block.from ?? [];
		block.from = on ? [...from, key] : from.filter((one) => one !== key);
	}

	/**
	 * One transport for both containers (TASK-DK0104): the surface posts the
	 * same form data to a JSON endpoint, so a page and a dialog cannot save
	 * differently. Without JavaScript the form still posts to the page's action,
	 * which is why the markup keeps `method`, `action` and the field names.
	 */
	async function post(url: string, form: HTMLFormElement) {
		const response = await fetch(url, { method: 'POST', body: new FormData(form) });
		let body: unknown = null;
		try {
			body = await response.json();
		} catch {
			body = null;
		}
		if (!response.ok || !body || typeof body !== 'object' || !('ok' in body) || body.ok !== true) {
			const message =
				body && typeof body === 'object' && 'message' in body && typeof body.message === 'string'
					? body.message
					: 'That did not save. Try again.';
			return { ok: false as const, message };
		}
		return { ok: true as const, body };
	}

	async function submit(event: SubmitEvent) {
		const form = event.currentTarget as HTMLFormElement;
		event.preventDefault();
		saving = true;
		failure = null;
		try {
			const result = await post(saveUrl, form);
			if (!result.ok) {
				failure = result.message;
				// A refused page names a field this bar button owns. Leaving the
				// panel closed would name a field the reader cannot see, so a page
				// refusal reopens it and puts the cursor on the first bad margin.
				if (result.message.startsWith('Page:')) {
					settingsArea = 'page';
					panelOpener = document.querySelector<HTMLElement>('[data-testid="page-open"]');
					const bad = form.querySelector<HTMLInputElement>('input[name^="type.margin_mm"]');
					bad?.focus();
				}
				return;
			}
			const body = result.body as { layout?: typeof saved.layout; schedule?: typeof saved.schedule };
			saved = {
				layout: body.layout ?? saved.layout,
				schedule: body.schedule ?? saved.schedule
			};
			reloadDraft();
		} finally {
			saving = false;
		}
	}

	async function submitReset(event: SubmitEvent) {
		const form = event.currentTarget as HTMLFormElement;
		event.preventDefault();
		resetting = true;
		try {
			const result = await post(resetUrl, form);
			if (!result.ok) {
				failure = result.message;
				return;
			}
			const body = result.body as { layout?: typeof saved.layout };
			if (body.layout) saved = { ...saved, layout: body.layout };
			reloadLayoutDraft();
			resetDialog?.close();
		} finally {
			resetting = false;
		}
	}

	/** A page budget is a number or `DYNAMIC`, never the string a select gives. */
	function setPages(section: Section, raw: string) {
		const clean = raw.trim();
		section.pages = clean === '' || clean === DYNAMIC ? DYNAMIC : Number(clean);
	}

	function toggleDay(iso: number, on: boolean) {
		days = on ? [...days, iso].sort((a, b) => a - b) : days.filter((one) => one !== iso);
	}

	function toggleSource(section: Section, alias: string, on: boolean) {
		const current = new Set(section.feed?.aliases ?? []);
		on ? current.add(alias) : current.delete(alias);
		section.feed = { ...(section.feed ?? {}), aliases: [...current] };
	}

	/** What the dirty bar says, in the reader's words. */
	const saveHint = $derived(
		dirty
			? `${changeCount} unsaved ${changeCount === 1 ? 'change' : 'changes'} · applies to the next edition`
			: schedule.next_compose_at
				? `Saved · applies to the edition on ${formatNextEdition(schedule.next_compose_at, timezone)}`
				: 'Saved · no edition is scheduled yet'
	);

	/**
	 * The drawn page (ADR-0043; TASK-DK0104). The controller owns coalescing and
	 * cancellation; the page only says "the draft changed" (see lib/settings/
	 * preview.ts). The first answer is asked for on mount, not on every edit.
	 */
	let preview = $state<PreviewState>({
		status: 'idle',
		mode: 'today',
		section: null,
		edition: null,
		fill: [],
		pageCeiling: null,
		ceilingCuts: 0,
		cutSeen: 0,
		cutWindow: 0,
		ms: null,
		message: null
	});
	let drawn = $state(false);

	/**
	 * The two states the pane can show (the study's view switch, with both of
	 * its states made true). `draft` is the compose of what the reader is
	 * editing; `printed` is the first compose of the page as it loaded, which is
	 * the saved layout, so a reader can see what a change would alter. The
	 * study's staged drawing is not reproduced: a hand-drawn page next to a real
	 * one invites the reader to trust the fake.
	 */
	let showing = $state<'today' | 'fullest' | 'sketch' | 'printed'>('today');
	/**
	 * The section whose room is drawn at full size, or null.
	 *
	 * "How full could this be?" is a question about one section, so it is asked
	 * from that section's folio and not from a switch above the whole paper. The
	 * window and the seen set are off in that view; nothing prints there.
	 */
	let fullestOf = $state<string | null>(null);
	/**
	 * What the proof covers. While a folio is open the reader is editing one
	 * section, so the drawing frames that section's pages at a readable size. The
	 * whole paper is a click away: a section edit does move later sections, and a
	 * reader checking the finished paper should not have to hunt for it.
	 */

	let printed = $state<Edition | null>(null);
	/**
	 * Whether the answer drew no stories at all.
	 *
	 * Read from the edition, not from the fill rows: an empty fill list is a
	 * missing reading, and `[].every(...)` would call a paper with stories empty.
	 */
	const nothingDrawn = $derived(
		preview.status === 'ready' &&
			preview.edition !== null &&
			placedPages(preview.edition).every((one) => one.items.length === 0)
	);
	/**
	 * Why the draft drew nothing, in the reader's words.
	 *
	 * The composer already says which silence this is: an item cut as *seen* has
	 * printed before, so widening the look-back cannot bring it back. Sending a
	 * reader to that setting was the wrong fix on the wrong screen.
	 */
	const emptyReason = $derived.by(() => {
		if (!hasSources) return null;
		if (preview.cutSeen > 0) {
			return 'Everything in this window already printed in an earlier edition. Older stories stay read; widen a look-back only if you want them again.';
		}
		if (preview.cutWindow > 0) {
			return 'Your sources carry nothing this recent. Widen a section’s look-back, or sketch the shape with sample type.';
		}
		return 'Nothing arrived yet. Your sources are quiet, so there is nothing to print.';
	});
	/** Whether the paper has any sources at all, from the page's own coverage read. */
	const hasSources = $derived((coverage?.total ?? 0) > 0);
	/** The draft's page total against the paper's ceiling, or null when it fits. */
	const ceilingNote = $derived(
		ceilingShortfall(pagesAsked(preview.fill), preview.pageCeiling)
	);
	/** What a sketch says when the shape needed more paper than the ceiling allows. */
	const sketchOf = $derived(
		showing === 'sketch' ? sketchNote(pagesAsked(preview.fill), preview.pageCeiling, preview.ceilingCuts) : null
	);
	const fullestTitle = $derived(
		sections.find((one) => one.key === fullestOf)?.title ?? null
	);
	function seeFull(section: Section) {
		fullestOf = section.key;
		showing = 'fullest';
		composer.show('fullest', draftLayout(), section.key);
	}
	function showToday() {
		fullestOf = null;
		shapedFromEmpty = false;
		showing = 'today';
		composer.show('today', draftLayout(), null);
	}
	/**
	 * The page the drawing frames: the section the reader asked to see full, or the
	 * one they are editing. There is no paper-wide framing, because there is no
	 * paper-wide question (TASK-DK0180).
	 */
	const framedPage = $derived.by(() => {
		const key = fullestOf ?? openKey;
		return key ? (pageOf.get(key) ?? null) : null;
	});
	/** What the composer counted for one section, or null before the first answer. */
	function fillOf(section: Section) {
		return preview.fill.find((one) => one.sectionKey === section.key) ?? null;
	}

	// The controller is built once; its name and timezone are the ones the page
	// loaded with, so reading them here is intended (see `untrack` above).
	const composer = createPreview({
		paperName: untrack(() => data.paperName),
		timezone: untrack(() => timezone),
		onstate: (next) => {
			preview = next;
			drawn = next.edition !== null;
			// The first answer is the saved layout, because that is the draft the
			// page loaded with. Keep it: it is the only "as printed" the page can
			// honestly show.
			if (printed === null && next.edition) printed = next.edition;
		},
		send: async (layout, mode, section, signal) => {
			const response = await fetch(`/papers/${encodeURIComponent(data.slug)}/settings/preview`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ layout, mode, section }),
				signal
			});
			if (!response.ok) {
				const body = await response.json().catch(() => null);
				// The API answers a refused draft with `{errors: [{field, code}]}`.
				// Naming the field is the difference between "unavailable" and a
				// reader knowing what to change.
				const fault =
					body && Array.isArray(body.errors) && body.errors[0]
						? describeLayoutFault(body.errors[0])
						: null;
				return {
					ok: false as const,
					message:
						fault ??
						(body && typeof body.message === 'string'
							? body.message
							: 'The preview is unavailable right now.')
				};
			}
			const body = await response.json();
			return { ok: true as const, detail: body, ms: typeof body.ms === 'number' ? body.ms : undefined };
		}
	});

	/**
	 * The page each section opens on, from the preview the composer returned.
	 * A section the draft no longer places has no page yet, so the row falls back
	 * to its order rather than claiming a page the paper does not print.
	 */
	const pageOf = $derived.by(() => {
		const found = new Map<string, string>();
		const edition = preview.edition;
		if (!edition) return found;
		for (const page of placedPages(edition)) {
			if (!found.has(page.sectionKey)) found.set(page.sectionKey, page.key);
		}
		return found;
	});

	/**
	 * The draft as the composer reads it: the whole layout, with this page's
	 * sections and this page's paper. Both halves of the draft go, so a wider
	 * margin moves the drawing instead of waiting for the save.
	 */
	function draftLayout() {
		// `composable` drops the keys schema 3 no longer reads: a paper saved before
		// ADR-0046 still carries `feed.types`, and the compose would be refused for
		// a key nobody reads.
		return composable({
			...data.layout,
			sections,
			overflow,
			type: { ...(data.layout.type as Record<string, unknown>), page, margin_mm: { ...margins } }
		});
	}

	// The drawing follows the draft, debounced. The first compose waits for the
	// page to settle: `drawn` is the only gate, so a reload does not compose twice.
	$effect(() => {
		const draft = draftLayout();
		if (!mounted) return;
		if (!drawn) composer.now(draft);
		else composer.edit(draft);
	});

	let mounted = $state(false);
	$effect(() => {
		mounted = true;
		return () => composer.dispose();
	});

	/**
	 * The section whose controls are open. It lives in the URL, so a link works:
	 * `?section=latest` opens that section on load. With no section named, every
	 * section is closed: the page opens as a list of names, and the reader goes
	 * straight to the section they came to change.
	 */
	/** What the reader just chose, so a click is not waiting on the container. */
	let chosenKey = $state<string | null>(untrack(() => requested ? null : (sections[0]?.key ?? null)));
	const openKey = $derived(
		chosenKey && sections.some((one) => one.key === chosenKey)
			? chosenKey
			: requested
				? // A link to a section this paper no longer has lands on the first one,
					// rather than on a page where nothing answers the click.
					(sections.find((one) => one.key === requested)?.key ?? sections[0]?.key ?? null)
				: null
	);

	/**
	 * The section a question is about: the one the reader asked to see full, else
	 * the one they are editing, else the first. A question always names a section,
	 * because the answer draws the rest of the paper as it prints (TASK-DK0180).
	 */
	const subjectKey = $derived(fullestOf ?? openKey ?? sections[0]?.key ?? null);
	/** Whether the subject has no length, so the drawing used a probe page. */
	/** True when the draft, as it stands, prints no story at all. */
	const todayEmpty = $derived.by(() => {
		const drawn = preview.fill.reduce((sum, one) => sum + one.placed, 0);
		return drawn === 0;
	});
	/**
	 * A settings screen is for shaping a paper, so an empty Today is not an answer
	 * to sit in front of. When the draft prints nothing the pane shows the shape
	 * once, and says why; widening a look-back or adding sources returns to today.
	 */
	let shapedToday = $state(false);
	/**
	 * Whether the shape was shown *because* the day is empty. Kept apart from
	 * `todayEmpty`, which stops being true the moment the sketch answers: the line
	 * has to say why the reader is looking at samples, not what the last drawing
	 * happened to hold.
	 */
	let shapedFromEmpty = $state(false);
	$effect(() => {
		if (shapedToday || showing !== 'today') return;
		if (preview.status !== 'ready' && preview.status !== 'slow') return;
		if (!todayEmpty || !hasSources) return;
		shapedToday = true;
		shapedFromEmpty = true;
		const subject = openKey ?? sections[0]?.key ?? null;
		if (subject) {
			fullestOf = subject;
			showing = 'sketch';
			composer.show('sketch', draftLayout(), subject);
		}
	});
	$effect(() => {
		// A draft that prints again is a paper the reader can look at.
		if (!todayEmpty) shapedToday = false;
	});
	const probedLength = $derived.by(() => {
		const subject = sections.find((one) => one.key === subjectKey);
		return subject ? subject.pages == null : false;
	});
	function showSketch() {
		const subject = subjectKey;
		if (!subject) return;
		fullestOf = subject;
		showing = 'sketch';
		composer.show('sketch', draftLayout(), subject);
	}

	function openSection(key: string | null) {
		chosenKey = key;
		onopen?.(key);
	}

	/** The block the reader selected on the drawing, and its section. */
	let selected = $state<{ id: string; section: string } | null>(null);

	function chooseBlock(rect: BlockRect) {
		settingsArea = 'sections';
		selected = { id: blockId(rect), section: rect.sectionKey };
		openSection(rect.sectionKey);
		// The block the reader pointed at is the one whose controls they want, and
		// its handle is named "edit its look and width", so every part of that
		// opens: the editor, and the look and the width it promises.
		openBlocks[rect.sectionKey] = rect.blockKey ?? '';
		openGeometry[blockId(rect)] = true;
		// The controls for a block sit in its section's editor, so move the
		// reader to them rather than leaving the selection off screen.
		requestAnimationFrame(() => {
			const target = document.getElementById(`block-${rect.sectionKey}-${rect.blockKey ?? ''}`);
			const group = target?.closest('details.folio-group');
			if (group instanceof HTMLDetailsElement) group.open = true;
			(target ?? document.getElementById(`section-${rect.sectionKey}`))?.scrollIntoView({
				block: 'nearest',
				behavior: 'smooth'
			});
		});
	}

	/** A block's name in the reader's words, for the drawing's label. */
	function labelOf(rect: BlockRect): string {
		const section = sections.find((one) => one.key === rect.sectionKey);
		const block = section?.blocks?.find((one) => (rect.blockKey === null ? false : one.key === rect.blockKey));
		return block ? blockTitle(block) : (section?.title ?? 'Block');
	}

	/**
	 * The rows each block really took on the drawing, by `section:block`
	 * (ADR-0044). A block that continues onto a second page adds both boxes,
	 * because the reader is reading the block, not the page.
	 */
	const drawnRows = $derived.by(() => {
		const rows = new Map<string, number>();
		const edition = preview.edition;
		if (!edition) return rows;
		for (const page of placedPages(edition)) {
			for (const rect of blockRects(page)) {
				const id = `${rect.sectionKey}:${rect.blockKey ?? ''}`;
				rows.set(id, (rows.get(id) ?? 0) + rect.rowSpan);
			}
		}
		return rows;
	});

	function rowsOf(section: Section, block: Block): number | null {
		return drawnRows.get(`${section.key}:${block.key}`) ?? null;
	}

	/** How many items the preview drew for a section, or null before it drew. */
	function printedOf(section: Section): number | null {
		const edition = preview.edition;
		if (!edition) return null;
		const known = edition.items.some((item: EditionItem) => item.sectionKey === section.key);
		if (!known) return 0;
		return edition.items.filter((item: EditionItem) => item.sectionKey === section.key).length;
	}

	/**
	 * Which block's controls are open, per section (the study's block rows).
	 *
	 * A section can hold four blocks; drawing every look picker and every prop
	 * row at once filled the column with controls for blocks the reader was not
	 * shaping. One block is open at a time, and none starts open: a section opens
	 * as its list of blocks. `''` means every block is closed.
	 */
	let draggingBlock = $state<{ section: string; index: number } | null>(null);
	let blockAnnouncement = $state('');
	function moveBlock(section: Section, from: number, to: number) {
		const blocks = blocksOf(section);
		if (from === to || to < 0 || to >= blocks.length) return;
		const title = blockTitle(blocks[from]);
		move(blocks, from, to);
		blockAnnouncement = `${title} moved to position ${to + 1} of ${blocks.length}.`;
	}
	function closeBlockMenu(event: MouseEvent) {
		const details = (event.currentTarget as HTMLElement).closest('details');
		if (details) details.open = false;
	}
	let openBlocks = $state<Record<string, string>>({});
	const openBlockOf = (section: Section) => openBlocks[section.key] ?? '';
	function toggleBlock(section: Section, block: Block) {
		const current = openBlockOf(section);
		openBlocks[section.key] = current === block.key ? '' : block.key;
	}
	/**
	 * Which blocks have their look, width and size revealed (ADR-0076). It is
	 * keyed by the block, not by the section, so two blocks on one form open
	 * independently and a save does not close what the reader opened.
	 */
	let openGeometry = $state<Record<string, boolean>>({});
	const geometryOf = (section: Section, block: Block) =>
		openGeometry[`${section.key}:${block.key}`] === true;
	function toggleGeometry(section: Section, block: Block): void {
		const id = `${section.key}:${block.key}`;
		openGeometry[id] = !geometryOf(section, block);
	}

	// Reset asks once, and names what it replaces (TASK-DK0108).
	let resetDialog = $state<HTMLDialogElement | null>(null);
	const sectionCount = $derived(sections.length);
	const blockTotal = $derived(sections.reduce((sum, one) => sum + blocksOf(one).length, 0));
</script>

				{#snippet sectionEditor(section: Section, index: number)}
					<input type="hidden" name="sections.{index}.key" value={section.key} />
					<details class="folio-group" oninvalidcapture={(event) => (event.currentTarget.open = true)}>
						<summary><h3>Source selection</h3><svg class="folio-chevron" aria-hidden="true" viewBox="0 0 16 16"><path d="m4 6 4 4 4-4" /></svg></summary>
					<fieldset class="prop flat tagrow">
						<legend class="k">Tags</legend>
						<div class="tagbox">
							{#if enhanced}
								<Autocomplete id="tags-{section.key}" label="Section {index + 1} tags" kind="tag" slug={data.slug} selected={tagsOf(section)} section={index + 1} onchange={(tag, checked) => setTags(section, (checked ? [...tagsOf(section), tag] : tagsOf(section).filter((one) => one !== tag)).join(', '))} />
								<input type="hidden" name="sections.{index}.tags" value={tagsFieldOf(section)} />
							{:else}
								<input class="tag-field" name="sections.{index}.tags" value={tagsFieldOf(section)} list="paper-tags" placeholder="Add tags, separated by commas" aria-label="Section {index + 1} tags" />
							{/if}
						</div>
					</fieldset>

					<div class="prop flat">
						<span class="k">Add sources</span>
						<SourcePicker
							slug={data.slug}
							sectionKey={section.key}
							{index}
							aliases={section.feed?.aliases ?? []}
							tags={section.feed?.tags ?? []}
							initial={data.sources}
							resolved={data.selectedSources ?? []}
							initialCursor={data.sourceCursor ?? null}
							initialQuery={data.sourceQuery ?? ''}
							onchange={(alias, checked) => toggleSource(section, alias, checked)}
						/>
					</div>

					</details>
					<details class="folio-group" open={blocksOf(section).length === 0} oninvalidcapture={(event) => (event.currentTarget.open = true)}>
						<summary><h3>Layout &amp; appearance</h3><svg class="folio-chevron" aria-hidden="true" viewBox="0 0 16 16"><path d="m4 6 4 4 4-4" /></svg></summary>
						<div>
							{#if blocksOf(section).length === 0}
								<!-- A section with no block had no way to get one: the group that
								     holds the controls was hidden until a block existed. A new
								     section could not be shaped at all. -->
								<p class="block-empty" data-testid="block-empty">
									This section has no block, so nothing can print in it. A block is what
									takes stories and gives them a look.
								</p>
							{/if}
							<ul class="blocks">
								{#each blocksOf(section) as block, at (block.key)}
									<li class="settings-block text-sm" id="block-{section.key}-{block.key}" ondragover={(event) => { if (draggingBlock?.section === section.key) event.preventDefault(); }} ondrop={(event) => { if (draggingBlock?.section === section.key) { event.preventDefault(); moveBlock(section, draggingBlock.index, at); draggingBlock = null; } }}>
										<input
											type="hidden"
											name="sections.{index}.blocks.{at}.key"
											value={block.key}
										/>
										<div class="block-head">
										{#if enhanced}<button type="button" class="block-handle" draggable="true" aria-label="Drag {blockTitle(block)} to reorder" ondragstart={(event) => { draggingBlock = { section: section.key, index: at }; event.dataTransfer?.setData('text/plain', block.key); }} ondragend={() => { draggingBlock = null; }}>⠿</button>{/if}
										<button
											type="button"
											class="block-toggle"
											data-testid="block-open"
											aria-expanded={openBlockOf(section) === block.key}
											aria-controls="block-body-{section.key}-{block.key}"
											onclick={() => toggleBlock(section, block)}
										>
											<span class="block-illustration" data-testid="block-illustration" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
											<span class="block-summary" data-testid="block-summary">
											<strong>{blockTitle(block)}</strong>
											<span class="block-meta">
											{#if blocksOf(section).length > 1}
												{at + 1} of {blocksOf(section).length} ·
											{/if}
											{summarizeBlock(block)}
											{#if rowsOf(section, block) !== null}
												<span class="block-rows" data-testid="block-rows">
													· {rowsOf(section, block)} rows
												</span>
											{/if}
											{#if derivedNote(block)}
												<!-- What the paper prints at, where the reader chose nothing: a
												     settings panel that states the page's own answer, not a question. -->
												<span class="block-derived" data-testid="block-prints-as">
													· {derivedNote(block)}
												</span>
											{/if}
											</span>
											</span>
										</button>
										{#if !enhanced}<span class="block-move">
											<button
												type="button"
												class="arrow"
												disabled={at === 0}
												onclick={() => move(blocksOf(section), at, at - 1)}
												aria-label="Move {blockTitle(block)} up">↑</button
											>
											<button
												type="button"
												class="arrow"
												disabled={at === blocksOf(section).length - 1}
												onclick={() => move(blocksOf(section), at, at + 1)}
												aria-label="Move {blockTitle(block)} down">↓</button
											>
										</span>{:else}
										<details class="block-actions">
											<!-- svelte-ignore a11y_no_redundant_roles: Chromium needs the explicit role for a labelled summary. -->
											<summary role="button" aria-label="Block actions for {blockTitle(block)}">⋯</summary>
											<div class="block-menu">
												<button type="button" disabled={at === 0} onclick={(event) => { closeBlockMenu(event); moveBlock(section, at, at - 1); }}>Move {blockTitle(block)} up</button>
												<button type="button" disabled={at === blocksOf(section).length - 1} onclick={(event) => { closeBlockMenu(event); moveBlock(section, at, at + 1); }}>Move {blockTitle(block)} down</button>
												<button type="button" onclick={(event) => { closeBlockMenu(event); openBlocks[section.key] = block.key; openGeometry[`${section.key}:${block.key}`] = true; }}>Change look</button>
											</div>
										</details>{/if}
										</div>
										<div
											class="block-body"
											id="block-body-{section.key}-{block.key}"
											data-open={openBlockOf(section) === block.key}
										>
										<div class="block-inner">
										<div class="props">
											<BlockGeometry
												{block}
												prefix="sections.{index}.blocks.{at}"
												label={blockTitle(block)}
												open={geometryOf(section, block)}
												ontoggle={() => toggleGeometry(section, block)}
											/>
											<label class="prop">
												<span class="k"
													>{block.look === CONTENTS_LOOK ? 'Pointers' : 'Items'}</span
												>
												<input
													type="number"
													min="1"
													max="30"
													name="sections.{index}.blocks.{at}.max"
													value={block.max ?? 1}
													oninput={(event) => (block.max = Number(event.currentTarget.value))}
													aria-label="{blockTitle(block)} {block.look === CONTENTS_LOOK
														? 'pointers'
														: 'items'}"
												/>
											</label>
										</div>
										{#if block.look !== CONTENTS_LOOK}
										<label class="prop archive">
											<input
												type="checkbox"
												name="sections.{index}.blocks.{at}.allow_archive"
												onchange={(event) =>
													(block.allow_archive = event.currentTarget.checked)}
												class="mt-0.5 accent-(--pp-coffee)"
												aria-describedby="archive-rule-{section.key}-{block.key}"
											/>
											<span>
												<span class="k">Also use the archive</span>
												<span
													id="archive-rule-{section.key}-{block.key}"
													data-testid="archive-rule"
												>
													— {describeArchive(block, section.window)}
												</span>
											</span>
										</label>
										{/if}
									{#if block.look === CONTENTS_LOOK}
										<fieldset
											class="mt-2 border-t border-(--pp-edge-2) pt-1.5"
											data-testid="contents-targets"
										>
											<legend class="sr-only">What the contents point at</legend>
											<p class={labelClass}>Takes stories from</p>
											<p class="text-xs text-(--pp-ink-3)">
												Each story prints here once, with the page it runs on. Only sections at or
												after this one can be named.
											</p>
											<div class="mt-1 flex flex-wrap gap-x-4 gap-y-1">
												{#each laterSections(section) as target (target.key)}
													<label class="flex items-center gap-1.5 text-sm">
														<input
															type="checkbox"
															name="sections.{index}.blocks.{at}.from"
															value={target.key}
															checked={(block.from ?? []).includes(target.key)}
															onchange={(event) =>
																toggleFrom(block, target.key, event.currentTarget.checked)}
															class="accent-(--pp-coffee)"
														/>
														{target.title}
													</label>
												{/each}
											</div>
											<label class="mt-1.5 flex flex-col gap-1">
												<span class="text-xs text-(--pp-ink-3)">
													Only these tags. Separate tags with a comma, e.g. Tech, Local.
												</span>
												<input
													class={inputClass}
													name="sections.{index}.blocks.{at}.tags"
													value={(block.tags ?? []).join(', ')}
													list="paper-tags"
													placeholder="e.g. Tech, Local"
													autocomplete="off"
													aria-label="{blockTitle(block)} tags"
													oninput={(event) =>
														(block.tags = splitTags(event.currentTarget.value))}
												/>
											</label>
										</fieldset>
									{/if}
										</div>
										</div>
									</li>
								{/each}
							</ul>
							{#if blocksOf(section).length < 4}
								<button
									type="button"
									class="add-block"
									data-testid="block-add"
									onclick={() => addBlock(section)}
								>
									{blocksOf(section).length === 0 ? 'Add a block' : 'Add another block'}
								</button>
							{/if}
							<p class="sr-only" role="status">{blockAnnouncement}</p>
						</div>
						</details>
					<details class="folio-group quantity-group" oninvalidcapture={(event) => (event.currentTarget.open = true)}>
						<summary><h3>Length and look-back</h3><svg class="folio-chevron" aria-hidden="true" viewBox="0 0 16 16"><path d="m4 6 4 4 4-4" /></svg></summary>
					<label class="prop">
						<span class="k">Title</span>
						<input
							class={inputClass}
							name="sections.{index}.title"
							bind:value={section.title}
							required
							maxlength="60"
							aria-label="Section {index + 1} title"
						/>
					</label>
					<div class="props">
						<div class="prop">
							<span class="k">Max length</span>
							<span class="length">
								<input
									class="length-field"
									type="text"
									inputmode="numeric"
									name="sections.{index}.pages"
									value={pagesOf(section, index) === DYNAMIC ? '' : pagesOf(section, index)}
									placeholder="auto"
									maxlength="2"
									aria-label="Section {index + 1} max length in pages"
									aria-describedby="length-hint-{section.key}"
									oninput={(event) => setPages(section, event.currentTarget.value)}
								/>
								<span class="unit"
									>{pagesOf(section, index) === '1' ? 'page' : 'pages'}</span
								>
							</span>
						</div>
						<p class="hintrow length-hint" id="length-hint-{section.key}">
							{#if index === sections.length - 1}
								Leave blank to grow with stories.
							{:else}
								Unused space goes to later sections.
							{/if}
						</p>

						<div class="prop">
							<span class="k">Look back</span>
							<fieldset class="seg" aria-label="Section {index + 1} look back">
								{#each windowChoices(section) as one (one.value)}
									<label class="seg-opt">
										<input
											type="radio"
											name="sections.{index}.window"
											value={one.value}
											checked={section.window === one.value}
											onchange={() => (section.window = one.value)}
										/>
										<span>{one.label}</span>
									</label>
								{/each}
							</fieldset>
						</div>
					</div>
					<div class="props story-order">
						<div class="prop">
							<span class="k">Order</span>
							<fieldset class="seg" aria-label="Section {index + 1} story order">
								{#each RANK_CHOICES as choice (choice.value)}
									<label class="seg-opt">
										<input
											type="radio"
											name="sections.{index}.rank"
											value={choice.value}
											checked={(section.rank ?? DEFAULT_RANK) === choice.value}
											onchange={() => (section.rank = choice.value)}
										/>
										<span>{choice.label}</span>
									</label>
								{/each}
							</fieldset>
						</div>
						<p class="hintrow" data-testid="rank-hint">
							{RANK_CHOICES.find((one) => one.value === (section.rank ?? DEFAULT_RANK))?.hint}
						</p>
						<label class="prop">
							<span class="k">When quiet</span>
							<input
								class={inputClass}
								name="sections.{index}.empty"
								value={section.empty ?? ''}
								placeholder="Nothing new today."
								maxlength="120"
								aria-label="Section {index + 1} sentence for a quiet day"
								oninput={(event) => (section.empty = event.currentTarget.value)}
							/>
						</label>
						<p class="hintrow">
							The line prints instead of the section when its sources have nothing new.
						</p>
					</div>

					</details>
				{/snippet}
	{#snippet pageFields()}
		<fieldset class="page-sizes">
			<legend>Paper</legend>
				{#each PAGE_CHOICES as choice (choice.value)}
					<label class="page-size" class:is-chosen={page === choice.value}>
						<input type="radio" name="type.page" value={choice.value} bind:group={page} />
						<span
							class="page-sheet"
							aria-hidden="true"
							style="aspect-ratio: {choice.width} / {choice.height}"
						></span>
						<span class="page-size-text">
							<strong>{choice.label}</strong>
							<small>{choice.width} × {choice.height} mm</small>
						</span>
					</label>
				{/each}
			</fieldset>
			<div class="page-margins">
				<p class="page-margins-head">Margins, in millimetres</p>
				<div class="margin-row">
					{#each PAGE_EDGES as edge (edge.key)}
						<label class="margin-box">
							<span>{edge.label}</span>
							<input
								type="number"
								name="type.margin_mm.{edge.key}"
								inputmode="numeric"
								step="1"
								aria-label="{edge.label} margin"
								bind:value={margins[edge.key]}
							/>
						</label>
					{/each}
					<button
						type="button"
						class="linkish"
						data-testid="page-margins-reset"
						onclick={() => (margins = { ...DEFAULT_MARGINS })}>Default</button
					>
				</div>
				<p class="page-note">
					{contentBox
						? `Every page sets type in ${contentBox}, between ${MARGIN_MIN_MM} and ${MARGIN_MAX_MM} mm of margin.`
						: `Margins print from ${MARGIN_MIN_MM} to ${MARGIN_MAX_MM} mm.`}
				</p>
			</div>
			<div class="page-overflow">
				<p class="page-margins-head">When a section is full</p>
				<fieldset class="overflow-choices">
					<legend class="sr-only"
						>What a full section does with the stories it cannot fit</legend
					>
					{#each OVERFLOW_CHOICES as choice (choice.value)}
						<label class="overflow-choice" class:is-chosen={overflow === choice.value}>
							<input
								type="radio"
								name="overflow"
								value={choice.value}
								checked={overflow === choice.value}
								onchange={() => (overflow = choice.value)}
							/>
							<span>{choice.label}</span>
						</label>
					{/each}
				</fieldset>
				<p class="page-note">
					{overflow === 'continue'
						? 'The extra stories print at the back of the paper, in pages the rest of it did not use.'
						: 'The extra stories wait for a later edition and show up in what was left out.'}
				</p>
			</div>
		{#if enhanced}
			<button
				type="button"
				class="reset-link page-reset"
				onclick={() => resetDialog?.showModal()}>Restore default layout…</button
			>
		{/if}
	{/snippet}
	{#snippet pageReadout()}
		<p class="page-shape" data-testid="page-shape"
			>{chosenPage.label}{contentBox ? ` · ${contentBox} of type` : ''}</p>
	{/snippet}


<div class="settings-sheet text-(--pp-ink)" style:--folio-width="{folioWidth}px">
	{#each sections as section, index (section.key)}
		<form id="source-search-{index}" method="GET">
			<input type="hidden" name="section" value={section.key} />
		</form>
	{/each}
	<form method="POST" action={formAction} data-testid="settings-form" onsubmit={submit}>
		<header class="workbar">
			<BackLink class="workbar-back" href="/home" label="Home" />
			<h1><span>Paper settings</span><strong>{data.paperName}</strong></h1>
			<div class="workbar-tools">
				<div class="save-pair" data-testid="save-actions">
					{#if enhanced && dirty}
						<!-- One word on the quiet action, one on the primary. The count lives
						     in the live region: a reader who can see the bar does not need to
						     read "2 changes" twice, and a reader who cannot is told once. -->
						<button type="button" class="discard-link" onclick={discard}>Discard</button>
					{/if}
					<button class="save-button" disabled={saving}>
						{saving ? 'Saving…' : 'Save changes'}
					</button>
				</div>
				{#if enhanced}
					<button type="button" class="schedule-button utility-toggle" aria-label="Delivery" aria-expanded={settingsArea === 'delivery'} onclick={(event) => toggleArea('delivery', event.currentTarget)}>
						<svg class="delivery-bag" viewBox="0 0 32 32" aria-hidden="true"><path d="M9 12 12 5h11l-2 9" fill="var(--pp-paper)" stroke="var(--pp-ink-2)" stroke-width="1.4"/><path d="M14 8h7M13 10h5" stroke="var(--pp-mark)"/><path d="m6 13 5-2 15 4-3 12-17-3z" fill="var(--pp-mark-2)" stroke="var(--pp-ink-2)" stroke-width="1.4"/><path d="M9 13q3 5 15 3M8 13l-1-3" fill="none" stroke="var(--pp-ink-2)" stroke-width="1.4"/></svg>
						<span>Delivery · {time}</span>
					</button>
					<button type="button" class="page-button utility-toggle" aria-label="Paper size and margins" aria-expanded={settingsArea === 'page'} onclick={(event) => toggleArea('page', event.currentTarget)} data-testid="page-open">
						<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M8 4h12l5 5v19H8z" fill="var(--pp-paper)" stroke="var(--pp-ink-2)" stroke-width="1.4"/><path d="M20 4v6h5" fill="none" stroke="var(--pp-ink-2)" stroke-width="1.4"/><path d="M11 14h11M11 18h11M11 22h7" stroke="var(--pp-mark)" stroke-width="1.4"/></svg>
						<span><span class="page-label">The page · </span>{chosenPage.label}</span>
					</button>
				{/if}
				<!-- One save, one dirty state: the count lives on the two actions it belongs
				     to, so no separate bar has to carry it. The format is never disabled, so
				     the button submits without JavaScript too. -->
			</div>
			<!-- The live region stays even though the bar is gone: it is the one place a
			     reader who cannot see a button change is told what happened. -->
			<p class="save-hint sr-only" role="status" data-testid="save-hint" data-dirty={dirty}>{saveHint}</p>
		</header>

	<div class="surface">
	<aside class="drawing" aria-label="The paper, drawn">
		<h2 class="preview-title">Your paper</h2>
		{#snippet proofControls()}
		<div class="panehead">
			<div class="seg" role="group" aria-label="What this page shows">
				<button
					type="button"
					aria-pressed={showing !== 'printed'}
					onclick={showToday}
					data-testid="pane-draft">Today</button
				>
				<button
					type="button"
					aria-pressed={showing === 'printed'}
					onclick={() => (showing = 'printed')}
					disabled={printed === null}
					data-testid="pane-printed">As printed</button
				>
			</div>
			<p class="panehint sr-only">
				{showing === 'printed'
					? 'The paper as it stands now.'
					: showing === 'fullest'
						? 'One section with the window and the seen items switched off.'
						: 'What the next edition would print.'}
			</p>
		</div>
		<!-- The room a section has is a question about that section, so the view that
		     answers it is entered from the section's own folio, and says here what it
		     is showing. A tab above the paper claimed the paper had four truths; it has
		     two, and a reader has one of them. -->
		{#if showing === 'fullest'}
			<p class="mode-note" data-testid="mode-note" data-mode="fullest">
				<span>
					{#if fullestTitle}{fullestTitle} at full size.{:else}A section at full size.{/if}
					Nothing you have read is left out, and unspent sheets stay blank.
					{#if preview.ceilingCuts > 0}
						<span data-testid="ceiling-note"
							>The paper stops at {preview.pageCeiling} pages, {preview.ceilingCuts}
							{preview.ceilingCuts === 1 ? 'story' : 'stories'} short — give a section a
							length to see it whole.</span
						>
					{/if}
				</span>
				<button type="button" class="mode-back" onclick={showToday} data-testid="mode-back"
					>Back to what prints</button
				>
			</p>
		{:else if showing === 'sketch'}
			<p class="mode-note" data-testid="mode-note" data-mode="sketch">
				<span>
					{#if shapedFromEmpty}Today prints nothing, so this is the shape.{:else}The shape with sample type.{/if}
					Sample type sits at the size each block would print; nothing here is a story.
					{#if probedLength}
						<span data-testid="probe-note"
							>No length set, so one page — give it a length to see it whole.</span
						>
					{/if}
				</span>
				<button type="button" class="mode-back" onclick={showToday} data-testid="mode-back"
					>Back to what prints</button
				>
			</p>
		{/if}
		{/snippet}
		<DrawnPreview
			controls={proofControls}
			edition={showing === 'printed' ? printed : preview.edition}
			status={preview.status}
			message={preview.message}
			paperName={data.paperName}
			fill={preview.fill}
			fullest={showing === 'fullest'}
			focusPage={framedPage}
			onSketch={nothingDrawn ? showSketch : null}
			emptyHint={emptyReason}
			activeId={selected?.id ?? null}
			{labelOf}
			onselect={chooseBlock}
		/>
	</aside>
	<div class="draft">
	<dialog open={!enhanced || settingsArea === 'delivery'} class="delivery-panel utility-panel" aria-label="Delivery" oncancel={(event) => { event.preventDefault(); settingsArea = 'sections'; }}>
		<div class="delivery-art" aria-hidden="true">
			<span>A paper,<br />right on time.</span>
			<svg viewBox="0 0 250 150">
				<g fill="none" stroke="var(--pp-ink)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
					<path class="delivery-wind" d="M5 61h22m-16 10h14" stroke="var(--pp-mark)" />
					<g class="delivery-wheel" style="transform-origin: 50px 112px"><circle cx="50" cy="112" r="31"/><path d="M50 83v58m-29-29h58" stroke-width="1" /></g>
					<g class="delivery-wheel" style="transform-origin: 196px 112px"><circle cx="196" cy="112" r="31"/><path d="M196 83v58m-29-29h58" stroke-width="1" /></g>
					<path d="M50 112h54L94 64l-44 48m44-48h76l-66 48m66-48 26 48m-26-48-4-14 18-2M84 60h20"/>
					<g class="delivery-rider">
						<path class="delivery-leg" d="m96 58 20 34-10 28" stroke-width="8"/>
						<path d="m96 58 40-30" stroke="var(--pp-mark)" stroke-width="14"/><path d="m98 50-18 10 8 24 22-8z" fill="var(--pp-ink-2)"/><circle cx="148" cy="16" r="11" fill="var(--pp-deep)"/><path d="M136 12q11-14 23-1l9 2-32 2z" fill="var(--pp-ink)"/><path d="m136 30 20 12 12 8" stroke="var(--pp-mark)" stroke-width="7"/><circle cx="170" cy="50" r="4" fill="var(--pp-deep)"/>
					</g>
				</g>
			</svg>
		</div>
		<p class="route-label">Delivery route</p>
		<div class="days" role="group" aria-label="Days this paper prints">
			{#each WEEKDAYS as day (day.iso)}
				<label class="day-pick">
					<input type="checkbox" name="day" value={day.iso} checked={chosen.has(day.iso)} onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)} />
					<abbr title={day.long}>{day.short}</abbr><span class="route-stop" aria-hidden="true"></span>
				</label>
			{/each}
		</div>
		<p class="route-key"><span>●</span> A delivery stop <span>○</span> Day off</p>
		<label class="timerow">Press runs at <input type="time" name="time" required bind:value={time} step="60" oninvalid={() => (settingsArea = 'delivery')} /></label>
		{#if enhanced}<button type="button" class="utility-done" onclick={() => (settingsArea = 'sections')}>All set <span aria-hidden="true">→</span></button>{/if}
	</dialog>

	<!-- The page is a paper-level utility like delivery, so it lives behind a
	     button in the bar instead of inside a section's folio: one place per noun.
	     One element renders the fields in both worlds: with JavaScript the bar
	     button floats the panel (`.utility-panel`), and without it the same fields
	     sit in the rail, in flow, already open. Two copies of a radio group would
	     share one `name`, and the second copy would win the checked state. -->
	<section
		class="page-panel"
		class:utility-panel={enhanced}
		aria-label="Paper size and margins"
		data-testid="page-settings"
		data-open={settingsArea === 'page' ? 'true' : undefined}
	>
		<div class="page-panel-body">
			<h2>The paper</h2>
			{@render pageReadout()}
			{@render pageFields()}
		</div>
		{#if enhanced}<button type="button" class="utility-done" onclick={() => (settingsArea = 'sections')}>All set <span aria-hidden="true">→</span></button>{/if}
	</section>

	<datalist id="paper-tags">
		{#each vocabulary as tag (tag)}<option value={tag}></option>{/each}
	</datalist>


	<section aria-label="Sections">
		<div class="rail-heading">
			<h2 class="rail-title">Sections<span class="rail-count">{String(sections.length).padStart(2, '0')}</span></h2>
			<button type="button" class="add-section" aria-label="Add a section" title="Add section" onclick={addSection}>＋</button>
		</div>
		<!-- One sentence says what the whole paper will do, before any control
		     (the study's `.outcome`). The region keeps the name `Layout` so the
		     page still has one landmark for the composer. -->
		<p class="outcome" data-testid="coverage">
			{#if coverage}
				<span class="sr-only"><strong>{coverage.routed}</strong> of <strong>{coverage.total}</strong> sources print in
				a section, over {blockTotal} blocks.</span>
				{#if coverage.silent}
					<span class="warn">
						{coverage.silent}
						{coverage.silent === 1 ? 'source is' : 'sources are'} in no section, so
						{coverage.silent === 1 ? 'it' : 'they'} will not print. Give
						{coverage.silent === 1 ? 'it' : 'them'} a tag on the
						<a href="/sources">sources page</a>, or leave a section open to every source.
					</span>
				{/if}
			{:else if coverageStatus === 'error'}
				<span>Source coverage is unavailable. </span><button type="button" class="reset-link" onclick={() => coverageRetry++}>Retry coverage</button>
			{:else if enhanced}
				<span>Checking source coverage…</span>
			{:else}
				<span>Source coverage is unavailable.</span>
			{/if}
		</p>

		{#if ceilingNote}
			<!-- The ceiling is a paper fact, so it is said where the paper's sections
			     are listed: no compose, no wait, and true while the reader types. -->
			<p class="warn ceiling-line" data-testid="ceiling-line">
				Your sections ask for <strong>{ceilingNote.asked} pages</strong>. The paper
				holds {ceilingNote.ceiling}. Stories past the last page will not print:
				lower a section's length to keep them.
			</p>
		{/if}
		<div data-testid="layout-form" class="panel">
			<PaperOutline
				{sections}
				{openKey}
				sentence={(section, index) => summarizeSection(section, coverage?.sections[index] ?? null)}
				printed={printedOf}
				startsOn={(section) => pageOf.get(section.key) ?? null}
				onopen={openSection}
				onmove={(index, to) => move(sections, index, to)}
				onremove={removeSection}
				editor={sectionEditor}
				inlineEditor={!enhanced}
			/>
		</div>
	</section>

	</div>
	{#if enhanced}
		<!-- A focusable separator follows the ARIA window splitter pattern. -->
		<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
		<div class="folio-divider" role="separator" aria-label="Resize section editor" aria-controls={openKey ? `section-${openKey}` : undefined} aria-orientation="vertical" aria-valuemin="280" aria-valuemax="640" aria-valuenow={folioWidth} tabindex="0"
			onkeydown={resizeKey}
			onpointerdown={(event) => { resizeStart = { x: event.clientX, width: folioWidth }; event.currentTarget.setPointerCapture(event.pointerId); }}
			onpointermove={(event) => { if (resizeStart) setFolioWidth(resizeStart.width + resizeStart.x - event.clientX); }}
			onpointerup={() => (resizeStart = null)} onpointercancel={() => (resizeStart = null)}></div>
		{#each sections as section, index (section.key)}
			<aside class="folio" id="section-{section.key}" data-testid="section-folio" hidden={openKey !== section.key} aria-label="Edit {section.title}">
				<div class="folio-heading">
					<div><p>Section {index + 1} of {sections.length}</p><h2>{section.title}</h2></div>
				</div>
				<p class="folio-intro">Shape what appears on these pages.</p>
				<FillFact
					fill={fillOf(section)}
					{section}
					showing={showing === 'fullest' && fullestOf === section.key}
					onsee={() => seeFull(section)}
				/>
				{@render sectionEditor(section, index)}
			</aside>
		{/each}
		{#if !openKey}<aside class="folio folio-empty"><p class="folio-eyebrow">The editor’s folio</p><h2>Choose a section</h2><p>Pick a section from the outline to shape what appears in your paper.</p></aside>{/if}
	{/if}
	</div>

		{#if message}
			<p role="alert" class="mt-3 text-sm text-(--pp-red)" data-testid="settings-error">{message}</p>
		{/if}

	</form>

	<DeskResetDialog
		onready={(element) => (resetDialog = element)}
		action={resetFormAction}
		{sectionCount}
		{blockTotal}
		{resetting}
		{buttonClass}
		onsubmit={submitReset}
	/>
</div>

<style>
	/* The block row's second line: what the paper prints at where the reader chose
	   nothing (ADR-0076). Its own line, so it never reads as another count. */
	.block-derived {
		display: block;
		color: var(--pp-ink-3);
		font-size: 0.74rem;
	}
</style>
