<script lang="ts">
	import { beforeNavigate, goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass, labelClass } from '#lib';
	import { formatNextEdition, summarizeDays, WEEKDAYS } from '../../../../lib/paper/schedule';
	import {
		DYNAMIC,
		KINDS,
		LOOK_CHOICES,
		WIDTH_CHOICES,
		WINDOWS,
		type Block,
		type Section
	} from '../../../../lib/paper/layout';
	import { coverageOf, describeReach } from '../../../../lib/paper/coverage';
	import {
		blockTitle,
		describeArchive,
		summarizeBlock,
		summarizeSection
	} from '../../../../lib/paper/summary';
	import { splitTags } from '../../../../lib/paper/layout';
	import PaperOutline from '../../../../lib/settings/PaperOutline.svelte';
	import DrawnPreview from '../../../../lib/settings/DrawnPreview.svelte';
	import { createPreview, type PreviewState } from '../../../../lib/settings/preview';
	import { blockId, type BlockRect } from '../../../../lib/settings/blocks';
	import type { EditionItem } from '../../../../lib/layout/types';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let saving = $state(false);
	let resetting = $state(false);

	const schedule = $derived(data.schedule);
	const timezone = $derived(schedule.timezone);

	// The draft the reader edits (TASK-DK0108). It is the single truth the page
	// draws from, so a Discard is one assignment and a dirty state is a
	// comparison, not a per-keystroke flag. It starts from the saved paper once;
	// `reloadDraft` re-reads it after a save.
	let days = $state<number[]>(untrack(() => [...schedule.days]));
	let time = $state(untrack(() => schedule.time));
	const chosen = $derived(new Set(days));

	// The server merges the draft into the stored layout on save, so a control
	// this page does not offer is carried through untouched. `untrack` says that
	// starting from the saved copy is intended, not a stale read.
	let sections = $state<Section[]>(untrack(() => structuredClone(data.layout.sections)));

	// One save serves the whole page (TASK-DK0108), so one message does too.
	const failed = $derived(form && 'action' in form ? String(form.action) : null);
	const message = $derived(form && 'message' in form ? String(form.message) : null);

	/** Re-read the whole draft from the saved paper (after a save). */
	function reloadDraft() {
		sections = structuredClone(data.layout.sections);
		days = [...data.schedule.days];
		time = data.schedule.time;
	}

	/** Re-read only the layout. A Reset replaces the layout, not the schedule. */
	function reloadLayoutDraft() {
		sections = structuredClone(data.layout.sections);
	}

	/** The saved copy, serialized once: the base every comparison uses. */
	const savedLayout = $derived(JSON.stringify(data.layout.sections));
	const savedSchedule = $derived(
		JSON.stringify({ days: [...data.schedule.days].sort(), time: data.schedule.time })
	);

	const layoutDirty = $derived(JSON.stringify(sections) !== savedLayout);
	const scheduleDirty = $derived(
		JSON.stringify({ days: [...days].sort(), time }) !== savedSchedule
	);
	const dirty = $derived(layoutDirty || scheduleDirty);

	/** How many things are unsaved: the schedule, plus each changed section. */
	const changeCount = $derived.by(() => {
		const before = new Map(
			data.layout.sections.map((one) => [one.key, JSON.stringify(one)])
		);
		const changedSections = sections.filter(
			(one) => before.get(one.key) !== JSON.stringify(one)
		).length;
		const removed = [...before.keys()].filter(
			(key) => !sections.some((one) => one.key === key)
		).length;
		return changedSections + removed + (scheduleDirty ? 1 : 0);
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
	const PAGE_CHOICES = Array.from({ length: 24 }, (_, index) => index + 1);

	function pagesOf(section: Section, index: number): string {
		if (section.pages === DYNAMIC) return index === sections.length - 1 ? DYNAMIC : '1';
		return String(section.pages ?? 1);
	}

	/** The tags the reader has set on any source: the section's choices. */
	const vocabulary = $derived.by(() => {
		const seen = new Map<string, string>();
		for (const source of data.sources) {
			for (const channel of source.channels ?? []) {
				const key = channel.toLowerCase();
				if (!seen.has(key)) seen.set(key, channel);
			}
		}
		return [...seen.values()].sort((a, b) => a.localeCompare(b));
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

	/** Sources to show: the search's matches, plus any already chosen. */
	function sourcesShown(section: Section, key: string): typeof data.sources {
		const chosen = new Set(section.feed?.aliases ?? []);
		const query = (queries[key] ?? '').trim().toLowerCase();
		if (!query) return data.sources;
		return data.sources.filter(
			(source) =>
				chosen.has(source.alias) ||
				`${source.name} ${source.alias} ${(source.channels ?? []).join(' ')}`
					.toLowerCase()
					.includes(query)
		);
	}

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

	function kindsOf(section: Section): string[] {
		return section.feed?.types ?? [];
	}

	/** Every kind offered, plus any kind the saved feed already names. */
	function kindChoices(section: Section): { value: string; label: string }[] {
		const extra = kindsOf(section)
			.filter((kind) => !KINDS.some((known) => known.value === kind))
			.map((kind) => ({ value: kind, label: kind }));
		return [...KINDS, ...extra];
	}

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

	function onSaved(result: { type: string }) {
		saving = false;
		// A full save re-reads the draft from the server. A refusal leaves the
		// reader's edits where they are, so a wrong field can be corrected.
		if (result.type === 'success') reloadDraft();
	}

	/** A page budget is a number or `DYNAMIC`, never the string a select gives. */
	function setPages(section: Section, raw: string) {
		section.pages = raw === DYNAMIC ? DYNAMIC : Number(raw);
	}

	function toggleDay(iso: number, on: boolean) {
		days = on ? [...days, iso].sort((a, b) => a - b) : days.filter((one) => one !== iso);
	}

	function toggleKind(section: Section, kind: string, on: boolean) {
		const current = new Set(kindsOf(section));
		on ? current.add(kind) : current.delete(kind);
		section.feed = { ...(section.feed ?? {}), types: [...current] };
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
	let preview = $state<PreviewState>({ status: 'idle', edition: null, ms: null, message: null });
	let drawn = $state(false);

	// The controller is built once; its name and timezone are the ones the page
	// loaded with, so reading them here is intended (see `untrack` above).
	const composer = createPreview({
		paperName: untrack(() => data.paperName),
		timezone: untrack(() => timezone),
		onstate: (next) => {
			preview = next;
			drawn = next.edition !== null;
		},
		send: async (layout, signal) => {
			const response = await fetch(`/papers/${encodeURIComponent(data.slug)}/settings/preview`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ layout }),
				signal
			});
			if (!response.ok) {
				const body = await response.json().catch(() => null);
				return {
					ok: false as const,
					message:
						body && typeof body.message === 'string'
							? body.message
							: 'The preview is unavailable right now.'
				};
			}
			const body = await response.json();
			return { ok: true as const, detail: body, ms: typeof body.ms === 'number' ? body.ms : undefined };
		}
	});

	/** The draft as the composer reads it: the whole layout, with this page's sections. */
	function draftLayout() {
		return { ...data.layout, sections };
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
	 * `?section=latest` opens that section on load. With no section named, the
	 * first one is open, because a reader who arrives to edit starts at the top.
	 */
	const requested = $derived(page.url.searchParams.get('section'));
	/** What the reader just chose, so a click is not waiting on the URL. */
	let chosenKey = $state<string | null>(null);
	const openKey = $derived(
		chosenKey && sections.some((one) => one.key === chosenKey)
			? chosenKey
			: requested && sections.some((one) => one.key === requested)
				? requested
				: (sections[0]?.key ?? null)
	);

	async function openSection(key: string | null) {
		chosenKey = key;
		const url = new URL(page.url.href);
		if (key) url.searchParams.set('section', key);
		else url.searchParams.delete('section');
		// The open section is view state: a link carries it, a click does not
		// push a history entry or move the reader's scroll.
		await goto(url.href, { replaceState: true, invalidateAll: false });
	}

	/** The block the reader selected on the drawing, and its section. */
	let selected = $state<{ id: string; section: string } | null>(null);

	function chooseBlock(rect: BlockRect) {
		selected = { id: blockId(rect), section: rect.sectionKey };
		openSection(rect.sectionKey);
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

	/** How many items the preview drew for a section, or null before it drew. */
	function printedOf(section: Section): number | null {
		const edition = preview.edition;
		if (!edition) return null;
		const known = edition.items.some((item: EditionItem) => item.sectionKey === section.key);
		if (!known) return 0;
		return edition.items.filter((item: EditionItem) => item.sectionKey === section.key).length;
	}

	// Reset asks once, and names what it replaces (TASK-DK0108).
	let resetDialog = $state<HTMLDialogElement | null>(null);
	const sectionCount = $derived(sections.length);
	const blockTotal = $derived(sections.reduce((sum, one) => sum + blocksOf(one).length, 0));
</script>

<svelte:head>
	<title>Paper settings · The Daily Tea</title>
</svelte:head>

<main class="settings-sheet mx-auto max-w-3xl px-4 py-10 text-(--pp-ink)">
	<header class="border-b-4 border-double border-(--pp-ink) pb-4 text-center">
		<h1 class="settings-title mt-1 text-4xl">Paper settings</h1>
	</header>

	<p class="mt-4 text-sm"><a href="/home" class="underline">← Back to your paper</a></p>

	<form
		method="POST"
		action="?/save"
		class="mt-6"
		data-testid="settings-form"
		use:enhance={() => {
			saving = true;
			return async ({ result, update }) => {
				await update({ reset: false });
				onSaved(result);
			};
		}}
	>
	<div class="surface">
	<div class="draft">
	<section aria-labelledby="schedule" class="mt-2">
		<h2 id="schedule" class="settings-h2 pb-1">Schedule</h2>

		<p role="status" class="mt-3 text-base" data-testid="next-edition">
			{#if schedule.next_compose_at}
				Next edition: <strong>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</strong>
			{:else}
				No edition is scheduled. Save a schedule to start one.
			{/if}
		</p>
		<p class="mt-1 text-sm text-(--pp-ink-2)">
			{summarizeDays(days)} at {time}, {timezone} time. A new edition is waiting the next time you
			visit after it is made.
		</p>

		<div class="mt-4 flex flex-col gap-4">
			<fieldset>
				<legend class="text-sm font-semibold">Days</legend>
				<div class="mt-1.5 flex flex-wrap gap-2">
					{#each WEEKDAYS as day (day.iso)}
						<label
							class="flex items-center gap-1.5 rounded border-2 border-(--pp-edge-2) px-2.5 py-1.5 text-sm has-checked:border-(--pp-coffee) has-checked:bg-(--pp-coffee) has-checked:text-(--pp-paper)"
						>
							<input
								type="checkbox"
								name="day"
								value={day.iso}
								checked={chosen.has(day.iso)}
								onchange={(event) => toggleDay(day.iso, event.currentTarget.checked)}
								class="accent-(--pp-coffee)"
							/>
							<abbr title={day.long} class="no-underline">{day.short}</abbr>
						</label>
					{/each}
				</div>
			</fieldset>

			<label class="flex max-w-48 flex-col gap-1.5 text-sm font-semibold">
				Time ({timezone})
				<input
					type="time"
					name="time"
					required
					bind:value={time}
					step="60"
					class={inputClass}
				/>
			</label>
		</div>
	</section>

	<datalist id="paper-tags">
		{#each vocabulary as tag (tag)}<option value={tag}></option>{/each}
	</datalist>

	<section aria-labelledby="layout" class="mt-10">
		<h2 id="layout" class="settings-h2 pb-1">Layout</h2>
		<p class="mt-2 text-sm text-(--pp-ink-2)">
			Your paper is built from sections, printed in this order. A change applies to the next
			edition; editions already printed keep the shape they were composed with.
		</p>
		<p class="mt-2 text-sm" data-testid="coverage">
			<strong>{coverage.routed}</strong> of <strong>{data.sources.length}</strong> sources print in
			a section.
			{#if coverage.silent.length}
				<span class="text-(--pp-red)">
					{coverage.silent.length}
					{coverage.silent.length === 1 ? 'source is' : 'sources are'} in no section, so
					{coverage.silent.length === 1 ? 'it' : 'they'} will not print. Give
					{coverage.silent.length === 1 ? 'it' : 'them'} a tag on the
					<a class="underline" href="/sources">sources page</a>, or leave a section open to every
					source.
				</span>
			{/if}
		</p>

		<div class="mt-4" data-testid="layout-form">
			<PaperOutline
				{sections}
				{openKey}
				sentence={(section, index) => summarizeSection(section, coverage.sections[index])}
				printed={printedOf}
				onopen={openSection}
				onmove={(index, to) => move(sections, index, to)}
				onremove={removeSection}
			>
				{#snippet editor(section, index)}
					<input type="hidden" name="sections.{index}.key" value={section.key} />
					<label class="flex flex-col gap-1">
						<span class={labelClass}>Section title</span>
						<input
							class={inputClass}
							name="sections.{index}.title"
							bind:value={section.title}
							required
							maxlength="60"
							aria-label="Section {index + 1} title"
						/>
					</label>
					<div class="mt-3 grid gap-3 sm:grid-cols-2">
						<label class="flex flex-col gap-1">
							<span class={labelClass}>Length</span>
							<select
								class={inputClass}
								name="sections.{index}.pages"
								aria-label="Section {index + 1} pages"
								onchange={(event) => setPages(section, event.currentTarget.value)}
							>
								{#each PAGE_CHOICES as count (count)}
									<option value={count} selected={pagesOf(section, index) === String(count)}
										>{count}</option
									>
								{/each}
								{#if index === sections.length - 1}
									<option value={DYNAMIC} selected={pagesOf(section, index) === DYNAMIC}
										>As long as the items need</option
									>
								{/if}
							</select>
						</label>

						<label class="flex flex-col gap-1">
							<span class={labelClass}>How far back</span>
							<select
								class={inputClass}
								name="sections.{index}.window"
								aria-label="Section {index + 1} look back"
								onchange={(event) => (section.window = event.currentTarget.value)}
							>
								{#each windowChoices(section) as one (one.value)}
									<option value={one.value} selected={section.window === one.value}
										>{one.label}</option
									>
								{/each}
							</select>
						</label>
					</div>

					<fieldset class="mt-3">
						<legend class={labelClass}>Tags</legend>
						<p class="mt-1 text-xs text-(--pp-ink-3)">
							Every source that carries one of these tags prints here. Leave it empty and every
							source prints. {describeReach(coverage.sections[index])} reach this section.
						</p>
						<div class="mt-1.5 flex flex-wrap items-center gap-1.5">
							{#each tagsOf(section) as tag (tag)}
								<span class="rounded border border-(--pp-edge-2) px-1.5 text-xs">{tag}</span>
							{/each}
						</div>
						<label class="mt-1.5 flex flex-col gap-1">
							<span class="text-xs text-(--pp-ink-3)">Separate tags with a comma, e.g. Tech, Local.</span>
							<input
								class={inputClass}
								name="sections.{index}.tags"
								value={tagsFieldOf(section)}
								list="paper-tags"
								placeholder="e.g. Tech, Local"
								autocomplete="off"
								aria-label="Section {index + 1} tags"
								oninput={(event) => setTags(section, event.currentTarget.value)}
							/>
						</label>
					</fieldset>

					<fieldset class="mt-3">
						<legend class={labelClass}>Sources</legend>
						<p class="mt-1 text-xs text-(--pp-ink-3)">
							A tag already groups sources. Pin one only when it belongs on this page and no
							tag says so.
						</p>
						<details class="mt-1.5" open={(section.feed?.aliases?.length ?? 0) > 0}>
							<summary class="cursor-pointer text-sm underline">
								Individual sources
								{#if section.feed?.aliases?.length}
									({section.feed.aliases.length} pinned)
								{:else}
									(none)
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
						<div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
							{#each sourcesShown(section, section.key) as source (source.id)}
								<label class="flex items-center gap-1.5 text-sm">
									<input
										type="checkbox"
										name="sections.{index}.sources"
										value={source.alias}
										checked={section.feed?.aliases?.includes(source.alias) ?? false}
										onchange={(event) =>
											toggleSource(section, source.alias, event.currentTarget.checked)}
										class="accent-(--pp-coffee)"
									/>
									{source.name}
								</label>
							{:else}
								<p class="text-sm text-(--pp-ink-3)">
									You follow no sources yet. <a class="underline" href="/sources">Add one</a>.
								</p>
							{/each}
						</div>
						</details>
					</fieldset>

					<fieldset class="mt-3">
						<legend class={labelClass}>What prints</legend>
						<p class="mt-1 text-xs text-(--pp-ink-3)">
							Tick the kinds to keep. Nothing ticked prints every kind.
						</p>
						<div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
							{#each kindChoices(section) as kind (kind.value)}
								<label class="flex items-center gap-1.5 text-sm">
									<input
										type="checkbox"
										name="sections.{index}.types"
										value={kind.value}
										checked={kindsOf(section).includes(kind.value)}
										onchange={(event) =>
											toggleKind(section, kind.value, event.currentTarget.checked)}
										class="accent-(--pp-coffee)"
									/>
									{kind.label}
								</label>
							{/each}
						</div>
					</fieldset>

					{#if blocksOf(section).length}
						<div class="mt-3">
							<p class={labelClass}>Blocks</p>
							<ul class="mt-1.5 flex flex-col gap-2">
								{#each blocksOf(section) as block, at (block.key)}
									<li class="settings-block text-sm" id="block-{section.key}-{block.key}">
										<input
											type="hidden"
											name="sections.{index}.blocks.{at}.key"
											value={block.key}
										/>
										<p class="block-summary" data-testid="block-summary">
											<strong>{blockTitle(block)}</strong>
											{#if blocksOf(section).length > 1}
												{at + 1} of {blocksOf(section).length} ·
											{/if}
											{summarizeBlock(block)}
										</p>
										<div class="mt-1 flex flex-wrap items-center gap-2">
											<label class="flex items-center gap-1.5">
												Look
												<select
													name="sections.{index}.blocks.{at}.look"
													value={block.look ?? 'auto'}
													onchange={(event) => (block.look = event.currentTarget.value)}
													class="max-w-40 border border-(--pp-edge-2) bg-(--pp-paper) px-1.5 py-1"
													title={LOOK_CHOICES.find(
														(choice) => choice.value === (block.look ?? 'auto')
													)?.hint}
													aria-label="{blockTitle(block)} look"
												>
													{#each LOOK_CHOICES as choice (choice.value)}
														<option value={choice.value}>{choice.label}</option>
													{/each}
												</select>
											</label>
											<label class="flex items-center gap-1.5">
												Width
												<select
													name="sections.{index}.blocks.{at}.width"
													value={block.width ?? 'auto'}
													onchange={(event) => (block.width = event.currentTarget.value)}
													class="border border-(--pp-edge-2) bg-(--pp-paper) px-1.5 py-1"
													title={WIDTH_CHOICES.find(
														(choice) => choice.value === (block.width ?? 'auto')
													)?.hint}
													aria-label="{blockTitle(block)} width"
												>
													{#each WIDTH_CHOICES as choice (choice.value)}
														<option value={choice.value}>{choice.label}</option>
													{/each}
												</select>
											</label>
											<label class="flex items-center gap-1.5">
												Items
												<input
													type="number"
													min="1"
													max="30"
													name="sections.{index}.blocks.{at}.max"
													value={block.max ?? 1}
													oninput={(event) => (block.max = Number(event.currentTarget.value))}
													class="w-16 border border-(--pp-edge-2) bg-(--pp-paper) px-1.5 py-1"
													aria-label="{blockTitle(block)} items"
												/>
											</label>
											<span class="ml-auto flex gap-1">
												<button
													type="button"
													class="rounded border border-(--pp-edge-2) px-2 py-0.5 disabled:opacity-40"
													disabled={at === 0}
													onclick={() => move(blocksOf(section), at, at - 1)}
													aria-label="Move {blockTitle(block)} up">↑</button
												>
												<button
													type="button"
													class="rounded border border-(--pp-edge-2) px-2 py-0.5 disabled:opacity-40"
													disabled={at === blocksOf(section).length - 1}
													onclick={() => move(blocksOf(section), at, at + 1)}
													aria-label="Move {blockTitle(block)} down">↓</button
												>
											</span>
										</div>
										<label class="mt-1.5 flex items-start gap-1.5 text-xs text-(--pp-ink-2)">
											<input
												type="checkbox"
												name="sections.{index}.blocks.{at}.allow_archive"
												onchange={(event) =>
													(block.allow_archive = event.currentTarget.checked)}
												class="mt-0.5 accent-(--pp-coffee)"
												aria-describedby="archive-rule-{section.key}-{block.key}"
											/>
											<span>
												<span class="font-semibold">Also use the archive</span>
												<span
													id="archive-rule-{section.key}-{block.key}"
													data-testid="archive-rule"
												>
													— {describeArchive(block, section.window)}
												</span>
											</span>
										</label>
									</li>
								{/each}
							</ul>
						</div>
					{/if}
				{/snippet}
			</PaperOutline>
		</div>
	</section>

				<div class="mt-2 flex flex-wrap items-center gap-3">
				<button
					type="button"
					class="add-section rounded-md border-2 border-(--pp-coffee) px-3 py-2 font-ui text-[11px] font-semibold tracking-[0.18em] uppercase"
					onclick={addSection}>Add a section</button
				>
				<button
					type="button"
					class="reset-link text-sm text-(--pp-ink-2) underline decoration-(--pp-edge-2) underline-offset-4"
					onclick={() => resetDialog?.showModal()}>Reset to the Front page preset</button
				>
			</div>
	</div>

	<aside class="drawing" aria-label="The paper, drawn">
		<DrawnPreview
			edition={preview.edition}
			status={preview.status}
			message={preview.message}
			paperName={data.paperName}
			activeId={selected?.id ?? null}
			{labelOf}
			onselect={chooseBlock}
		/>
	</aside>
	</div>

		{#if failed === 'save'}
			<p role="alert" class="mt-3 text-sm text-(--pp-red)">{message}</p>
		{/if}

		<!-- One save, one dirty state (TASK-DK0108). Sticky so it is in reach on
		     a page that can run to 24 sections. -->
		<div class="save-bar" data-testid="save-bar">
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
	</form>

	<dialog
		bind:this={resetDialog}
		class="reset-dialog"
		aria-labelledby="reset-title"
		data-testid="reset-dialog"
	>
		<form
			method="POST"
			action="?/reset"
			use:enhance={() => {
				resetting = true;
				return async ({ update }) => {
					await update({ reset: false });
					resetting = false;
					reloadLayoutDraft();
					resetDialog?.close();
				};
			}}
		>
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
</main>
<style>
	/*
	 * Settings is a page of the paper (ADR-0043 §Design): the paper ground, the
	 * house faces, and rules instead of fills. Everything here comes from a token
	 * the rest of the app already sets, so a later theme reaches this surface too.
	 */
	.settings-sheet {
		background: var(--pp-paper);
		font-family: var(--font-body);
		/* Room for the sticky save bar, so the last section can scroll clear of
		   it rather than behind it. */
		padding-bottom: 5.5rem;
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
	@media (min-width: 900px) {
		.surface {
			grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
			gap: 2rem;
		}
		.drawing {
			position: sticky;
			top: 1rem;
			border-left: 1px solid var(--pp-edge-2);
			padding-left: 2rem;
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

	/* A section is a ruled block, not a raised card. */
	.settings-section {
		border: 1px solid var(--pp-edge-2);
		border-top-width: 3px;
		border-top-color: var(--pp-ink);
		background: var(--pp-paper);
	}

	/* A block is a row in a ruled list, like a classifieds column. */
	.settings-block {
		border-top: 1px solid var(--pp-edge-2);
		padding-top: 0.5rem;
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

	.block-summary strong {
		color: var(--pp-ink);
		font-family: var(--font-ui);
		font-size: 0.82rem;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}

	.settings-sheet :is(input, select) {
		font-family: var(--font-ui);
	}

	/* One save, always in reach on a page that can run to 24 sections. */
	.save-bar {
		position: sticky;
		bottom: 0;
		z-index: 2;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		margin-top: 1.5rem;
		padding: 0.75rem 0;
		background: var(--pp-paper);
		border-top: 1px solid var(--pp-edge-2);
	}

	.save-hint {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.8rem;
		color: var(--pp-ink-3);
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
	}

	.discard {
		font-family: var(--font-ui);
		font-size: 0.8rem;
		color: var(--pp-ink-2);
		text-decoration: underline;
		text-underline-offset: 3px;
	}

	.reset-link {
		font-family: var(--font-ui);
	}

	/* The reset confirmation is a sheet of paper, like every other surface. */
	.reset-dialog {
		max-width: 30rem;
		padding: 1.5rem;
		color: var(--pp-ink);
		background: var(--pp-paper);
		border: 1px solid var(--pp-edge-2);
		border-radius: 6px;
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
