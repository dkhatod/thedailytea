<script lang="ts">
	import type { Edition } from '../layout/types';
	import type { DrawnPage } from '../layout/page';
	import CuratedPage from '../curated/Page.svelte';
	import { frameOf } from '../curated/page-plan';
	import { planPageOf } from '../curated/reader';

	interface Props {
		page: DrawnPage;
		edition: Edition;
		width: number;
		height: number;
		off?: boolean;
		ready?: boolean;
		sectionTitle?: string;
		labelVisible?: boolean;
		labelScale?: number;
		highlight?: boolean;
		galleryCurrent?: boolean;
		interactive?: boolean;
	}

	let {
		page,
		edition,
		width,
		height,
		off = false,
		ready = false,
		sectionTitle = '',
		labelVisible = false,
		labelScale = 1,
		highlight = false,
		galleryCurrent = false,
		interactive = false
	}: Props = $props();

	const plan = $derived(edition.pagePlan ?? null);
	const planned = $derived(plan ? planPageOf(plan, page.key) : null);
</script>

{#if plan && planned}
	<div
		class="curated-sheet"
		class:is-off={off}
		class:is-ready={ready}
		class:is-target={highlight}
		class:is-gallery-current={galleryCurrent}
		data-sheet={page.key}
		style:width="{width}px"
		style:height="{height}px"
	>
		<span class="sheet-label" class:is-shown={labelVisible} style:transform="scale({labelScale})">{page.key}{sectionTitle ? ` · ${sectionTitle}` : ''}</span>
		<CuratedPage
			page={planned}
			{plan}
			frame={frameOf(plan)}
			first={planned.n === 1}
			{interactive}
			interactiveItems={interactive ? edition.items.flatMap((item) => (item.itemId ? [item.itemId] : [])) : []}
		/>
	</div>
{/if}

<style>
	.curated-sheet {
		position: relative;
		flex: none;
		overflow: hidden;
		transform-origin: top left;
	}
</style>
