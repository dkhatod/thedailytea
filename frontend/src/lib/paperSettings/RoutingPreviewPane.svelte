<script lang="ts">
	import { placementTitle, reasonLine, receiptLines, type RoutingPreview as PreviewData } from './sections';
	import type { SectionRow } from './types';

	let {
		preview,
		busy,
		stale,
		error,
		sections,
		onPreview
	}: {
		preview: PreviewData | null;
		busy: boolean;
		stale: boolean;
		error: string;
		sections: SectionRow[];
		onPreview: () => void;
	} = $props();

	const names = $derived(Object.fromEntries(sections.map((row) => [row.id, row.name])) as Record<string, string>);
	const mine = $derived(new Set(sections.filter((row) => row.isReader).map((row) => row.id)));
	const changeLines = $derived(preview ? receiptLines(preview.receipt, names) : []);
</script>

<section class="ps-routing" aria-label="Routing preview">
	<header class="rh">
		<h3>Where stories would print</h3>
		<p class="note">A dry run over this paper’s current sources and sections. Nothing is saved.</p>
	</header>
	<div class="racts">
		<button type="button" class="btn primary" disabled={busy} aria-busy={busy} onclick={onPreview}>
			{busy ? 'Reading your paper…' : 'Preview routing'}
		</button>
		{#if stale}
			<p class="rstale" role="status">Sections changed since this preview — preview again to refresh.</p>
		{/if}
	</div>
	{#if error}<p class="rerr" role="alert">{error}</p>{/if}
	{#if preview}
		{#if preview.forecast.reasons.length}
			<ul class="rglobal">
				{#each preview.forecast.reasons as reason, i (i)}<li>{reasonLine(reason, names)}</li>{/each}
			</ul>
		{/if}
		{#if changeLines.length}<p class="rnote">Would change: {changeLines.join(' · ')}</p>{/if}
		<div class="rsections">
			{#each preview.forecast.sections as section (section.section)}
				<article class="rsec" data-section={section.section}>
					<h4>
						{section.name}
						{#if mine.has(section.section)}<span class="tag">Yours</span>{/if}
						{#if section.hidden}<span class="tag">Hidden</span>{/if}
					</h4>
					{#if section.items.length}
						<ol class="ritems">
							{#each section.items as item (item.offer)}
								<li>
									<b>{placementTitle(item)}</b>
									<span class="rsrc">{item.source}</span>
									{#if item.reasons.length}
										<span class="rwhy">{item.reasons.map((reason) => reasonLine(reason, names)).join(' · ')}</span>
									{/if}
								</li>
							{/each}
						</ol>
					{:else}
						<p class="quiet">Nothing would print here.</p>
					{/if}
					{#if section.reasons.length}
						<p class="rsecwhy">{section.reasons.map((reason) => reasonLine(reason, names)).join(' · ')}</p>
					{/if}
				</article>
			{/each}
		</div>
		<article class="rsec unfiled" data-section="unfiled">
			<h4>Unfiled</h4>
			{#if preview.forecast.unfiled.length}
				<ol class="ritems">
					{#each preview.forecast.unfiled as item (item.offer)}
						<li>
							<b>{placementTitle(item)}</b>
							<span class="rsrc">{item.source}</span>
							<span class="rwhy">{item.reasons.map((reason) => reasonLine(reason, names)).join(' · ')}</span>
						</li>
					{/each}
				</ol>
			{:else}
				<p class="quiet">Nothing is left without a section.</p>
			{/if}
		</article>
	{/if}
</section>

<style>
	.ps-routing { display: grid; gap: calc(.875 * var(--ps-rem, 16px)); align-content: start; padding: 0 calc(1.75 * var(--ps-rem, 16px)) calc(1.75 * var(--ps-rem, 16px)); max-width: calc(46 * var(--ps-rem, 16px)); font-family: var(--sans); color: var(--ink); }
	.rh h3 { margin: 0; font: 600 calc(1.125 * var(--ps-rem, 16px))/1.25 var(--display, Georgia, serif); color: var(--ink); }
	.note { margin: calc(.25 * var(--ps-rem, 16px)) 0 0; color: var(--soft); font-size: calc(.875 * var(--ps-rem, 16px)); }
	.racts { display: flex; flex-wrap: wrap; align-items: center; gap: calc(.75 * var(--ps-rem, 16px)); }
	.rstale { margin: 0; color: var(--brick); font-size: calc(.8125 * var(--ps-rem, 16px)); font-weight: 600; }
	.rerr { margin: 0; padding: calc(.625 * var(--ps-rem, 16px)) calc(.75 * var(--ps-rem, 16px)); border: 1px solid var(--brick); border-radius: 8px; background: color-mix(in oklab, var(--brick) 8%, transparent); color: var(--ink); font-size: calc(.875 * var(--ps-rem, 16px)); }
	.rglobal { margin: 0; padding-left: calc(1.1 * var(--ps-rem, 16px)); color: var(--soft); font-size: calc(.8125 * var(--ps-rem, 16px)); }
	.rnote { margin: 0; color: var(--soft); font-size: calc(.8125 * var(--ps-rem, 16px)); }
	.rsections { display: grid; gap: calc(.75 * var(--ps-rem, 16px)); }
	.rsec { padding: calc(.75 * var(--ps-rem, 16px)); border: 1px solid var(--line); border-radius: 10px; background: var(--sheet); }
	.rsec h4 { margin: 0 0 calc(.5 * var(--ps-rem, 16px)); font: 600 calc(.9375 * var(--ps-rem, 16px))/1.2 var(--display, Georgia, serif); color: var(--ink); display: flex; align-items: baseline; gap: calc(.5 * var(--ps-rem, 16px)); flex-wrap: wrap; }
	.tag { font: 600 calc(.625 * var(--ps-rem, 16px))/1 var(--sans); letter-spacing: .12em; text-transform: uppercase; color: var(--soft); }
	.ritems { margin: 0; padding: 0; list-style: none; display: grid; gap: calc(.5 * var(--ps-rem, 16px)); }
	.ritems li { display: grid; gap: calc(.125 * var(--ps-rem, 16px)); }
	.ritems b { font-weight: 600; color: var(--ink); font-size: calc(.875 * var(--ps-rem, 16px)); }
	.rsrc { color: var(--soft); font-size: calc(.75 * var(--ps-rem, 16px)); }
	.rwhy { color: var(--muted); font-size: calc(.75 * var(--ps-rem, 16px)); }
	.quiet { margin: 0; color: var(--muted); font-size: calc(.8125 * var(--ps-rem, 16px)); font-style: italic; }
	.rsecwhy { margin: calc(.5 * var(--ps-rem, 16px)) 0 0; color: var(--muted); font-size: calc(.75 * var(--ps-rem, 16px)); }
	@media (prefers-reduced-motion: reduce) { .ps-routing * { animation: none !important; transition: none !important; } }
</style>
