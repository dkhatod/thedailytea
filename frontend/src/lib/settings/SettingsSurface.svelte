<script lang="ts">
	import { beforeNavigate } from '$app/navigation';
	import { untrack } from 'svelte';
	import { buttonClass, inputClass, labelClass } from '#lib';
	import { formatNextEdition, summarizeDays, WEEKDAYS } from '../paper/schedule';
	import {
		CONTENTS_LOOK,
		DYNAMIC,
		DEFAULT_MARGINS,
		HEIGHT_CHOICES,
		ITEM_KINDS,
		MARGIN_MAX_MM,
		MARGIN_MIN_MM,
		PAGE_CHOICES,
		PAGE_EDGES,
		SIZED_LOOKS,
		WIDTH_CHOICES,
		WINDOWS,
		composable,
		describeLayoutFault,
		pageOf as storedPageOf,
		type Block,
		type PageMargins,
		type Section
	} from '../paper/layout';
	import { coverageOf, describeReach, groupSources, tagReach } from '../paper/coverage';
	import {
		blockTitle,
		describeArchive,
		summarizeBlock,
		summarizeSection
	} from '../paper/summary';
	import { splitTags } from '../paper/layout';
	import PaperOutline from './PaperOutline.svelte';
	import LookPicker from './LookPicker.svelte';
	import SpanPicker from './SpanPicker.svelte';
	import DrawnPreview from './DrawnPreview.svelte';
	import { createPreview, type PreviewState } from './preview';
	import { blockId, blockRects, type BlockRect } from './blocks';
	import { blockCap, fillLine as describeFill } from './fill';
	import type { Edition } from '../layout/types';
	import { placedPages } from '../layout/page';
	import type { EditionItem } from '../layout/types';
	import type { PaperSettingsData, SourceChoice } from './data';

	interface Props {
		/** The paper as the server read it: the draft's starting point. */
		data: PaperSettingsData;
		/** Where a save and a reset are posted, as form data (with JavaScript). */
		saveUrl: string;
		resetUrl: string;
		/**
		 * Where the plain form posts without JavaScript. The page's actions own
		 * that path; a dialog never reaches it, because a dialog needs script to
		 * open at all.
		 */
		formAction?: string;
		resetFormAction?: string;
		/** `dialog` drops the page furniture: no back link, no title block. */
		variant?: 'page' | 'dialog';
		/** The section whose controls are open, when the container owns that. */
		openSection?: string | null;
		/** Report an open section change to the container (a URL, or local). */
		onopen?: (key: string | null) => void;
		/** Close the surface. Only a dialog passes this. */
		onclose?: () => void;
		/** A result the container already has, e.g. a no-JavaScript form post. */
		form?: { action?: string; message?: string } | null;
	}

	let {
		data,
		saveUrl,
		resetUrl,
		formAction = saveUrl,
		resetFormAction = resetUrl,
		variant = 'page',
		openSection: requested = null,
		onopen,
		onclose,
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
	/** The page controls are folded like a block's: the summary says the page. */
	let openPage = $state(false);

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
	const marginsLine = $derived(
		PAGE_EDGES.map(({ key }) => margins[key]).some((value) => !Number.isFinite(value))
			? 'Margins need a number'
			: `Margins ${margins.top} / ${margins.right} / ${margins.bottom} / ${margins.left} mm`
	);
	const chosen = $derived(new Set(days));

	/* One text node, so the line reads as a sentence to a screen reader and to
	   anything that matches it as text. */
	const pressLine = $derived(`${summarizeDays(days)} at ${time}, ${timezone} time.`);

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
		sections = structuredClone(saved.layout.sections);
		days = [...saved.schedule.days];
		time = saved.schedule.time;
		page = savedPage.page;
		margins = { ...savedPage.margin_mm };
	}

	/** Re-read only the layout. A Reset replaces the layout, not the schedule. */
	function reloadLayoutDraft() {
		sections = structuredClone(saved.layout.sections);
		page = savedPage.page;
		margins = { ...savedPage.margin_mm };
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
	const vocabulary = $derived.by(() => {
		const seen = new Map<string, string>();
		for (const kind of ITEM_KINDS) seen.set(kind.toLowerCase(), kind);
		for (const source of data.sources) {
			for (const channel of source.channels ?? []) {
				const key = channel.toLowerCase();
				if (!seen.has(key)) seen.set(key, channel);
			}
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

	/** A per-section source search: at hundreds of sources a flat list is noise. */
	let queries = $state<Record<string, string>>({});


	/**
	 * What the draft actually lets print. The composer's rule, live: a source no
	 * section selects never prints, and at thousands of sources that silence is
	 * the failure mode (TASK-DK0102).
	 */
	const coverage = $derived(
		coverageOf(
			sections,
			data.sources.map((source) => ({ alias: source.alias, channels: source.channels ?? [] }))
		)
	);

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
		edition: null,
		fill: [],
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
	let printed = $state<Edition | null>(null);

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
		send: async (layout, mode, signal) => {
			const response = await fetch(`/papers/${encodeURIComponent(data.slug)}/settings/preview`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ layout, mode }),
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
	 * How full the section the reader is looking at came out, in one sentence.
	 *
	 * This is the answer to "is it quiet or is it broken": the page count says
	 * what the section spent of its allowance, and the item count says what its
	 * sources actually held. In Fullest the window is off, so the count is
	 * everything the sources hold (ADR-0047).
	 */
	const fillLine = $derived.by(() => {
		if (showing === 'printed') return null;
		const key = selected?.section ?? null;
		const row =
			(key ? preview.fill.find((one) => one.sectionKey === key) : null) ?? preview.fill[0] ?? null;
		if (!row) return null;
		// The blocks' own caps bind before the page allowance does, so a section
		// with ten pages can still stop at five stories (`fill.ts`).
		const section = sections.find((one) => one.key === row.sectionKey);
		return describeFill(row, showing, blockCap(section?.blocks));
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
	let chosenKey = $state<string | null>(null);
	const openKey = $derived(
		chosenKey && sections.some((one) => one.key === chosenKey)
			? chosenKey
			: requested
				? // A link to a section this paper no longer has lands on the first one,
					// rather than on a page where nothing answers the click.
					(sections.find((one) => one.key === requested)?.key ?? sections[0]?.key ?? null)
				: null
	);

	function openSection(key: string | null) {
		chosenKey = key;
		onopen?.(key);
	}

	/** The block the reader selected on the drawing, and its section. */
	let selected = $state<{ id: string; section: string } | null>(null);

	function chooseBlock(rect: BlockRect) {
		selected = { id: blockId(rect), section: rect.sectionKey };
		openSection(rect.sectionKey);
		// The block the reader pointed at is the one whose controls they want.
		openBlocks[rect.sectionKey] = rect.blockKey ?? '';
		// The controls for a block sit in its section's editor, so move the
		// reader to them rather than leaving the selection off screen.
		requestAnimationFrame(() => {
			const target = document.getElementById(`block-${rect.sectionKey}-${rect.blockKey ?? ''}`);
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
	let openBlocks = $state<Record<string, string>>({});
	const openBlockOf = (section: Section) => openBlocks[section.key] ?? '';
	function toggleBlock(section: Section, block: Block) {
		const current = openBlockOf(section);
		openBlocks[section.key] = current === block.key ? '' : block.key;
	}

	// Reset asks once, and names what it replaces (TASK-DK0108).
	let resetDialog = $state<HTMLDialogElement | null>(null);
	const sectionCount = $derived(sections.length);
	const blockTotal = $derived(sections.reduce((sum, one) => sum + blocksOf(one).length, 0));
</script>

<div class="settings-sheet text-(--pp-ink)" data-variant={variant}>
	<form method="POST" action={formAction} data-testid="settings-form" onsubmit={submit}>
	{#if variant === 'page'}
		<!-- The paper's name is already in the app's masthead, so this header is
		     the press-room strip the study gives it, without repeating the name. -->
		<header class="phead">
			<div class="phead-row">
				<div>
					<p class="kicker">Press room</p>
					<p class="psub">
						<span class="pname">{data.paperName}</span> · {pressLine}
					</p>
				</div>
				<div class="phead-side">
					<p class="next" role="status" data-testid="next-edition">
						{#if schedule.next_compose_at}
							Next edition: <b>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</b>
						{:else}
							No edition scheduled
						{/if}
					</p>
					<div class="days" role="group" aria-label="Days this paper prints">
						{#each WEEKDAYS as day (day.iso)}
							<label class="day-pick">
								<input
									type="checkbox"
									name="day"
									value={day.iso}
									checked={chosen.has(day.iso)}
									onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)}
								/>
								<abbr title={day.long}>{day.short}</abbr>
							</label>
						{/each}
					</div>
					<label class="timerow">
						Press runs at
						<input type="time" name="time" required bind:value={time} step="60" />
					</label>
				</div>
			</div>
		</header>
		<div class="hrule" aria-hidden="true"></div>
		<p class="backlink"><a href="/home">← Back to your paper</a></p>
	{:else}
		<header class="dialog-head">
			<p class="dialog-kicker">Paper settings</p>
			<h1 class="dialog-title">{data.paperName}</h1>
			{#if onclose}
				<button type="button" class="dialog-close" onclick={onclose} aria-label="Close paper settings">×</button>
			{/if}
		</header>
		<!-- The dialog has no nameplate to carry the schedule, so it keeps the row. -->
		<div class="dialog-press">
			<div class="days" role="group" aria-label="Days this paper prints">
				{#each WEEKDAYS as day (day.iso)}
					<label class="day-pick">
						<input
							type="checkbox"
							name="day"
							value={day.iso}
							checked={chosen.has(day.iso)}
							onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)}
						/>
						<abbr title={day.long}>{day.short}</abbr>
					</label>
				{/each}
			</div>
			<label class="timerow">
				Press runs at
				<input type="time" name="time" required bind:value={time} step="60" />
			</label>
			<p class="next" role="status" data-testid="next-edition">
				{#if schedule.next_compose_at}
					Next edition: <b>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</b>
				{:else}
					No edition scheduled
				{/if}
			</p>
		</div>
	{/if}

	<div class="surface">
	<div class="draft">

	<datalist id="paper-tags">
		{#each vocabulary as tag (tag)}<option value={tag}></option>{/each}
	</datalist>

	<section aria-label="The page" data-testid="page-settings">
		<div class="panel page-panel">
			<div class="panel-head">
				<p class="panel-label">The page</p>
				<p class="panel-count" data-testid="page-shape">
					{chosenPage.label}{contentBox ? ` · ${contentBox} of type` : ''}
				</p>
			</div>
			<!-- Folded like a block: the row already says the page, so the controls
			     are one click away instead of always on screen. -->
			<button
				type="button"
				class="block-toggle page-toggle"
				data-testid="page-open"
				aria-expanded={openPage}
				aria-controls="page-body"
				onclick={() => (openPage = !openPage)}
			>
				<span class="chev" aria-hidden="true"></span>
				<span class="block-summary"><strong>{chosenPage.label}</strong> · {marginsLine}</span>
			</button>
			<div class="block-body" id="page-body" data-open={openPage}>
				<div class="block-inner page-inner">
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
				</div>
			</div>
		</div>
	</section>

	<section aria-label="Layout">
		<!-- One sentence says what the whole paper will do, before any control
		     (the study's `.outcome`). The region keeps the name `Layout` so the
		     page still has one landmark for the composer. -->
		<p class="outcome" data-testid="coverage">
			<strong>{coverage.routed}</strong> of <strong>{data.sources.length}</strong> sources print in
			a section, over {blockTotal} blocks.
			{#if coverage.silent.length}
				<span class="warn">
					{coverage.silent.length}
					{coverage.silent.length === 1 ? 'source is' : 'sources are'} in no section, so
					{coverage.silent.length === 1 ? 'it' : 'they'} will not print. Give
					{coverage.silent.length === 1 ? 'it' : 'them'} a tag on the
					<a href="/sources">sources page</a>, or leave a section open to every source.
				</span>
			{/if}
		</p>

		<div data-testid="layout-form" class="panel">
			<div class="panel-head">
				<p class="panel-label">Sections, printed in this order</p>
				<p class="panel-count">
					{sections.length}
					{sections.length === 1 ? 'section' : 'sections'}
				</p>
			</div>
	{#snippet sourcePicker(section: Section, index: number)}
		{@const groups = groupSources(section, data.sources, {
			query: queries[section.key],
			text: (source) => `${source.name} ${source.alias} ${source.channels.join(' ')}`
		})}
		{#if !data.sources.length}
			<p class="text-sm text-(--pp-ink-3)">
				You follow no sources yet. <a class="underline" href="/sources">Add one</a>.
			</p>
		{:else if groups.single}
			<div class="source-list" data-group="all">
				{#each [...groups.pinned, ...groups.reached, ...groups.others] as source (source.id)}
					{@render sourceRow(section, index, source)}
				{/each}
				{#if !groups.pinned.length && !groups.reached.length && !groups.others.length}
					<p class="text-sm text-(--pp-ink-3)">No source matches that search.</p>
				{/if}
			</div>
		{:else}
			{@render sourceGroup(section, index, 'Reached by your tags', groups.reached, false)}
			{@render sourceGroup(section, index, 'Pinned to this section', groups.pinned, false)}
			{@render sourceGroup(section, index, 'Not reached', groups.others, groups.others.length > 8)}
			{#if !groups.pinned.length && !groups.reached.length && !groups.others.length}
				<p class="text-sm text-(--pp-ink-3)">No source matches that search.</p>
			{/if}
		{/if}
	{/snippet}

	{#snippet sourceRow(section: Section, index: number, source: SourceChoice)}
		<label class="source-row">
			<input
				type="checkbox"
				name="sections.{index}.sources"
				value={source.alias}
				checked={section.feed?.aliases?.includes(source.alias) ?? false}
				onchange={(event) => toggleSource(section, source.alias, event.currentTarget.checked)}
				class="accent-(--pp-coffee)"
			/>
			<span class="source-name">{source.name}</span>
			{#if tagReach(section, source).length}
				<span class="source-tags"
					>{#each tagReach(section, source) as tag (tag)}#{tag}{' '}{/each}</span
				>
			{/if}
		</label>
	{/snippet}

	{#snippet sourceGroup(
		section: Section,
		index: number,
		title: string,
		list: SourceChoice[],
		folded: boolean
	)}
		{@const key = title.toLowerCase().replaceAll(' ', '-')}
		{#if list.length}
			{#if folded}
				<details class="source-group" data-group={key}>
					<summary>{title} <span class="source-count">{list.length}</span></summary>
					<div class="source-list">
						{#each list as source (source.id)}
							{@render sourceRow(section, index, source)}
						{/each}
					</div>
				</details>
			{:else}
				<div class="source-group" data-group={key}>
					<p class="source-group-head">
						{title} <span class="source-count">{list.length}</span>
					</p>
					<div class="source-list">
						{#each list as source (source.id)}
							{@render sourceRow(section, index, source)}
						{/each}
					</div>
				</div>
			{/if}
		{/if}
	{/snippet}

			<PaperOutline
				{sections}
				{openKey}
				sentence={(section, index) => summarizeSection(section, coverage.sections[index])}
				printed={printedOf}
				startsOn={(section) => pageOf.get(section.key) ?? null}
				onopen={openSection}
				onmove={(index, to) => move(sections, index, to)}
				onremove={removeSection}
			>
				{#snippet editor(section, index)}
					<input type="hidden" name="sections.{index}.key" value={section.key} />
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
							<span class="k">Length</span>
							<span class="length">
								<input
									class="length-field"
									type="text"
									inputmode="numeric"
									name="sections.{index}.pages"
									value={pagesOf(section, index) === DYNAMIC ? '' : pagesOf(section, index)}
									placeholder="auto"
									maxlength="2"
									aria-label="Section {index + 1} length in pages"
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
								Leave it empty and it prints as long as it needs.
							{:else}
								Up to this many pages of type. What it does not use, the next section
								gets — the paper never holds a page open. Each block's count caps a story
								first. Only the last section can print as long as it needs.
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

					<fieldset class="prop flat tagrow">
						<legend class="k">Tags</legend>
						<div class="tagbox">
						<div class="chips">
							{#each tagsOf(section) as tag (tag)}
								<span class="chip">{tag}<button
										type="button"
										onclick={() =>
											setTags(section, tagsOf(section).filter((one) => one !== tag).join(', '))}
										aria-label="Remove tag {tag} from section {index + 1}">×</button
									></span>
							{/each}
						</div>
						<input
							class="tag-field"
							name="sections.{index}.tags"
							value={tagsFieldOf(section)}
							list="paper-tags"
							placeholder="Add tags, e.g. Tech, Local"
							autocomplete="off"
							aria-label="Section {index + 1} tags"
							aria-describedby="tags-hint-{section.key}"
							oninput={(event) => setTags(section, event.currentTarget.value)}
						/>
						<p class="hintrow" id="tags-hint-{section.key}">
							Comma separated. Leave it empty and every source prints. Otherwise a source
							prints only if it carries one of them — a word you put on it, or the kind it
							carries, such as <i>article</i>.
							{describeReach(coverage.sections[index])}
						</p>
						</div>
					</fieldset>

					<div class="prop flat">
						<span class="k">Sources</span>
						<details
							data-testid="sources-details"
							open={(section.feed?.aliases?.length ?? 0) > 0}
						>
							<summary class="open-sources">
								{#if section.feed?.aliases?.length}
									{section.feed.aliases.length} pinned
								{:else}
									Any source a tag allows
								{/if}
							</summary>
						{#if data.sources.length > 8}
							<input
								type="search"
								class="{inputClass} mt-1.5"
								placeholder="Search by name or tag"
								aria-label="Search sources for section {index + 1}"
								bind:value={queries[section.key]}
							/>
						{/if}
						{@render sourcePicker(section, index)}
						</details>
					</div>

					{#if blocksOf(section).length}
						<div>
							<div class="panel-head blocks-head">
								<p class="panel-label">Blocks, in priority order</p>
								<p class="panel-count">
									{blocksOf(section).length}
									{blocksOf(section).length === 1 ? 'block' : 'blocks'}
								</p>
							</div>
							<ul class="blocks">
								{#each blocksOf(section) as block, at (block.key)}
									<li class="settings-block text-sm" id="block-{section.key}-{block.key}">
										<input
											type="hidden"
											name="sections.{index}.blocks.{at}.key"
											value={block.key}
										/>
										<div class="block-head">
										<button
											type="button"
											class="block-toggle"
											data-testid="block-open"
											aria-expanded={openBlockOf(section) === block.key}
											aria-controls="block-body-{section.key}-{block.key}"
											onclick={() => toggleBlock(section, block)}
										>
											<span class="chev" aria-hidden="true"></span>
											<span class="block-summary" data-testid="block-summary">
											<strong>{blockTitle(block)}</strong>
											{#if blocksOf(section).length > 1}
												{at + 1} of {blocksOf(section).length} ·
											{/if}
											{summarizeBlock(block)}
											{#if rowsOf(section, block) !== null}
												<span class="block-rows" data-testid="block-rows">
													· {rowsOf(section, block)} rows
												</span>
											{/if}
											</span>
										</button>
										<span class="block-move">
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
										</span>
										</div>
										<div
											class="block-body"
											id="block-body-{section.key}-{block.key}"
											data-open={openBlockOf(section) === block.key}
										>
										<div class="block-inner">
										<div class="props">
											<div class="prop look-prop">
												<span class="k">Look</span>
												<LookPicker
													name="sections.{index}.blocks.{at}.look"
													value={block.look ?? 'auto'}
													label={blockTitle(block)}
													onchange={(look) => (block.look = look)}
												/>
											</div>
											<div class="prop">
												<span class="k">Width</span>
												<SpanPicker
													name="sections.{index}.blocks.{at}.width"
													value={block.width ?? 'auto'}
													label={blockTitle(block)}
													axis="width"
													choices={WIDTH_CHOICES}
													onchange={(width) => (block.width = width)}
												/>
											</div>
											{#if SIZED_LOOKS.has(block.look ?? '')}
												<div class="prop">
													<span class="k">Size</span>
													<SpanPicker
														name="sections.{index}.blocks.{at}.height"
														value={block.height ?? 'auto'}
														label={blockTitle(block)}
														axis="height"
														choices={HEIGHT_CHOICES}
														onchange={(height) => (block.height = height)}
													/>
												</div>
											{/if}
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
						</div>
					{/if}
				{/snippet}
			</PaperOutline>
		</div>
	</section>

				<div class="panel-actions">
				<button type="button" class="add-section" onclick={addSection}>Add a section</button>
				<button
					type="button"
					class="reset-link text-sm text-(--pp-ink-2) underline decoration-(--pp-edge-2) underline-offset-4"
					onclick={() => resetDialog?.showModal()}>Reset to the Front page preset</button
				>
			</div>
	</div>

	<aside class="drawing" aria-label="The paper, drawn">
		<div class="panehead">
			<div class="seg" role="group" aria-label="What this page shows">
				<button
					type="button"
					aria-pressed={showing === 'today'}
					onclick={() => {
						showing = 'today';
						composer.show('today', draftLayout());
					}}
					data-testid="pane-draft">Today</button
				>
				<button
					type="button"
					aria-pressed={showing === 'fullest'}
					onclick={() => {
						showing = 'fullest';
						composer.show('fullest', draftLayout());
					}}
					data-testid="pane-fullest">Fullest</button
				>
				<button
					type="button"
					aria-pressed={showing === 'sketch'}
					onclick={() => {
						showing = 'sketch';
						composer.show('sketch', draftLayout());
					}}
					data-testid="pane-sketch">Sketch</button
				>
				<button
					type="button"
					aria-pressed={showing === 'printed'}
					onclick={() => (showing = 'printed')}
					disabled={printed === null}
					data-testid="pane-printed">As printed</button
				>
			</div>
			<p class="panehint">
				{showing === 'today'
					? 'What the next edition would print.'
					: showing === 'fullest'
						? 'Each section with the window and the seen items switched off.'
						: showing === 'sketch'
							? 'Each section filled to its allowance with sample type. Nothing prints.'
							: 'The paper as it stands now.'}
			</p>
			{#if fillLine}
				<p class="fillline" data-testid="pane-fill">{fillLine}</p>
			{/if}
		</div>
		<DrawnPreview
			edition={showing === 'printed' ? printed : preview.edition}
			status={preview.status}
			message={preview.message}
			paperName={data.paperName}
			fill={preview.fill}
			fullest={showing === 'fullest'}
			activeId={selected?.id ?? null}
			{labelOf}
			onselect={chooseBlock}
		/>
	</aside>
	</div>

		{#if message}
			<p role="alert" class="mt-3 text-sm text-(--pp-red)" data-testid="settings-error">{message}</p>
		{/if}

		<!-- One save, one dirty state (TASK-DK0108). Sticky so it is in reach on
		     a page that can run to 24 sections. -->
		<div class="save-bar" data-testid="save-bar">
			<div class="save-inner">
				<p class="save-hint" role="status" data-testid="save-hint" data-dirty={dirty}>
					{#if dirty}
						<strong>{saveHint}</strong>
					{:else}
						{saveHint}
					{/if}
				</p>
				<div class="save-actions">
					{#if dirty}
						<button type="button" class="discard" onclick={discard}>Discard</button>
					{/if}
					<!-- Never disabled on a clean page: without JavaScript the draft is
					     server-rendered as clean, and a disabled button would strand the
					     reader. A save of unchanged settings is a harmless no-op. -->
					<button class={buttonClass} disabled={saving}>
						{saving ? 'Saving…' : 'Save'}
					</button>
				</div>
			</div>
		</div>
	</form>

	<dialog
		bind:this={resetDialog}
		class="reset-dialog"
		aria-labelledby="reset-title"
		data-testid="reset-dialog"
	>
		<form method="POST" action={resetFormAction} onsubmit={submitReset}>
			<h2 id="reset-title">Replace this layout?</h2>
			<p>
				This replaces {sectionCount} {sectionCount === 1 ? 'section' : 'sections'} and {blockTotal}
				{blockTotal === 1 ? 'block' : 'blocks'} with the Front page preset. Your schedule stays.
			</p>
			<div class="reset-actions">
				<button
					type="button"
					class="reset-cancel text-sm underline"
					onclick={() => resetDialog?.close()}>Keep my layout</button
				>
				<button class={buttonClass} disabled={resetting}>Replace layout</button>
			</div>
		</form>
	</dialog>
</div>

<style>
	/*
	 * Settings is a page of the paper (ADR-0043 §Design): the paper ground, the
	 * house faces, and rules instead of fills.
	 *
	 * The region opts into the newsstand's paper here, on its own container, and
	 * never at the root: the sheet reads the same tokens the rest of the app
	 * already sets, so the home page and this page cannot drift apart by one hex
	 * (RULE-010).
	 */
	.settings-sheet {
		--pp-paper: var(--paper-sheet);
		--pp-deep: var(--paper-band);
		--pp-edge: var(--paper-rule);
		--pp-edge-2: var(--paper-rule);
		--pp-rule-2: var(--paper-rule-2);
		--pp-ink: var(--paper-ink);
		--pp-ink-2: var(--paper-ink-2);
		--pp-ink-3: var(--paper-ink-3);
		--pp-mark: var(--paper-mark);
		--pp-mark-2: var(--paper-mark-2);
		--pp-wash: var(--paper-wash);
		/* The page paints the ground; the sheet stays clear so the light shows
		   through, as the newsstand's own rows do. A dialog paints its paper. */
		background: transparent;
		max-width: 74rem;
		margin-inline: auto;
		font-family: var(--font-body);
		/* Room for the save bar pinned to the page's foot, so the last section can
		   scroll clear of it rather than behind it. */
		padding: 0 clamp(1rem, 4vw, 2rem) 5.5rem;
	}

	/*
	 * The page header is the paper's nameplate (study `.phead`): the paper's own
	 * name in the display face, the schedule beside it, and one double rule
	 * under both.
	 */
	.phead {
		padding-top: 1.1rem;
	}
	.phead-row {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem 2rem;
	}
	.kicker {
		margin: 0 0 0.15rem;
		font-family: var(--font-ui);
		font-size: 0.625rem;
		font-weight: 600;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--pp-mark);
	}
	.psub {
		margin: 0.35rem 0 0;
		font-family: var(--font-body);
		font-size: 0.95rem;
		font-style: italic;
		color: var(--pp-ink-2);
	}
	/* The paper this page shapes, in its own face: settings is personal, and the
	   reader should not have to read the app's masthead to know whose paper
	   these controls belong to. */
	.pname {
		font-family: var(--font-display);
		font-style: normal;
		font-weight: 600;
		font-size: 1.05rem;
		color: var(--pp-ink);
	}
	.phead-side {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 0.5rem;
	}
	.next {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		text-align: right;
	}
	.next b {
		color: var(--pp-ink);
		font-weight: 600;
	}
	/* The study's rule: a double rule in ink, closed by one accent hairline. */
	.hrule {
		margin-top: 0.9rem;
		height: 5px;
		border-top: 3px double var(--pp-ink);
		border-bottom: 1px solid var(--pp-mark);
	}
	.backlink {
		margin: 0.5rem 0 0;
		font-family: var(--font-ui);
		font-size: 0.75rem;
	}
	.backlink a {
		color: var(--pp-ink-2);
		text-underline-offset: 3px;
	}
	/* The dialog has no nameplate, so its schedule rides in one compact row. */
	.dialog-press {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.9rem;
		padding: 0.6rem 0 0;
	}
	.dialog-press .next {
		margin-left: auto;
	}
	/* What the whole paper will do, before any control (study `.outcome`). */
	.outcome {
		max-width: 44ch;
		margin: 0.75rem 0 1rem;
		font-family: var(--font-body);
		font-size: 1.0625rem;
		line-height: 1.45;
	}
	.outcome strong {
		font-weight: 600;
	}
	.outcome .warn {
		color: var(--pp-red);
	}
	.outcome a {
		color: var(--pp-mark-2);
		text-underline-offset: 2px;
	}

	/*
	 * A panel is one box with rules between its rows: no inner card, no shadow
	 * (study `.panel`). The band head names what the rows below are, so the eye
	 * lands on a label before it lands on eight controls.
	 */
	.panel {
		border: 1px solid var(--pp-edge-2);
	}
	.panel-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.4rem 0.85rem;
		background: var(--pp-deep);
		border-bottom: 1px solid var(--pp-edge-2);
	}
	.panel-label {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.625rem;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.panel-count {
		margin: 0;
		font-family: var(--font-body);
		font-size: 0.8rem;
		font-style: italic;
		color: var(--pp-ink-3);
		white-space: nowrap;
	}
	/* --- The page -------------------------------------------------------
	   Two choices, drawn: the sheet at its true shape, and the band of margin
	   that leaves the type. A reader picks a calmer page by seeing the box
	   shrink, not by reading four numbers. */
	.page-panel {
		margin-bottom: 1rem;
	}
	.page-toggle {
		width: 100%;
	}
	.page-inner {
		display: grid;
		gap: 0.9rem;
		padding: 0.7rem 0.85rem 0.85rem;
	}
	.page-sizes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin: 0;
		padding: 0;
		border: 0;
	}
	.page-sizes legend,
	.page-margins-head {
		width: 100%;
		margin: 0 0 0.15rem;
		padding: 0;
		font-family: var(--font-ui);
		font-size: 0.625rem;
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.page-size {
		position: relative;
		display: flex;
		align-items: center;
		gap: 0.55rem;
		padding: 0.4rem 0.7rem 0.4rem 0.45rem;
		background: var(--pp-deep);
		border: 1px solid var(--pp-edge-2);
		cursor: pointer;
		transition:
			border-color 160ms ease,
			box-shadow 160ms ease;
	}
	.page-size:hover {
		border-color: var(--pp-edge);
	}
	.page-size.is-chosen {
		border-color: var(--pp-mark);
		box-shadow: inset 0 0 0 1px var(--pp-mark);
	}
	/* The radio covers its tile: the whole card is the target, the keyboard still
	   reaches a real radio, and nothing is drawn twice. */
	.page-size input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}
	.page-size:focus-within {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	/* The sheet at its own shape, so A4 and Letter differ where they really do:
	   in height. The hairline is the page edge; the tint is the margin. */
	.page-sheet {
		display: block;
		height: 2.4rem;
		/* A page with type on it at thumbnail scale: four hairlines read as a
		   text block, where a solid tint read as a colour swatch. */
		background:
			linear-gradient(var(--pp-edge), var(--pp-edge)) 28% 30% / 44% 1px no-repeat,
			linear-gradient(var(--pp-edge), var(--pp-edge)) 28% 46% / 44% 1px no-repeat,
			linear-gradient(var(--pp-edge), var(--pp-edge)) 28% 62% / 34% 1px no-repeat,
			linear-gradient(var(--pp-edge), var(--pp-edge)) 28% 78% / 44% 1px no-repeat,
			var(--pp-paper);
		border: 1px solid var(--pp-edge-2);
		box-shadow: 0 1px 0 rgb(26 24 23 / 0.06);
	}
	.page-size.is-chosen .page-sheet {
		border-color: var(--pp-mark);
	}
	.page-size-text {
		display: grid;
		line-height: 1.15;
	}
	.page-size-text strong {
		font-family: var(--font-ui);
		font-size: 0.8rem;
		font-weight: 600;
	}
	.page-size-text small {
		font-family: var(--font-body);
		font-size: 0.7rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}
	.margin-row {
		display: flex;
		flex-wrap: wrap;
		align-items: end;
		gap: 0.45rem;
	}
	.margin-box {
		display: grid;
		gap: 0.1rem;
		font-family: var(--font-ui);
		font-size: 0.625rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.margin-box input {
		width: 3.6rem;
		padding: 0.22rem 0.35rem;
		font-family: var(--font-body);
		font-size: 0.85rem;
		color: var(--pp-ink);
		background: var(--pp-paper);
		border: 1px solid var(--pp-edge-2);
	}
	.margin-box input:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 1px;
	}
	.linkish {
		padding: 0.2rem 0.1rem;
		font-family: var(--font-ui);
		font-size: 0.7rem;
		color: var(--pp-mark);
		background: none;
		border: 0;
		border-bottom: 1px solid currentColor;
		cursor: pointer;
	}
	.page-note {
		margin: 0.45rem 0 0;
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}

	/* The block list is a band inside a section, not a second box. */
	.blocks-head {
		margin-top: 0.6rem;
		border-top: 1px solid var(--pp-edge-2);
	}

	/* Inside a dialog the surface is the whole leaf: it supplies its own
	   margins, because the dialog is the frame (ADR-0043 §1). */
	/* A warmth in the selection, in the page's own accent. */
	.settings-sheet ::selection {
		background: color-mix(in srgb, var(--pp-mark) 20%, transparent);
	}

	.settings-sheet[data-variant='dialog'] {
		max-width: none;
		padding: 1.75rem 2rem 0.75rem;
		background: var(--pp-paper);
	}

	.dialog-head {
		position: relative;
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		padding-bottom: 0.6rem;
		border-bottom: 3px double var(--pp-ink);
	}
	.dialog-kicker {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.dialog-title {
		margin: 0;
		font-family: var(--font-display);
		font-size: 1.7rem;
		font-weight: 700;
		line-height: 1.1;
		letter-spacing: -0.015em;
	}
	.dialog-close {
		position: absolute;
		top: -0.3rem;
		right: -0.6rem;
		display: grid;
		place-items: center;
		width: 2.2rem;
		height: 2.2rem;
		border: 0;
		border-radius: 0;
		background: none;
		color: var(--pp-ink-3);
		font-family: var(--font-body);
		font-size: 1.5rem;
		line-height: 1;
		cursor: pointer;
	}
	.dialog-close:hover {
		color: var(--pp-ink);
	}
	.dialog-close:focus-visible {
		outline: 2px solid var(--pp-coffee);
		outline-offset: 2px;
	}

	/*
	 * The outline and the drawn page sit side by side, divided by the same rule
	 * as a column rule in the paper. Below 900px there is no room for two
	 * columns, so the drawing goes under the outline, sticky to the top of the
	 * column it can no longer share (ADR-0043 §Design, "Negative").
	 */
	.surface {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 1.5rem;
		align-items: start;
	}
	.draft {
		min-width: 0;
	}
	.drawing {
		min-width: 0;
	}
	/* The pane's own head carries the view switch, as the study's does. */
	.panehead {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		padding-bottom: 0.5rem;
		border-bottom: 1px solid var(--pp-edge-2);
		margin-bottom: 0.75rem;
	}
	.page-overflow {
		margin-top: 1.1rem;
		padding-top: 0.9rem;
		border-top: 1px dotted var(--pp-edge-2);
	}

	.overflow-choices {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin: 0.35rem 0 0;
		padding: 0;
		border: 0;
	}

	.overflow-choice {
		position: relative;
		padding: 0.3rem 0.65rem;
		border: 1px solid var(--pp-edge-2);
		background: var(--pp-paper);
		font-size: 0.8rem;
		color: var(--pp-ink-2);
		cursor: pointer;
	}

	.overflow-choice.is-chosen {
		border-color: var(--pp-ink);
		color: var(--pp-ink);
		box-shadow: inset 0 0 0 1px var(--pp-ink);
	}

	.overflow-choice input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}

	.fillline {
		margin: 0;
		padding: 0.35rem 0 0;
		font-size: 0.78rem;
		line-height: 1.45;
		color: var(--pp-ink-2);
		font-variant-numeric: tabular-nums;
	}

	.panehint {
		margin: 0;
		font-family: var(--font-body);
		font-size: 0.8rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}
	/* The study's segmented control: a rule-boxed group, never a pill. */
	.seg {
		display: inline-flex;
		flex-wrap: wrap;
		min-width: 0;
		margin: 0;
		padding: 0;
		border: 1px solid var(--pp-rule-2);
	}
	/* A segmented choice is a radio with the input drawn as the chosen box: it
	   keeps the form working without JavaScript, which the study's buttons do
	   not. */
	.seg-opt {
		position: relative;
		display: inline-flex;
		min-width: 0;
	}
	.seg-opt input {
		position: absolute;
		width: 1px;
		height: 1px;
		margin: 0;
		opacity: 0;
	}
	.seg-opt > span {
		display: inline-flex;
		align-items: center;
		min-height: 28px;
		padding: 0 0.45rem;
		border-left: 1px solid var(--pp-rule-2);
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		white-space: nowrap;
		color: var(--pp-ink-2);
		transition:
			background 120ms ease,
			color 120ms ease;
		cursor: pointer;
	}
	.seg-opt:first-child > span {
		border-left: 0;
	}
	.seg-opt:hover > span {
		background: var(--pp-wash);
	}
	/* The chosen stop is the page's one filled mark: the accent, not the ink.
	   A deep brown read as a disabled control beside the paper's warm ground. */
	.seg-opt input:checked + span {
		background: var(--pp-mark);
		color: var(--pp-paper);
	}
	.seg-opt input:focus-visible + span {
		outline: 2px solid var(--pp-mark);
		outline-offset: -2px;
	}
	/* A row whose control is a group lets the group fall under the name when the
	   column is too narrow to hold both. */
	.prop {
		flex-wrap: wrap;
	}
	/* The group takes the room it is given and wraps its own stops, rather than
	   pushing its last stop past the card's rule. */
	.prop > .seg {
		/* Hug the stops; shrink only when the row cannot hold them, then let the
		   stops wrap inside the group. Growing would draw an empty box. */
		flex: 0 1 auto;
		width: fit-content;
		max-width: 100%;
		box-sizing: border-box;
		justify-content: flex-end;
	}
	.seg button {
		min-height: 28px;
		padding: 0 10px;
		border: 0;
		border-left: 1px solid var(--pp-rule-2);
		border-radius: 0;
		background: transparent;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--pp-ink-2);
		cursor: pointer;
	}
	.seg button:first-child {
		border-left: 0;
	}
	.seg button[aria-pressed='true'] {
		background: var(--pp-mark);
		color: var(--pp-paper);
		border-color: var(--pp-mark);
	}
	.seg button:hover:not([aria-pressed='true']) {
		background: var(--pp-wash);
		color: var(--pp-mark-2);
	}
	.seg button:disabled {
		opacity: 0.4;
		cursor: default;
	}
	@media (min-width: 900px) {
		.surface {
			/* The outline is a control column, not a half of the page: the study
			   gives it 330-470px and the paper the rest (`.desk`). */
			grid-template-columns: minmax(330px, 470px) minmax(0, 1fr);
			gap: clamp(1.25rem, 3vw, 3rem);
		}
		.drawing {
			position: sticky;
			top: 1rem;
			border-left: 1px solid var(--pp-edge-2);
			padding-left: 2rem;
			/* Clear of the sticky save bar, so the caption is never cut. */
			padding-bottom: 6rem;
		}
	}

	/*
	 * A prop row is the study's `.prop`: a tiny uppercase name in a fixed column
	 * and the control beside it, divided by a dotted leader rather than a rule.
	 * Eight solid rules stacked made the column read as a stack of boxes; the
	 * dots let it read as one column.
	 */
	.props {
		border: 0;
	}
	.prop {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.45rem 0;
		border-top: 1px dotted var(--pp-rule-2);
	}
	.props > .prop:first-child {
		border-top: 0;
	}
	.k {
		flex: none;
		min-width: 5.25rem;
		font-family: var(--font-ui);
		font-size: 0.625rem;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	/* Controls inside a row give up their box: the row is the frame. */
	.prop > input:not([type='checkbox']) {
		min-width: 0;
		max-width: 15rem;
		margin-right: 0.1rem;
		flex: 0 1 auto;
		padding: 0.15rem 0.3rem;
		border: 0;
		border-bottom: 1px solid var(--pp-rule-2);
		border-radius: 0;
		background: transparent;
		font-family: var(--font-body);
		font-size: 0.95rem;
		color: var(--pp-ink);
	}
	/* The page budget is a box you type in, with its unit beside it, so any
	   number a paper can hold fits: the segmented 1-4 stops could not say 6. */
	.length {
		display: inline-flex;
		align-items: baseline;
		gap: 0.35rem;
	}
	.length-field {
		width: 3.1rem;
		padding: 0.1rem 0.3rem;
		border: 0;
		border-bottom: 1px solid var(--pp-rule-2);
		border-radius: 0;
		background: transparent;
		font-family: var(--font-body);
		font-size: 0.95rem;
		text-align: center;
		color: var(--pp-ink);
	}
	.length-field::placeholder {
		font-style: italic;
		color: var(--pp-ink-3);
	}
	.length-field:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	.unit {
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}
	/* The hint belongs to the row above it, so it takes no rule of its own. */
	.length-hint {
		margin: 0 0 0.35rem;
	}

	/* The look picker is a picture grid, not a value: it takes the row's width. */
	.prop.look-prop {
		display: block;
		padding: 0.55rem 0 0.65rem;
	}
	.prop.look-prop > .k {
		display: block;
		margin-bottom: 0.35rem;
	}
	.prop > input[type='checkbox'] {
		flex: none;
		width: 16px;
		height: 16px;
		margin: 0;
		accent-color: var(--pp-mark);
	}
	/* Every tick in this surface is the accent: a form of ticks in near-black
	   read as disabled beside the maroon of the chosen stops. */
	.settings-sheet :is(input[type='checkbox'], input[type='radio']) {
		accent-color: var(--pp-mark);
	}
	/* The archive switch sits at the row's end, after its own explanation, and
	   never drops to a line of its own below it. */
	.prop.archive {
		align-items: flex-start;
		flex-wrap: nowrap;
	}
	.prop.archive > span {
		flex: 1 1 auto;
		order: 1;
		font-size: 0.8rem;
		color: var(--pp-ink-2);
	}
	.prop.archive > input[type='checkbox'] {
		order: 2;
	}
	.prop > input:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 1px;
	}
	.prop input[type='number'] {
		max-width: 4.5rem;
		margin-left: auto;
		text-align: right;
		border-bottom: 1px solid var(--pp-rule-2);
	}

	/* A field's name, in the paper's margin voice. */
	.field-legend {
		display: block;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}

	/*
	 * Days are the study's day buttons: small caps in a box, struck through when
	 * the paper does not print that day. They stay real checkboxes because the
	 * form must save without JavaScript, so the input is hidden but focusable
	 * through the label.
	 */
	.days {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
	}
	.day-pick {
		position: relative;
		display: inline-flex;
		align-items: center;
		min-height: 30px;
		padding: 0 9px;
		border: 1px solid var(--pp-rule-2);
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		transition:
			background 120ms ease,
			border-color 120ms ease,
			color 120ms ease;
		cursor: pointer;
	}
	.day-pick abbr {
		text-decoration: none;
	}
	.day-pick:hover {
		border-color: var(--pp-mark);
		color: var(--pp-mark-2);
	}
	.day-pick:has(input:checked) {
		border-color: var(--pp-mark);
		color: var(--pp-mark-2);
		background: var(--pp-wash);
	}
	.day-pick:not(:has(input:checked)) abbr {
		text-decoration: line-through;
		text-decoration-thickness: 1px;
		text-decoration-color: var(--pp-rule-2);
	}
	.day-pick input {
		position: absolute;
		width: 1px;
		height: 1px;
		margin: 0;
		opacity: 0;
		pointer-events: none;
	}
	.day-pick:has(input:focus-visible) {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	.timerow {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-family: var(--font-body);
		font-size: 0.875rem;
		color: var(--pp-ink-2);
	}
	.timerow input {
		padding: 0.1rem 0.25rem;
		border: 0;
		border-bottom: 1px solid var(--pp-rule-2);
		background: transparent;
		font: inherit;
		color: var(--pp-ink);
	}
	@supports not selector(:has(*)) {
		.day-pick:has(input:checked) {
			border-color: var(--pp-rule-2);
		}
		.day-pick input {
			position: static;
			width: 13px;
			height: 13px;
			opacity: 1;
			pointer-events: auto;
		}
	}

	.settings-title {
		font-family: var(--font-display);
		font-weight: 800;
		line-height: 1.05;
		letter-spacing: -0.015em;
	}

	.settings-h2 {
		font-family: var(--font-display);
		font-size: 1.25rem;
		font-weight: 700;
		border-bottom: 1px solid var(--pp-edge-2);
	}

	.block-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		padding: 0.15rem 0.35rem 0.25rem;
		border-radius: 2px;
		transition: background 120ms ease;
	}
	.block-head:hover {
		background: var(--pp-wash);
	}
	/* The block's name is the control that opens its shape: one row per block,
	   so a section reads as its list of blocks before it reads as a form. */
	.block-toggle {
		display: flex;
		flex: 1;
		align-items: center;
		gap: 0.5rem;
		min-width: 0;
		min-height: 36px;
		padding: 0.2rem 0;
		border: 0;
		background: none;
		text-align: left;
		color: inherit;
		cursor: pointer;
	}
	.block-toggle .chev {
		flex: none;
		width: 0.7rem;
		font-family: var(--font-ui);
		font-size: 0.7rem;
		line-height: 1;
		color: var(--pp-ink-3);
	}
	.block-toggle .chev::before {
		content: '';
		display: block;
		width: 0;
		height: 0;
		margin-left: 2px;
		border-top: 3.5px solid transparent;
		border-bottom: 3.5px solid transparent;
		border-left: 4.5px solid currentColor;
		transition: rotate 150ms ease;
	}
	.block-toggle[aria-expanded='true'] .chev::before {
		rotate: 90deg;
	}
	.block-toggle:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	.block-summary {
		display: block;
		min-width: 0;
	}
	/* The controls sit under the block's name and stop short of the panel's
	   rule, so the block reads as one item with a fold. The fold is the same
	   grid row as a section's, so the two open at the same rate. */
	.block-body {
		display: grid;
		grid-template-rows: 0fr;
		transition: grid-template-rows 220ms cubic-bezier(0.2, 0.7, 0.2, 1);
	}
	.block-body[data-open='true'] {
		grid-template-rows: 1fr;
	}
	.block-inner {
		min-height: 0;
		overflow: hidden;
		visibility: hidden;
		padding-left: 0.9rem;
		transition: visibility 0s linear 220ms;
	}
	.block-body[data-open='true'] .block-inner {
		visibility: visible;
		padding-bottom: 0.35rem;
		transition: visibility 0s;
	}
	/* Without JavaScript the fold cannot open, so every block shows its shape. */
	:global(html:not([data-js])) .block-body {
		grid-template-rows: 1fr;
	}
	:global(html:not([data-js])) .block-inner {
		visibility: visible;
		transition: none;
		padding-bottom: 0.35rem;
	}
	@media (prefers-reduced-motion: reduce) {
		.block-body {
			transition: none;
		}
	}
	.block-move {
		display: flex;
		flex: none;
		gap: 2px;
	}
	/* Rows that hold a control and its one-line explanation. */
	.hintrow {
		margin: 0.3rem 0 0;
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}
	.tag-field {
		width: 100%;
		transition: border-color 120ms ease;
		padding: 0.15rem 0.3rem;
		border: 0;
		border-bottom: 1px solid var(--pp-rule-2);
		border-radius: 0;
		background: transparent;
		font-family: var(--font-body);
		font-size: 0.95rem;
	}
	.tag-field:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 1px;
	}
	/* A fieldset that reads as a prop row: name left, control right. */
	.prop.flat {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.45rem 0;
		border-top: 1px dotted var(--pp-rule-2);
	}
	.prop.flat > .k {
		padding-top: 0.15rem;
	}
	/* The control side gives way before the row does: a summary is text, and a
	   row that cannot shrink pushes its own content past the card's rule. */
	.prop.flat > :not(.k) {
		flex: 1 1 auto;
		min-width: 0;
	}
	.prop.flat summary {
		display: block;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	/* A fieldset's legend is not a flex child, so the row wraps its contents. */
	.prop.flat.tagrow {
		display: block;
	}
	.tagrow > .k {
		display: block;
		margin-bottom: 0.25rem;
	}
	.tagbox {
		min-width: 0;
	}
	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem;
		margin-bottom: 0.25rem;
	}
	.open-sources {
		font-family: var(--font-body);
		font-size: 0.9rem;
		color: var(--pp-mark-2);
		text-decoration: underline;
		text-underline-offset: 3px;
		cursor: pointer;
	}
	/* A section's sources, grouped by what its tags already reach: the list
	   answers "what does this print?" before it asks "what do I pin?". */
	.source-group {
		margin-top: 0.5rem;
	}
	.source-group > summary {
		display: flex;
		align-items: baseline;
		gap: 0.4rem;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 700;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		cursor: pointer;
	}
	.source-group-head {
		gap: 0.4rem;
		margin: 0 0 0.15rem;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 700;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.source-count {
		font-variant-numeric: tabular-nums;
		font-weight: 600;
		color: var(--pp-ink-3);
		opacity: 0.8;
	}
	.source-list {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
		gap: 0.1rem 1rem;
		margin-top: 0.2rem;
	}
	.source-row {
		display: flex;
		align-items: baseline;
		gap: 0.45rem;
		padding: 0.12rem 0;
		font-size: 0.85rem;
		color: var(--pp-ink-2);
		cursor: pointer;
	}
	.source-row:hover .source-name {
		color: var(--pp-mark-2);
	}
	.source-row input {
		flex: none;
		translate: 0 1px;
	}
	.source-name {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	/* Why a source is in this group: the channels the section names. */
	.source-tags {
		margin-left: auto;
		font-family: var(--font-ui);
		font-size: 0.66rem;
		color: var(--pp-mark-2);
		white-space: nowrap;
	}
	/* The block list hangs off the section's rows, so it wears no rule of its own. */
	.blocks {
		clear: both;
		list-style: none;
		margin: 0;
		padding: 0;
	}

	/* A tag is a chip the reader can take off, as the study's `.chip` is: the
	   × is the control, and the text is the value. */
	.chip {
		display: inline-flex;
		align-items: center;
		gap: 0.15rem;
		padding: 0 0.15rem 0 0.4rem;
		border: 1px solid var(--pp-rule-2);
		background: var(--pp-paper);
		font-size: 0.75rem;
		line-height: 1.7;
	}
	.chip button {
		display: grid;
		place-items: center;
		min-width: 20px;
		height: 20px;
		border: 0;
		background: none;
		color: var(--pp-ink-3);
		font-family: var(--font-ui);
		font-size: 0.8rem;
		line-height: 1;
		transition: color 120ms ease;
		cursor: pointer;
	}
	.chip button:hover {
		color: var(--pp-mark);
	}
	.chip button:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: -1px;
	}

	/* A block's move arrows are small ruled buttons beside its name. */
	.arrow {
		display: grid;
		place-items: center;
		width: 26px;
		height: 26px;
		padding: 0;
		border: 1px solid var(--pp-rule-2);
		background: transparent;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--pp-ink-2);
		transition:
			background 120ms ease,
			border-color 120ms ease,
			color 120ms ease;
		cursor: pointer;
	}
	.arrow:hover:not(:disabled) {
		border-color: var(--pp-mark);
		color: var(--pp-mark);
		background: var(--pp-wash);
	}
	.arrow:disabled {
		opacity: 0.35;
		cursor: default;
	}

	/*
	 * Adding a section is the study's ruled target: a dashed box the width of the
	 * panel, in the accent, so it reads as an empty slot in the paper rather than
	 * a second action button.
	 */
	.panel-actions {
		display: flex;
		flex-direction: column;
		align-items: stretch;
		gap: 0.5rem;
		margin-top: 0.6rem;
	}
	.add-section {
		width: 100%;
		min-height: 34px;
		padding: 0.4rem 0.7rem;
		border: 1px dashed var(--pp-rule-2);
		border-radius: 0;
		background: transparent;
		color: var(--pp-mark-2);
		font-family: var(--font-ui);
		font-size: 0.6rem;
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		transition:
			background 120ms ease,
			border-color 120ms ease;
		cursor: pointer;
	}
	.add-section:hover {
		border-color: var(--pp-mark);
		background: var(--pp-wash);
	}
	.add-section:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}

	/* A block is a row in a ruled list, like a classifieds column: its name and
	   its shape on one line, its controls indented under it. */
	.settings-block {
		border-top: 1px dotted var(--pp-rule-2);
		padding-top: 0.5rem;
	}
	.settings-block:first-child {
		border-top: 0;
	}

	/* The sentence a reader can check without opening a control. */
	.section-summary {
		font-family: var(--font-body);
		font-style: italic;
		color: var(--pp-ink-2);
	}

	.block-summary {
		color: var(--pp-ink-2);
	}

	.block-rows {
		font-family: var(--font-ui);
		font-size: 0.6rem;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		white-space: nowrap;
	}
	.block-summary strong {
		color: var(--pp-ink);
		font-family: var(--font-headline);
		font-size: 0.95rem;
		font-weight: 600;
	}

	.settings-sheet input {
		font-family: var(--font-ui);
	}

	/* One save, always in reach on a page that can run to 24 sections. */
	.save-bar {
		margin-top: 1.5rem;
		padding: 0.75rem 0;
		border-top: 1px solid var(--pp-edge-2);
	}
	.save-inner {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
	}
	/*
	 * On a page the bar is the page's foot, on the page's own ground (study
	 * `.bar`): pinned to the viewport, so the outline scrolls under it instead of
	 * being cut in half by a floating strip. Inside a dialog it stays in the
	 * leaf, because a fixed bar would escape the dialog.
	 */
	.settings-sheet[data-variant='page'] .save-bar {
		position: fixed;
		inset-inline: 0;
		bottom: 0;
		z-index: 3;
		margin: 0;
		padding: 0.7rem 0 calc(0.7rem + env(safe-area-inset-bottom, 0px));
		/* A veil over the ground rather than a new colour of its own, so the bar
		   belongs to the page it sits on at any scroll depth. */
		background: color-mix(in srgb, var(--paper-ground) 88%, transparent);
		backdrop-filter: blur(8px) saturate(1.05);
		border-top: 1px solid var(--pp-edge-2);
	}
	.settings-sheet[data-variant='page'] .save-inner {
		max-width: 74rem;
		margin-inline: auto;
		padding-inline: clamp(1rem, 4vw, 2rem);
	}
	@supports not (backdrop-filter: blur(1px)) {
		.settings-sheet[data-variant='page'] .save-bar {
			background: var(--paper-ground);
		}
	}
	.settings-sheet[data-variant='dialog'] .save-bar {
		position: sticky;
		bottom: 0;
		z-index: 2;
		background: var(--pp-paper);
	}

	.save-hint {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.8rem;
		color: var(--pp-ink-3);
		transition: color 160ms ease;
	}

	.save-hint[data-dirty='true'] {
		color: var(--pp-ink);
	}

	.save-hint strong {
		font-weight: 600;
	}

	.save-actions {
		display: flex;
		align-items: center;
		gap: 1rem;
		margin-left: auto;
	}

	.save-actions :global(button) {
		width: auto;
		min-width: 8rem;
		/* The one primary action wears the accent, as the study's `.btn.primary`. */
		background: var(--pp-mark);
		border-radius: 2px;
		transition: background 140ms ease;
	}
	.save-actions :global(button:hover:not(:disabled)) {
		background: var(--pp-mark-2);
	}

	.discard {
		font-family: var(--font-ui);
		font-size: 0.8rem;
		color: var(--pp-ink-2);
		text-decoration: underline;
		text-underline-offset: 3px;
	}

	.reset-link {
		align-self: flex-start;
		font-family: var(--font-ui);
	}

	/* The reset confirmation is a sheet of paper, like every other surface. */
	.reset-dialog[open] {
		animation: reset-in 180ms cubic-bezier(0.2, 0.7, 0.2, 1);
	}
	@keyframes reset-in {
		from {
			opacity: 0;
			translate: 0 8px;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.reset-dialog[open] {
			animation: none;
		}
	}

	.reset-dialog {
		max-width: 30rem;
		padding: 1.5rem;
		color: var(--pp-ink);
		background: var(--pp-paper);
		border: 1px solid var(--pp-edge-2);
		border-radius: 0;
		box-shadow: 0 18px 48px rgb(47 39 28 / 0.16);
	}

	.reset-dialog::backdrop {
		background: rgb(47 39 28 / 0.28);
	}

	.reset-dialog h2 {
		margin: 0;
		font-family: var(--font-display);
		font-size: 1.4rem;
	}

	.reset-dialog p {
		margin: 0.5rem 0 1.25rem;
		font-size: 0.9rem;
		color: var(--pp-ink-2);
	}

	.reset-actions {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 1rem;
	}

	.reset-actions :global(button) {
		width: auto;
	}
</style>
