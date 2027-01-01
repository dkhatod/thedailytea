<script lang="ts">
	/**
	 * The page plan, drawn: every page in reading order as HTML text, scaled
	 * into the viewport by one transform (page kit §2 "on screen"). The reader
	 * measures nothing and knows no block (plan §2.2).
	 */
	import Page from './Page.svelte';
	import { frameOf, type ReaderPagePlan } from './page-plan';
	import { useRawPictures, type PictureMode } from './picture-mode';

	interface Props {
		plan: ReaderPagePlan;
		/** How pictures are drawn. A surface with no session states `raw`; the default is the
		 *  reader's proxy, so the proxy path can be exercised in a browser (FD1b, ADR-0125). */
		pictures?: PictureMode;
	}

	let { plan, pictures = 'raw' }: Props = $props();

	if (pictures === 'raw') {
		// No reader session here: every picture below draws the url the plan states.
		useRawPictures();
	}

	const frame = $derived(frameOf(plan));
	// Two pages side by side on a wide screen (page kit §2).
	const gutter_px = 32;

	let viewportWidth = $state(0);
	let viewportHeight = $state(0);
	let host = $state<HTMLElement | null>(null);

	$effect(() => {
		if (!host) return;
		const observer = new ResizeObserver(() => {
			viewportWidth = host!.clientWidth;
			viewportHeight = host!.clientHeight;
		});
		observer.observe(host);
		return () => observer.disconnect();
	});

	const totalWidth = $derived(plan.pages.length * frame.width_px + (plan.pages.length - 1) * gutter_px);
	const scale = $derived(
		viewportWidth > 0 && viewportHeight > 0
			? Math.min(viewportWidth / totalWidth, viewportHeight / frame.height_px)
			: 1
	);
</script>

<div class="curated-viewport" bind:this={host} data-scale={scale}>
	<div
		class="curated-pages"
		style:gap="{gutter_px}px"
		style:transform="scale({scale})"
		style:width="{totalWidth}px"
		style:height="{frame.height_px}px"
	>
		{#each plan.pages as page (page.n)}
			<Page {page} {plan} {frame} />
		{/each}
	</div>
</div>

<style>
	.curated-viewport {
		width: 100%;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		overflow: hidden;
	}
	/* The one transform: nothing else in the tree is scaled, so a drawn line is
	   the composed line, and a test can divide by `data-scale`. */
	.curated-pages {
		display: flex;
		flex: none;
		align-items: flex-start;
		transform-origin: center center;
	}
</style>
