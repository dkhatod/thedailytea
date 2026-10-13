<script lang="ts">
	import { onMount } from 'svelte';
	import Colophon from './Colophon.svelte';
	import EndOfEdition from './EndOfEdition.svelte';
	import { formatWeekday } from './format';
	import Masthead from './Masthead.svelte';
	import { buildPagePlan, spanClass } from './plan';
	import SectionBlock from './SectionBlock.svelte';
	import type { EditionPageData } from './types';

	let { slug, edition, previous }: EditionPageData = $props();

	const plan = $derived(buildPagePlan(edition));
	const base = $derived(`/papers/${slug}/editions`);
	const here = $derived(`${base}/${edition.number}`);
	const sections = $derived(plan.rows.flat());

	// Esc closes a zoomed story, back to the section it came from.
	function closeZoom(event: KeyboardEvent): void {
		if (event.key !== 'Escape' || !location.hash.startsWith('#story-')) return;
		const story = document.getElementById(location.hash.slice(1));
		const heading = story?.closest('section')?.getAttribute('aria-labelledby');
		location.hash = heading ?? '';
	}

	// Printing needs JavaScript, so print buttons only exist once it can work.
	let canPrint = $state(false);
	onMount(() => {
		canPrint = true;
	});
</script>

<svelte:window onkeydown={closeZoom} />

<div class="font-body min-h-screen bg-(--desk) px-0 py-0 text-(--ink) sm:px-6 sm:py-8 print:p-0">
	<a
		href="#edition"
		class="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:bg-(--paper) focus:px-3 focus:py-2"
	>
		Skip to today's edition
	</a>

	<div
		class={[
			'newsprint mx-auto px-5 py-6 shadow-[0_2px_18px_rgb(0_0_0/0.25)] sm:px-10 sm:py-8 print:max-w-none print:p-0 print:shadow-none',
			plan.narrow ? 'max-w-3xl' : 'max-w-[1248px]'
		]}
	>
		<Masthead
			paperName={edition.paperName}
			number={edition.number}
			localDate={edition.localDate}
			composedAt={edition.composedAt}
			timezone={edition.timezone}
			stories={plan.itemCount}
			sources={plan.sourceCount}
			sections={sections.length}
		/>

		<nav
			aria-label="Edition tools"
			class="flex items-baseline justify-end gap-5 border-b border-(--rule-strong) py-2 text-sm print:hidden"
		>
			{#if canPrint}
				<button
					type="button"
					onclick={() => window.print()}
					class="underline underline-offset-4 hover:no-underline">Print edition</button
				>
			{/if}
			<a href={base} class="underline underline-offset-4 hover:no-underline">Past editions</a>
		</nav>

		<main id="edition" class="pt-8">
			{#if plan.notice}
				<p class="mb-8 border-l-2 border-(--rule-strong) pl-3 text-[0.95rem] text-(--ink-soft)">
					{plan.notice}
				</p>
			{/if}

			{#if plan.format === 'quiet'}
				<p class="font-headline py-16 text-center text-3xl">Nothing new today.</p>
			{:else}
				<div class="space-y-12">
					{#each plan.rows as row (row[0].key)}
						<div class="grid grid-cols-1 gap-x-8 gap-y-12 min-[720px]:grid-cols-12">
							{#each row as section (section.key)}
								<div class={spanClass(section.span)}>
									<SectionBlock
										{section}
										timezone={edition.timezone}
										localDate={edition.localDate}
										regenerateAction="{here}/regenerate"
									/>
								</div>
							{/each}
						</div>
					{/each}
				</div>
			{/if}

			<EndOfEdition
				weekday={formatWeekday(edition.localDate)}
				finishAction="{here}/finish"
				{canPrint}
			/>
		</main>

		<Colophon
			items={edition.items}
			notices={edition.notices ?? []}
			composedAt={edition.composedAt}
			timezone={edition.timezone}
			{previous}
			{base}
		/>
	</div>
</div>
