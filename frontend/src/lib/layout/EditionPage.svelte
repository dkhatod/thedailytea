<script lang="ts">
	import { onMount } from 'svelte';
	import Colophon from './Colophon.svelte';
	import EditionStamp from './EditionStamp.svelte';
	import { stampHeaderOf } from './editionStamp';
	import { labHref } from './replayLab';
	import { orderClass } from './columns';
	import QuietNotice from './QuietNotice.svelte';
	import EndOfEdition from './EndOfEdition.svelte';
	import { estimateSheetHeight } from './estimate';
	import { formatShortDate, formatWeekday } from './format';
	import { assignColumns, buildPagePlan, pageIdFor, sheetLetter } from './plan';
	import type { PlacedSection } from './plan';
	import { printPath, readerBase, readerPath, settingsPath } from '../paper/routes';
	import SectionBlock from './SectionBlock.svelte';
	import Sheet from './Sheet.svelte';
	import { popoverOwnsEscape } from './why';
	import type { EditionPageData } from './types';

	let { slug, edition, previous, editions, hasMore, nextEdition = null, editionStamp = null }: EditionPageData =
		$props();

	const plan = $derived(buildPagePlan(edition));
	const stampHeader = $derived(stampHeaderOf(edition));
	const base = $derived(readerBase(slug));
	const here = $derived(readerPath(slug, edition.number));

	// One sheet per section (A1, B1, C1...), the masthead on the first, and a
	// back page. A quiet day is the masthead sheet alone, then the back page.
	interface Page {
		label: string;
		section: PlacedSection | null;
		kind: 'section' | 'quiet' | 'back';
	}

	const pages = $derived.by((): Page[] => {
		const sections: Page[] =
			plan.format === 'quiet'
				? [{ label: 'A1', section: null, kind: 'quiet' }]
				: plan.rows.flat().map((section, index) => ({
						label: `${sheetLetter(index)}1`,
						section,
						kind: 'section'
					}));
		return [...sections, { label: 'Back page', section: null, kind: 'back' }];
	});

	// Pages go under whichever column is shorter, so a long page never holds up
	// the next. Estimated heights place them on the server; once the browser has
	// laid the pages out, their real heights replace the estimate.
	let measured = $state<number[] | null>(null);
	const heights = $derived(
		measured && measured.length === pages.length
			? measured
			: pages.map((page, index) =>
					page.kind === 'back' ? 700 : estimateSheetHeight(page.section, index === 0)
				)
	);
	const columnOf = $derived(assignColumns(heights));
	const left = $derived(pages.map((page, index) => ({ page, index })).filter((e) => columnOf[e.index] === 0));
	const right = $derived(pages.map((page, index) => ({ page, index })).filter((e) => columnOf[e.index] === 1));

	function measure(): void {
		// The two page columns are real only at 1530px and up. Below that the
		// wrappers are display:contents, so re-placement would move sheets in
		// the DOM with no visible change (and briefly detach them). Skip it.
		if (!window.matchMedia('(min-width: 1530px)').matches) return;
		const found = pages.map((page) => document.getElementById(pageIdFor(page.label))?.offsetHeight ?? 0);
		if (found.every((height) => height > 0)) measured = found;
	}

	// Esc closes the reader, back to the section it came from.
	function closeReader(event: KeyboardEvent): void {
		if (event.key !== 'Escape' || !location.hash.startsWith('#story-')) return;
		// An open popover owns this press; the platform closes it (see why.ts).
		if (popoverOwnsEscape()) return;
		const story = document.getElementById(location.hash.slice(1));
		const heading = story?.closest('section')?.getAttribute('aria-labelledby');
		location.hash = heading ?? '';
	}

	let canPrint = $state(false);
	onMount(() => {
		canPrint = true;
		// A page loaded narrow has no measured heights; place from real ones
		// once it widens.
		const wide = window.matchMedia('(min-width: 1530px)');
		wide.addEventListener('change', (event) => {
			if (event.matches) measure();
		});
		measure();
		void document.fonts?.ready.then(measure);
	});
</script>

