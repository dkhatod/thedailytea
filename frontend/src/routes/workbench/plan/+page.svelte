<script lang="ts">
	import Reader from '#lib/reader/Reader.svelte';
	import type { PageProps } from './$types';

	import { page } from '$app/state';

	let { data }: PageProps = $props();

	/**
	 * `?chrome=0` hides this page's own header and nav, so a screenshot (or a reader looking over
	 * someone's shoulder) sees the paper and not the harness. The dev header is what made the
	 * owner ask "why is the header of the file so large?" - it is the harness, not paper furniture
	 * (TASK-DK0338), and every capture from now on should pass the flag.
	 */
	const bare = $derived(page.url.searchParams.get('chrome') === '0');

	/**
	 * One intent plan, in the product's reader (TASK-DK0310, dev only).
	 *
	 * The paper below is `Reader.svelte` — the same component the product renders — fed by
	 * `editionFromPlan` instead of a stored edition. Nothing is composed here and nothing is
	 * written; the plan is a file.
	 *
	 * The notes are part of the drawing, not a disclaimer added afterwards: the two numbers the
	 * plan does not carry (a row's lines, a story's section key) are derived, and a reader
	 * looking at an estimate is told which.
	 */
</script>

<svelte:head>
	<title>Plan in the reader · The Daily Tea</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="mx-auto max-w-[86rem]" class:px-6={!bare} class:py-6={!bare}>
	{#if !bare}
	<header class="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-(--rule-strong) pb-3">
		<div>
			<p class="font-label text-[10px] tracking-[0.22em] uppercase text-(--ink-soft)">
				Dev only · an intent plan, not a stored edition
			</p>
			<h1 class="font-headline text-2xl">A plan in the real reader</h1>
		</div>
		<nav class="flex flex-wrap gap-2 text-sm">
			{#each data.snapshots as entry (entry.snapshot)}
				<span class="flex items-center gap-1">
					<a
						class="rounded border border-(--rule) px-2 py-1 hover:bg-(--wash)"
						class:bg-(--wash)={entry.snapshot === data.chosen}
						href="?snapshot={entry.snapshot}&shape={data.shape}">{entry.snapshot}</a
					>
					{#each entry.shapes as shape (shape)}
						<a
							class="rounded px-1 py-0.5 text-xs text-(--ink-soft) hover:text-(--ink)"
							class:underline={entry.snapshot === data.chosen && shape === data.shape}
							href="?snapshot={entry.snapshot}&shape={shape}">{shape}</a
						>
					{/each}
				</span>
			{/each}
		</nav>
	</header>
	{/if}

	{#if data.missing}
		<p
			class="rounded border border-(--rule-strong) bg-(--wash) p-4 font-body text-sm"
			data-plan-refused
		>
			{data.missing}
		</p>
	{:else if data.data && data.notes}
		<ul class="mb-6 grid gap-1 font-body text-xs text-(--ink-soft)" data-plan-notes>
			{#if data.notes.rowsAreEstimated}
				<li>
					Row heights are <strong>estimated</strong> from each row's own text and its page's
					measure: the plan states no per-row <code>lines</code>. A paragraph the plan split
					across two pages is the exception: its halves print the plan's own lines, cut at
					the plan's own line.
				</li>
			{/if}
			{#if data.notes.sectionsAreStories}
				<li>
					Sections are the plan's <strong>stories</strong>, so the running head and the index
					print the story each page carries.
				</li>
			{/if}
			{#if data.notes.emptyPages.length}
				<li>Pages with no rows: {data.notes.emptyPages.join(', ')}.</li>
			{/if}
			{#if data.notes.held.length}
				<li>
					Held, so not drawn: {data.notes.held
						.map((entry) => `${entry.title} (${entry.code})`)
						.join('; ')}.
				</li>
			{/if}
		</ul>
		<div data-plan-reader>
			<Reader data={data.data} />
		</div>
	{/if}
</div>
