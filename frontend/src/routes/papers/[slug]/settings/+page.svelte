<script lang="ts">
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
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let saving = $state(false);
	let savingLayout = $state(false);
	let resetting = $state(false);

	const schedule = $derived(data.schedule);
	const chosen = $derived(new Set(schedule.days));

	// The draft the reader edits. The server merges it into the stored layout on
	// save, so a control this page does not offer is carried through untouched.
	// The draft starts from the saved paper once; `reloadDraft` re-reads it after
	// a save. `untrack` says that capture is intended, not a stale read.
	let sections = $state<Section[]>(untrack(() => structuredClone(data.layout.sections)));

	const saved = $derived(form && 'saved' in form ? String(form.saved) : null);
	// One `form` object serves both cards, so each message names its action.
	const failed = $derived(form && 'action' in form ? String(form.action) : null);
	const message = $derived(form && 'message' in form ? String(form.message) : null);

	/** Re-read the draft from the saved paper (after a save or a reset). */
	function reloadDraft() {
		sections = structuredClone(data.layout.sections);
	}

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

	function onLayoutSaved(result: { type: string }) {
		savingLayout = false;
		if (result.type === 'success') reloadDraft();
	}
</script>

<svelte:head>
	<title>Paper settings · The Daily Tea</title>
</svelte:head>

<main class="settings-sheet mx-auto max-w-3xl px-4 py-10 text-(--pp-ink)">
	<header class="border-b-4 border-double border-(--pp-ink) pb-4 text-center">
		<h1 class="settings-title mt-1 text-4xl">Paper settings</h1>
	</header>

	<p class="mt-4 text-sm"><a href="/home" class="underline">← Back to your paper</a></p>

	<section aria-labelledby="schedule" class="mt-6">
		<h2 id="schedule" class="settings-h2 pb-1">Schedule</h2>

		<p role="status" class="mt-3 text-base" data-testid="next-edition">
			{#if schedule.next_compose_at}
				Next edition: <strong>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</strong>
			{:else}
				No edition is scheduled. Save a schedule to start one.
			{/if}
		</p>
		<p class="mt-1 text-sm text-(--pp-ink-2)">
			{summarizeDays(schedule.days)} at {schedule.time}, {schedule.timezone} time. A new edition is
			waiting the next time you visit after it is made.
		</p>

		<form
			method="POST"
			action="?/schedule"
			class="mt-4 flex flex-col gap-4"
			use:enhance={() => {
				saving = true;
				return async ({ update }) => {
					// Keep the user's edits on failure; reload the server data on success.
					await update({ reset: false });
					saving = false;
				};
			}}
		>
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
								class="accent-(--pp-coffee)"
							/>
							<abbr title={day.long} class="no-underline">{day.short}</abbr>
						</label>
					{/each}
				</div>
			</fieldset>

			<label class="flex max-w-48 flex-col gap-1.5 text-sm font-semibold">
				Time ({schedule.timezone})
				<input type="time" name="time" required value={schedule.time} step="60" class={inputClass} />
			</label>

			<div class="max-w-48">
				<button disabled={saving} class={buttonClass}>Save schedule</button>
			</div>

			{#if failed === 'schedule'}
				<p role="alert" class="text-sm text-(--pp-red)">{message}</p>
			{:else if saved === 'schedule'}
				<p role="status" class="text-sm text-(--pp-ink-2)">Schedule saved.</p>
			{/if}
		</form>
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

		<form
			method="POST"
			action="?/layout"
			class="mt-4 flex flex-col gap-5"
			data-testid="layout-form"
			use:enhance={() => {
				savingLayout = true;
				return async ({ result, update }) => {
					await update({ reset: false });
					onLayoutSaved(result);
				};
			}}
		>
			{#each sections as section, index (section.key)}
				<article class="settings-section p-4" data-testid="section-card">
					<input type="hidden" name="sections.{index}.key" value={section.key} />

					<div class="flex items-end gap-2">
						<label class="flex flex-1 flex-col gap-1">
							<span class={labelClass}>Section title</span>
							<input
								class={inputClass}
								name="sections.{index}.title"
								value={section.title}
								required
								maxlength="60"
								aria-label="Section {index + 1} title"
							/>
						</label>
						<div class="flex gap-1 pb-1">
							<button
								type="button"
								class="rounded border border-(--pp-edge-2) px-2 py-1 text-sm disabled:opacity-40"
								disabled={index === 0}
								onclick={() => move(sections, index, index - 1)}
								aria-label="Move {section.title} up">↑</button
							>
							<button
								type="button"
								class="rounded border border-(--pp-edge-2) px-2 py-1 text-sm disabled:opacity-40"
								disabled={index === sections.length - 1}
								onclick={() => move(sections, index, index + 1)}
								aria-label="Move {section.title} down">↓</button
							>
							<button
								type="button"
								class="rounded border border-(--pp-edge-2) px-2 py-1 text-sm disabled:opacity-40"
								disabled={sections.length === 1}
								onclick={() => removeSection(index)}
								aria-label="Remove {section.title}">Remove</button
							>
						</div>
					</div>

					<p class="section-summary mt-2" data-testid="section-summary">
						{summarizeSection(section, coverage.sections[index])}
					</p>

					<div class="mt-3 grid gap-3 sm:grid-cols-2">
						<label class="flex flex-col gap-1">
							<span class={labelClass}>Length</span>
							<select
								class={inputClass}
								name="sections.{index}.pages"
								aria-label="Section {index + 1} pages"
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
									<li class="settings-block text-sm">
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
												checked={block.allow_archive ?? false}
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
				</article>
			{/each}

			<div class="flex flex-wrap items-center gap-3">
				<button
					type="button"
					class="rounded-md border-2 border-(--pp-coffee) px-3 py-2 font-ui text-[11px] font-semibold tracking-[0.18em] uppercase"
					onclick={addSection}>Add a section</button
				>
				<div class="w-48">
					<button disabled={savingLayout} class={buttonClass}>Save layout</button>
				</div>
			</div>

			{#if failed === 'layout'}
				<p role="alert" class="text-sm text-(--pp-red)">{message}</p>
			{:else if saved === 'layout'}
				<p role="status" class="text-sm text-(--pp-ink-2)">Layout saved. It applies to the next edition.</p>
			{/if}
		</form>

		<form
			method="POST"
			action="?/reset"
			class="mt-3"
			use:enhance={() => {
				resetting = true;
				return async ({ update }) => {
					await update({ reset: false });
					resetting = false;
					reloadDraft();
				};
			}}
		>
			<button
				class="text-sm text-(--pp-ink-2) underline decoration-(--pp-edge-2) underline-offset-4 disabled:opacity-40"
				disabled={resetting}>Reset to the Front page preset</button
			>
		</form>
	</section>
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
</style>
