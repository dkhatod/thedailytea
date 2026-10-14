<script lang="ts">
	import type { Snippet } from 'svelte';
	import { formatLongDate } from './format';
	import Masthead from './Masthead.svelte';
	import { pageIdFor, sectionMeta, type PlacedSection } from './plan';

	interface Props {
		/** Page id and label, e.g. "A1". */
		label: string;
		/** The section this sheet carries; null for the back page. */
		section: PlacedSection | null;
		/** Only the first sheet carries the nameplate. */
		first: boolean;
		paperName: string;
		number: number;
		localDate: string;
		stories: number;
		sources: number;
		/** Heading text when the sheet has no section (the back page). */
		title?: string;
		children: Snippet;
	}

	let {
		label,
		section,
		first,
		paperName,
		number,
		localDate,
		stories,
		sources,
		title = '',
		children
	}: Props = $props();

	const pageId = $derived(pageIdFor(label));
	const meta = $derived(section ? sectionMeta(section) : '');
	const headingId = $derived(section ? `section-${section.key}` : 'about-this-edition');
	const heading = $derived(section ? section.title : title);
</script>

<div id={pageId} class="sheet scroll-mt-16">
	{#if first}
		<Masthead {paperName} {number} {localDate} {label} {stories} {sources} />
	{:else}
		<!-- Inside pages: a running head, as on a printed page. -->
		<p
			class="font-label flex justify-between border-b border-(--rule-strong) pb-1 text-[10px] tracking-[0.22em] uppercase"
		>
			<span>{label}</span>
			<span>The Daily Tea · {formatLongDate(localDate)}</span>
			<span>No. {number}</span>
		</p>
	{/if}

	{#if heading}
		<!-- The section head: letter-spaced name between ornamented rules. -->
		<div class="my-4 flex items-center gap-3 text-center">
			<span class="h-px flex-1 bg-(--rule-strong)"></span>
			<span aria-hidden="true" class="text-(--muted)">❖</span>
			<h2 id={headingId} class="font-label text-[14px] font-bold tracking-[0.4em] uppercase">
				{heading}
			</h2>
			<span aria-hidden="true" class="text-(--muted)">❖</span>
			<span class="h-px flex-1 bg-(--rule-strong)"></span>
		</div>
		{#if meta}
			<p
				class="font-headline -mt-2 mb-4 text-center text-[13px] text-(--muted) italic"
			>
				{meta}
			</p>
		{/if}
	{/if}

	{@render children()}

	<p
		class="font-label absolute bottom-2.5 left-0 w-full text-center text-[10px] tracking-[0.2em] text-(--muted)"
	>
		— {label} —
	</p>
</div>