{#snippet sheet(page: Page, index: number)}
	<!-- A full-width wrapper, so the sheet's max-width follows the screen, not its own 720px. -->
	<div class={['w-full max-w-[720px]', orderClass(index)]}>
		{#if page.kind === 'back'}
			<!-- The back page: how it was made, and the end of the paper. -->
			<Sheet
				label="Back page"
				section={null}
				first={false}
				paperName={edition.paperName}
				number={edition.number}
				localDate={edition.localDate}
				stories={plan.itemCount}
				sources={plan.sourceCount}
				title="About this edition"
			>
				<EndOfEdition
					weekday={formatWeekday(edition.localDate)}
					finishAction="{here}/finish"
					{canPrint}
					printHref={printPath(slug, edition.number)}
					{nextEdition}
					settingsHref={settingsPath(slug)}
				/>
				<EditionStamp stamp={editionStamp} header={stampHeader} />
				<p class="mt-2 text-[12px] print:hidden">
					<a
						class="underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--accent)"
						href={labHref(slug, edition.number)}>Replay lab</a
					>
				</p>
				<Colophon
					items={edition.items}
					cuts={edition.cuts}
					notices={edition.notices ?? []}
					composedAt={edition.composedAt}
					timezone={edition.timezone}
					{previous}
					{base}
					credits={edition.credits ?? []}
				/>
			</Sheet>
		{:else}
			<Sheet
				label={page.label}
				section={page.section}
				first={index === 0}
				paperName={edition.paperName}
				number={edition.number}
				localDate={edition.localDate}
				stories={plan.itemCount}
				sources={plan.sourceCount}
			>
				{#if page.kind === 'quiet'}
					<p class="font-headline py-24 text-center text-2xl">Nothing new today.</p>
				{:else if page.section}
					{#if index === 0 && plan.notice}
						<p class="mb-3 border-l-2 border-(--rule-strong) pl-2.5 text-[13px] text-(--ink-soft)">
							{plan.notice}
						</p>
					{/if}
					<SectionBlock
						section={page.section}
						timezone={edition.timezone}
						localDate={edition.localDate}
						regenerateAction="{here}/regenerate"
					/>
				{/if}
			</Sheet>
		{/if}
	</div>
{/snippet}

<svelte:window onkeydown={closeReader} />

<div class="desk font-body min-h-screen text-(--ink) print:bg-white">
	<a
		href="#edition"
		class="sr-only focus:not-sr-only focus:absolute focus:z-[60] focus:bg-(--paper) focus:px-3 focus:py-2"
	>
		Skip to today's edition
	</a>

	<!-- The bar: where you are, and a button per sheet. -->
	<nav
		aria-label="Edition tools"
		class="font-label fixed inset-x-0 top-0 z-50 flex flex-wrap items-center gap-x-4 gap-y-1 bg-[rgb(24_20_15/0.88)] px-5 py-2.5 text-[13px] text-[#e9e2d2] backdrop-blur print:hidden"
	>
		<a href="/home" class="text-xs font-bold tracking-[0.16em] uppercase hover:underline">
			The Daily Tea
		</a>
		<span class="text-xs text-[#a89c85]">
			{formatWeekday(edition.localDate)} · No. {edition.number}
		</span>
		<span class="flex gap-2">
			{#each pages.filter((p) => p.kind !== 'back') as page (page.label)}
				<a
					href="#{pageIdFor(page.label)}"
					class="rounded-sm border border-[#5a5243] px-2.5 py-0.5 text-[11px] tracking-[0.08em] text-[#cfc5ac] hover:bg-[#cfc5ac] hover:text-[#26211a]"
					>{page.label}</a
				>
			{/each}
		</span>
		<span class="ml-auto flex items-center gap-3">
			<a href="/notes" class="rounded-sm border border-[#5a5243] px-3.5 py-1 text-xs text-[#cfc5ac] hover:border-[#cfc5ac]">Notebook</a>
			{#if canPrint}
				<button
					type="button"
					onclick={() => window.print()}
					class="rounded-sm border border-[#5a5243] px-3.5 py-1 text-xs text-[#cfc5ac] hover:border-[#cfc5ac]"
					>Print edition</button
				>
			{/if}
			<details class="relative">
				<summary
					class="cursor-pointer list-none rounded-sm border border-[#5a5243] px-3.5 py-1 text-xs text-[#cfc5ac] hover:border-[#cfc5ac] [&::-webkit-details-marker]:hidden"
					>Past editions</summary
				>
				<nav
					aria-label="Past editions"
					class="absolute top-[calc(100%+6px)] right-0 z-[60] max-h-[70vh] w-[min(20rem,calc(100vw-2.5rem))] overflow-y-auto border border-[#5a5243] bg-(--paper) p-3 text-(--ink) shadow-2xl"
				>
					<p class="font-label text-[10px] tracking-[0.14em] text-(--muted) uppercase">
						Past editions
					</p>
					<ol class="mt-2 divide-y divide-(--rule)">
						{#each editions as past (past.number)}
							<li>
								<a
									href={readerPath(slug, past.number)}
									class="flex items-baseline justify-between gap-3 py-2 text-[13px] hover:underline"
								>
									<span class="font-bold">No. {past.number}</span>
									<span class="text-(--muted)">{formatShortDate(past.localDate)}</span>
								</a>
							</li>
						{/each}
					</ol>
					{#if hasMore}
						<p class="mt-2 text-[11px] text-(--muted)">
							Showing the newest {editions.length} editions.
						</p>
					{/if}
				</nav>
			</details>
		</span>
	</nav>

	<!--
		Quiet sections, on screen only: they spent no paper, so the note that
		they were quiet must not spend any either (TASK-DK0102).
	-->
	{#if plan.itemCount > 0 && edition.quietSections?.length}
		<div class="mx-auto max-w-[720px] px-3 pt-6 print:hidden">
			<QuietNotice quiet={edition.quietSections} />
		</div>
	{/if}

	<!--
		Two page columns on a wide screen, each page under the shorter column.
		On a narrow one the wrappers dissolve (`contents`) and `order` puts the
		pages back in A1, B1, C1... order.
	-->
	<main
		id="edition"
		class="mx-auto flex max-w-[1530px] flex-col items-center gap-[30px] px-3 pt-20 pb-24 min-[1530px]:flex-row min-[1530px]:items-start min-[1530px]:justify-center print:block print:p-0"
	>
		<div class="contents min-[1530px]:flex min-[1530px]:w-[720px] min-[1530px]:flex-col min-[1530px]:gap-[30px]">
			{#each left as entry (entry.page.label)}
				{@render sheet(entry.page, entry.index)}
			{/each}
		</div>
		<div class="contents min-[1530px]:flex min-[1530px]:w-[720px] min-[1530px]:flex-col min-[1530px]:gap-[30px]">
			{#each right as entry (entry.page.label)}
				{@render sheet(entry.page, entry.index)}
			{/each}
		</div>
	</main>
</div>
