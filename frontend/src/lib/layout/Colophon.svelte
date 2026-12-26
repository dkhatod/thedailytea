<script lang="ts">
	import { formatClock, formatShortDate } from './format';
	import type { CutCounts, EditionItem, EditionLink, SourceNotice } from './types';
	import { describeCuts, summariseSources } from './plan';
	import CreditLine from './CreditLine.svelte';
	import type { Credit } from './credits';

	interface Props {
		items: EditionItem[];
		notices: SourceNotice[];
		composedAt: string;
		timezone: string;
		previous: EditionLink | null;
		base: string;
		/** Why items did not print, when the API reported cuts. */
		cuts?: CutCounts;
		/** Source credits stated by the edition's frozen source snapshot. */
		credits?: Credit[];
	}

	let { items, notices, composedAt, timezone, previous, base, cuts, credits = [] }: Props = $props();

	const sources = $derived(summariseSources(items));
	// Say so when the time is UTC: the API has no owner timezone yet.
	const whyShort = $derived(describeCuts(items.length, cuts));
	const composed = $derived(
		`${formatClock(composedAt, timezone)}${timezone === 'UTC' ? ' UTC' : ''}`
	);
</script>

<footer class="@container mt-4 border-t-[3px] border-double border-(--rule-strong) pt-4">
	<div class="grid gap-x-8 gap-y-6 @xl:grid-cols-2">
		<section aria-labelledby="how-made">
			<h2 id="how-made" class="font-label text-[11px] font-bold tracking-[0.25em] uppercase">
				How this edition was made
			</h2>
			{#if whyShort}
				<p class="mt-2 text-[13px] leading-[1.58] text-justify font-semibold">{whyShort}</p>
			{/if}
			<p class="mt-2 text-[13px] leading-[1.58] text-justify">
				Composed at {composed} from the sources in your paper. Stories
				appear in the order of your layout settings, not by popularity or engagement, and
				nothing is ranked by a system you can't see.
			</p>
		</section>

		<section aria-labelledby="sources-this-morning">
			<div class="flex items-baseline justify-between">
				<h2
					id="sources-this-morning"
					class="font-label text-[11px] font-bold tracking-[0.25em] uppercase"
				>
					Sources this morning
				</h2>
				<p class="font-label text-[10px] tracking-[0.14em] text-(--muted) uppercase">
					Updated {composed}
				</p>
			</div>
			<ul class="mt-3 divide-y divide-(--rule) border-y border-(--rule)">
				{#each sources as row (row.name)}
					<li class="flex items-baseline justify-between gap-4 py-2">
						<span class="text-[13px]">{row.name}</span>
						<span
							class="font-label text-[10px] tracking-[0.14em] text-(--muted) uppercase"
						>
							{row.sources}
							{row.sources === 1 ? 'source' : 'sources'} · {row.items}
							{row.items === 1 ? 'item' : 'items'}
						</span>
					</li>
				{/each}
				{#each notices as notice (notice.source)}
					<li class="flex items-baseline justify-between gap-4 py-2">
						<span class="text-[13px]">{notice.source}</span>
						<span class="font-label text-[10px] tracking-[0.14em] text-(--accent) uppercase"
							>No response</span
						>
					</li>
				{/each}
			</ul>
		</section>
	</div>

	<nav
		aria-label="Editions"
		class="font-label mt-5 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 border-t border-(--rule) pt-3 text-[10px] tracking-[0.14em] uppercase print:hidden"
	>
		<p class="flex flex-wrap items-baseline gap-x-4">
			<span class="text-(--muted)">Past editions:</span>
			{#if previous}
				<a href="{base}/{previous.number}" class="underline underline-offset-4">
					No. {previous.number} · {formatShortDate(previous.localDate)}
				</a>
			{/if}
		</p>
		<p class="text-(--muted)">The Daily Tea · Self-hosted</p>
	</nav>
	<CreditLine {credits} />
</footer>
