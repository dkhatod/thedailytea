<script lang="ts">
	import { onMount } from 'svelte';
	import Reader from '#lib/reader/Reader.svelte';
	import EditionPage from '#lib/layout/EditionPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	/**
	 * A study switch for pointer treatment, not a product setting.
	 *
	 * `?pointer=label` says "Excerpt" before a pointer's clipped text; the default
	 * says where the story starts. Both draw the same document with the same
	 * reader, so a judgement about the difference is a judgement about the words
	 * and the mark, not about two implementations.
	 */
	let pointerStyle = $derived(
		typeof window === 'undefined' ? 'page' : (new URLSearchParams(location.search).get('pointer') ?? 'page')
	);

	/**
	 * What the production renderer measured, not what the experiment predicted.
	 *
	 * Two measurements, because they fail differently: a sheet that overflows its
	 * height pushes past the paper's edge, and a placement that overflows its own
	 * box is *clipped* — the story simply stops. A sheet-only check calls that a
	 * fit, so the second one is the honest test (docs/paper-page-design.md §13).
	 */
	let drift = $state<{ page: string; overflow: boolean; clipped: number }[] | null>(null);

	onMount(() => {
		const measure = () => {
			// Only the main paper: the contact sheet's thumbnails are the same pages
			// again, and measuring them would count every sheet three times.
			const root = document.querySelector('.paper');
			if (!root) return false;
			const sheets = [...root.querySelectorAll('[data-page]')].filter(
				(node): node is HTMLElement => node instanceof HTMLElement
			);
			if (sheets.length === 0) return false;
			drift = sheets.map((sheet) => {
				const placements = [...sheet.querySelectorAll('.grid > *')].filter(
					(node): node is HTMLElement => node instanceof HTMLElement
				);
				return {
					page: sheet.dataset.page ?? '',
					overflow: sheet.scrollHeight > sheet.clientHeight + 1,
					clipped: placements.filter((node) => node.scrollHeight > node.clientHeight + 1)
						.length
				};
			});
			return true;
		};
		if (measure()) return;
		const timer = setInterval(() => {
			if (measure()) clearInterval(timer);
		}, 300);
		return () => clearInterval(timer);
	});

	const overflowing = $derived(drift?.filter((entry) => entry.overflow).length ?? 0);
	const clipping = $derived(drift?.reduce((total, entry) => total + entry.clipped, 0) ?? 0);

	const scenarios: Record<string, string> = {
		'synthetic corpus': 'Fictional sources and stories, committed with the workbench.',
		'private local content': 'Owner-authorized local items. Never published.'
	};
</script>

<svelte:head>
	<title>Composition workbench</title>
</svelte:head>

