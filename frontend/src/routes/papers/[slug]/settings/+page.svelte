<script lang="ts">
	import { untrack } from 'svelte';
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass, labelClass } from '#lib';
	import { formatNextEdition, summarizeDays, WEEKDAYS } from '../../../../lib/paper/schedule';
	import {
		DYNAMIC,
		KINDS,
		WINDOWS,
		type Block,
		type Section
	} from '../../../../lib/paper/layout';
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

<main class="mx-auto max-w-3xl px-4 py-10 font-serif text-neutral-900">
	<header class="border-b-4 border-double border-neutral-800 pb-4 text-center">
		<h1 class="mt-1 text-4xl font-bold tracking-tight">Paper settings</h1>
	</header>

	<p class="mt-4 text-sm"><a href="/home" class="underline">← Back to your paper</a></p>

	<section aria-labelledby="schedule" class="mt-6">
		<h2 id="schedule" class="border-b border-neutral-400 pb-1 text-xl font-bold">Schedule</h2>

		<p role="status" class="mt-3 text-base" data-testid="next-edition">
			{#if schedule.next_compose_at}
				Next edition: <strong>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</strong>
			{:else}
				No edition is scheduled. Save a schedule to start one.
			{/if}
		</p>
		<p class="mt-1 text-sm text-neutral-700">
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
							class="flex items-center gap-1.5 rounded border-2 border-neutral-500 px-2.5 py-1.5 text-sm has-checked:border-neutral-900 has-checked:bg-neutral-900 has-checked:text-white"
						>
							<input
								type="checkbox"
								name="day"
								value={day.iso}
								checked={chosen.has(day.iso)}
								class="accent-neutral-900"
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
				<p role="alert" class="text-sm text-red-700">{message}</p>
			{:else if saved === 'schedule'}
				<p role="status" class="text-sm text-neutral-700">Schedule saved.</p>
			{/if}
		</form>
	</section>

	<section aria-labelledby="layout" class="mt-10">
		<h2 id="layout" class="border-b border-neutral-400 pb-1 text-xl font-bold">Layout</h2>
		<p class="mt-2 text-sm text-neutral-700">
			Your paper is built from sections, printed in this order. A change applies to the next
			edition; editions already printed keep the shape they were composed with.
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
				<article class="border border-neutral-300 bg-neutral-50/60 p-4" data-testid="section-card">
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
								class="rounded border border-neutral-500 px-2 py-1 text-sm disabled:opacity-40"
								disabled={index === 0}
								onclick={() => move(sections, index, index - 1)}
								aria-label="Move {section.title} up">↑</button
							>
							<button
								type="button"
								class="rounded border border-neutral-500 px-2 py-1 text-sm disabled:opacity-40"
								disabled={index === sections.length - 1}
								onclick={() => move(sections, index, index + 1)}
								aria-label="Move {section.title} down">↓</button
							>
							<button
								type="button"
								class="rounded border border-neutral-500 px-2 py-1 text-sm disabled:opacity-40"
								disabled={sections.length === 1}
								onclick={() => removeSection(index)}
								aria-label="Remove {section.title}">Remove</button
							>
						</div>
					</div>

					<div class="mt-3 grid gap-3 sm:grid-cols-2">
						<label class="flex flex-col gap-1">
							<span class={labelClass}>Pages</span>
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
										>As needed</option
									>
								{/if}
							</select>
						</label>

						<label class="flex flex-col gap-1">
							<span class={labelClass}>Look back</span>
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
						<legend class={labelClass}>Sources</legend>
						<p class="mt-1 text-xs text-neutral-600">
							None chosen means every source you follow. Chosen sources print here instead.
						</p>
						<div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
							{#each data.sources as source (source.id)}
								<label class="flex items-center gap-1.5 text-sm">
									<input
										type="checkbox"
										name="sections.{index}.sources"
										value={source.alias}
										checked={section.feed?.aliases?.includes(source.alias) ?? false}
										class="accent-neutral-900"
									/>
									{source.name}
								</label>
							{:else}
								<p class="text-sm text-neutral-600">
									You follow no sources yet. <a class="underline" href="/sources">Add one</a>.
								</p>
							{/each}
						</div>
					</fieldset>

					<fieldset class="mt-3">
						<legend class={labelClass}>Kinds</legend>
						<div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
							{#each kindChoices(section) as kind (kind.value)}
								<label class="flex items-center gap-1.5 text-sm">
									<input
										type="checkbox"
										name="sections.{index}.types"
										value={kind.value}
										checked={kindsOf(section).includes(kind.value)}
										class="accent-neutral-900"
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
									<li
										class="flex flex-wrap items-center gap-2 border-t border-neutral-200 pt-2 text-sm"
									>
										<input type="hidden" name="sections.{index}.blocks.{at}.key" value={block.key} />
										<span class="min-w-24 font-semibold capitalize">{block.style ?? 'story'}</span>
										<label class="flex items-center gap-1.5">
											Most items
											<input
												type="number"
												min="1"
												max="30"
												name="sections.{index}.blocks.{at}.max"
												value={block.max ?? 1}
												class="w-16 border border-neutral-400 bg-white px-1.5 py-1"
												aria-label="{block.style ?? 'story'} most items"
											/>
										</label>
										<label class="flex items-center gap-1.5">
											<input
												type="checkbox"
												name="sections.{index}.blocks.{at}.allow_archive"
												checked={block.allow_archive ?? false}
												class="accent-neutral-900"
											/>
											Allow older stories
										</label>
										<span class="ml-auto flex gap-1">
											<button
												type="button"
												class="rounded border border-neutral-500 px-2 py-0.5 disabled:opacity-40"
												disabled={at === 0}
												onclick={() => move(blocksOf(section), at, at - 1)}
												aria-label="Move {block.style ?? block.key} up">↑</button
											>
											<button
												type="button"
												class="rounded border border-neutral-500 px-2 py-0.5 disabled:opacity-40"
												disabled={at === blocksOf(section).length - 1}
												onclick={() => move(blocksOf(section), at, at + 1)}
												aria-label="Move {block.style ?? block.key} down">↓</button
											>
										</span>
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
					class="rounded border-2 border-neutral-600 px-3 py-2 text-sm font-semibold"
					onclick={addSection}>Add a section</button
				>
				<div class="w-48">
					<button disabled={savingLayout} class={buttonClass}>Save layout</button>
				</div>
			</div>

			{#if failed === 'layout'}
				<p role="alert" class="text-sm text-red-700">{message}</p>
			{:else if saved === 'layout'}
				<p role="status" class="text-sm text-neutral-700">Layout saved. It applies to the next edition.</p>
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
				class="text-sm underline decoration-neutral-400 underline-offset-4 disabled:opacity-40"
				disabled={resetting}>Reset to the Front page preset</button
			>
		</form>
	</section>
</main>