{#if !data.index}
	<main class="workbench">
		<h1>Composition workbench</h1>
		<p class="note">{data.missing}</p>
	</main>
{:else if data.compare}
	<!-- One treatment per column, one sheet per row, in reading order. The reader
	     draws every sheet, so the comparison is the reader's own output. -->
	<main class="workbench" data-pointer={pointerStyle}>
		<header>
			<p class="eyebrow">Composition workbench · comparison</p>
			<h1>{data.index.scenario.name}</h1>
			<p class="blurb">
				Same corpus, same consecutive pages, different treatments.
			</p>
			<nav class="sheet-nav">
				<a href="?experiment={data.chosen?.name}">← whole paper</a>
				{#each data.compare.sheets.map((_, i) => data.compare.sheets[i]) as page (page)}
					<a href="?compare={data.compare.columns.map((c) => c.name).join(',')}&sheets={page}">
						{page}
					</a>
				{/each}
			</nav>
		</header>
		<div class="columns">
			{#each data.compare.columns as column (column.name)}
				<section class="column">
					<h2><a href="?experiment={column.name}">{column.label}</a></h2>
					{#each column.sheets as sheet (sheet.page)}
						<figure class="sheet-figure">
							<figcaption>
								<a href="?experiment={column.name}&sheet={sheet.page}">{sheet.page} at full size</a>
							</figcaption>
							<div class="thumb tall">
								<Reader
									data={{
										slug: `compare-${column.name}-${sheet.page}`,
										edition: sheet.edition,
										previous: null,
										next: null,
										editions: [],
										hasMore: false,
										nextEdition: null
									}}
									prefs={data.prefs}
								/>
							</div>
						</figure>
					{/each}
				</section>
			{/each}
		</div>
	</main>
{:else if data.focus}
	<!-- One sheet, drawn by the reader at its own size. The contact sheet answers
	     "what is the rhythm"; this answers "what does this page say". -->
	<main class="workbench focus" data-pointer={pointerStyle}>
		<nav class="sheet-nav">
			<a href="?experiment={data.chosen?.name}">← whole paper</a>
			<span class="where">
				page {data.focus.sheet}
				· {data.focus.position} of {data.focus.total}
			</span>
			{#if data.focus.previous}
				<a href="?experiment={data.chosen?.name}&sheet={data.focus.previous}">
					← {data.focus.previous}
				</a>
			{/if}
			{#if data.focus.next}
				<a href="?experiment={data.chosen?.name}&sheet={data.focus.next}">
					{data.focus.next} →
				</a>
			{/if}
		</nav>
		{#if data.edition}
			<!-- The reader, not the flow layout: it draws the composer's placements by
			     their own page reference. `EditionPage` re-paginates the items into a
			     plan of its own, so it cannot show *this* page. -->
			<div class="paper one">
				<Reader
					data={{
						slug: 'workbench-sheet',
						edition: data.edition,
						previous: null,
						next: null,
						editions: [],
						hasMore: false,
						nextEdition: null
					}}
					prefs={data.prefs}
				/>
			</div>
		{:else}
			<p class="note">{data.missing}</p>
		{/if}
	</main>
{:else}
	<main class="workbench">
		<header>
			<p class="eyebrow">Composition workbench · dev only</p>
			<h1>{data.index.scenario.name}</h1>
			<p class="blurb">{data.index.scenario.blurb}</p>
			<p class="badges">
				<span class:private={data.index.scenario.origin === 'private'}>
					{scenarios[data.index.scenario.origin === 'private'
						? 'private local content'
						: 'synthetic corpus']}
				</span>
				<span>{data.index.scenario.stories} stories</span>
				<span>{data.index.scenario.sources} sources</span>
				<span>{data.index.scenario.sections} sections</span>
			</p>
			<nav aria-label="Experiments">
				{#each data.index.experiments as entry (entry.name)}
					<a
						href="?experiment={entry.name}"
						aria-current={entry.name === data.chosen?.name ? 'page' : undefined}
					>
						{entry.label}
					</a>
				{/each}
			</nav>
		</header>

		{#if data.chosen}
			<section class="panel">
				<div class="card">
					<h2>This experiment</h2>
					<p>{data.chosen.label} · {data.chosen.pages} pages · {data.chosen.placements} placements</p>
					<p class="caveat">{data.chosen.caveat}</p>
					{#if data.chosen.problems.length > 0}
						<p class="bad">Structural checks failed</p>
						<ul>
							{#each data.chosen.problems as problem (problem)}
								<li>{problem}</li>
							{/each}
						</ul>
					{:else}
						<p class="ok">Every source block is printed or explicitly omitted.</p>
					{/if}
					{#if data.chosen.warnings.length > 0}
						<ul class="warn">
							{#each data.chosen.warnings as warning (warning)}
								<li>{warning}</li>
							{/each}
						</ul>
					{/if}
				</div>
				<div class="card measure">
					<h2>What the renderer measured</h2>
					{#if !drift}
						<p>Measuring pages…</p>
					{:else if overflowing === 0 && clipping === 0}
						<p class="ok">
							All {drift.length} pages fit their height, and no placement clips its own box.
						</p>
					{:else}
						{#if overflowing > 0}
							<p class="bad">
								{overflowing} of {drift.length} pages overflow their height: the experiment
								charged less space than the composer measures.
							</p>
						{/if}
						{#if clipping > 0}
							<p class="bad">
								{clipping} placement{clipping === 1 ? '' : 's'} clip their own box: the reader
								prints more than the region reserves, so the page hides text instead of
								overflowing.
							</p>
						{/if}
						<ul>
							{#each drift.filter((entry) => entry.overflow || entry.clipped > 0) as entry (entry.page)}
								<li>
									page {entry.page}{entry.clipped > 0
										? ` · ${entry.clipped} clipped`
										: ''}{entry.overflow ? ' · overflows' : ''}
								</li>
							{/each}
						</ul>
					{/if}
				</div>
				<div class="card">
					<h2>How full the pages are</h2>
					{#if !data.chosen.fill}
						<p>No page fill recorded for this experiment.</p>
					{:else if data.chosen.fill.short.length === 0}
						<p class="ok">
							Every page but the last reaches within {4} rows of the foot.
						</p>
					{:else}
						<p class="bad">
							{data.chosen.fill.short.length} of {data.chosen.fill.pages} pages end more than
							4 rows short of the foot: {data.chosen.fill.wasted_outside_last} blank rows
							before the paper's last page.
						</p>
						<ul>
							{#each data.chosen.fill.short.slice(0, 6) as page (page.page)}
								<li>page {page.page} · {page.used} of {data.chosen.fill.rows_per_page} rows</li>
							{/each}
						</ul>
					{/if}
				</div>
				<div class="card">
					<h2>What decided the pages</h2>
					<ol>
						{#each data.chosen.decisions as decision (decision)}
							<li>{decision}</li>
						{/each}
					</ol>
				</div>
			</section>

			{#if data.siblings.length > 0}
				<section class="sheet">
					<h2>Contact sheet</h2>
					<p class="hint">
						The same corpus, three scores. Each panel is the edition's first sheet, drawn by
						the production reader; open one to read the whole paper. Devices and rhythms
						differ; ground, cover and issue number are recorded in the score but not yet
						drawable.
					</p>
					<div class="panels">
						{#each [{ name: data.chosen.name, label: data.chosen.label, edition: data.edition }, ...data.siblings] as panel (panel.name)}
							<figure class="panel">
								<figcaption>
									<a href="?experiment={panel.name}">{panel.label}</a>
									·
									<a href="?experiment={panel.name}&sheet=A1">page 1 at full size</a>
								</figcaption>
								<div class="thumb">
									<Reader
										data={{
											slug: `workbench-${panel.name}`,
											edition: panel.edition,
											previous: null,
											next: null,
											editions: [],
											hasMore: false,
											nextEdition: null
										}}
										prefs={data.prefs}
									/>
								</div>
							</figure>
						{/each}
					</div>
				</section>
			{/if}

			<p class="hint">
				Below: the production reader drawing this experiment's placements. Rows are measured by
				the composer, so a page that the experiment overloaded overflows here rather than
				looking fine.
			</p>

			{#if data.edition}
				<div class="paper">
					<Reader
						data={{
							slug: 'workbench',
							edition: data.edition,
							previous: null,
							next: null,
							editions: [],
							hasMore: false,
							nextEdition: null
						}}
						prefs={data.prefs}
					/>
				</div>
				<details>
					<summary>Flow layout (the same edition without the reader camera)</summary>
					<div class="paper">
						<EditionPage
							slug="workbench"
							edition={data.edition}
							previous={null}
							next={null}
							editions={[]}
							hasMore={false}
							nextEdition={null}
						/>
					</div>
				</details>
			{/if}
		{/if}
	</main>
{/if}

<style>
	.sheet-nav {
		display: flex;
		gap: 1rem;
		align-items: baseline;
		padding: 0.5rem 0;
		font-size: 0.8rem;
	}
	/* The two pointer treatments, on the same document and the same reader. */
	.workbench[data-pointer='label'] :global(.brief-pointer)::before {
		content: 'Excerpt · ';
	}
	.workbench[data-pointer='page'] :global(.brief-pointer)::before {
		content: '';
	}
	.columns {
		display: flex;
		gap: 1rem;
		overflow-x: auto;
		align-items: flex-start;
	}
	.column {
		flex: 0 0 340px;
	}
	.column h2 {
		font-size: 13px;
		margin: 0 0 0.4rem;
	}
	.sheet-figure {
		margin: 0 0 0.8rem;
		border: 1px solid #c9c3b6;
		background: #ded9cf;
	}
	.sheet-figure figcaption {
		padding: 0.2rem 0.5rem;
		font-size: 11px;
		border-bottom: 1px solid #c9c3b6;
	}
	.thumb.tall {
		height: 480px;
		overflow: hidden;
		position: relative;
	}
	.sheet-nav .where {
		color: var(--muted, #666);
	}

	/* One sheet at a third of the width... */
	.workbench {
		padding: 1.5rem;
		display: grid;
		gap: 1rem;
	}
	h1 {
		font-size: 1.75rem;
		margin: 0.25rem 0;
	}
	.eyebrow {
		font-size: 0.7rem;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		opacity: 0.7;
	}
	.blurb {
		max-width: 70ch;
	}
	.badges {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
		font-size: 0.7rem;
		text-transform: uppercase;
		letter-spacing: 0.08em;
	}
	.badges span {
		border: 1px solid currentColor;
		padding: 0.15rem 0.45rem;
		border-radius: 2px;
	}
	.badges span.private {
		font-weight: 700;
	}
	nav {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
		margin-top: 0.75rem;
	}
	nav a {
		border: 1px solid currentColor;
		padding: 0.35rem 0.7rem;
		font-size: 0.8rem;
		text-decoration: none;
	}
	nav a[aria-current='page'] {
		background: #1c1b17;
		color: #fff;
	}
	.panel {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 1rem;
	}
	.measure {
		grid-column: 1 / -1;
	}
	.card {
		border: 1px solid #c9c3b6;
		background: #fbf8f1;
		padding: 0.85rem 1rem;
	}
	.card h2 {
		font-size: 0.7rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		margin: 0 0 0.5rem;
	}
	.card ol,
	.card ul {
		margin: 0;
		padding-left: 1.1rem;
		font-size: 0.85rem;
	}
	.caveat {
		font-size: 0.85rem;
		opacity: 0.8;
	}
	.ok {
		color: #2f6b28;
		font-size: 0.85rem;
	}
	.bad {
		color: #a33a25;
		font-weight: 700;
	}
	.warn {
		color: #8a5a12;
	}
	.hint {
		font-size: 0.85rem;
		opacity: 0.8;
		max-width: 80ch;
	}
	.paper {
		border: 1px solid #c9c3b6;
		background: #ded9cf;
	}

	.sheet {
		margin-top: 2rem;
	}

	/* The family wide enough to judge: a 211-pixel thumbnail shows rhythm, not
	   typography. Panels scroll sideways rather than shrinking below legibility. */
	.panels {
		display: flex;
		gap: 1rem;
		overflow-x: auto;
		padding-bottom: 0.5rem;
	}

	.panel {
		margin: 0;
		border: 1px solid #c9c3b6;
		background: #ded9cf;
		flex: 0 0 420px;
	}

	.panel figcaption {
		padding: 0.4rem 0.6rem;
		font-size: 12px;
		border-bottom: 1px solid #c9c3b6;
	}

	/* One sheet at a third of the width: the reader lays the page out at A4 and the
	   wrapper clips the viewport, so this is a window onto the real page. */
	.thumb {
		height: 594px;
		overflow: hidden;
		position: relative;
	}
	@media (max-width: 900px) {
		.panel {
			grid-template-columns: 1fr;
		}
	}
</style>
