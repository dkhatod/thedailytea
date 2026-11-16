<script lang="ts">
	// The desk of placed sheets: the reading grid at a rung, the contact
	// sheet in the gallery. Each sheet sits where the desk laid it out; the
	// camera frames them.
	import type { Edition, PageBox } from '../layout/types';
	import { type DrawnPage } from '../layout/page';
	import { type SheetBox } from './desk';
	import Sheet from './Sheet.svelte';
	import type { PagePlan } from '../curated/page-plan';

	interface Props {
		sheets: SheetBox[];
		pages: DrawnPage[];
		pageIndex: (key: string) => number;
		edition: Edition;
		grid: PageBox;
		/** The focus band: dim every sheet that is not on the current spread. */
		focus: boolean;
		activeKeys: string[];
		/** Sheets that must not be skipped by content-visibility. */
		readyKeys?: string[];
		gallery?: boolean;
		labelVisible: boolean;
		/** Inverse camera scale, applied only to labels rather than inherited by page content. */
		labelScale?: number;
		targetKey: string | null;
		/** The section's printed name, by section key; resolved once by the reader. */
		sectionTitles?: Map<string, string>;
		/** While true, sheets glide to a new desk position as the layout reflows. */
		glide?: boolean;
		onFollow: (page: string) => void;
		/** The edition's page plan, when the curated engine composed it (ADR-0089 §7). */
		plan?: PagePlan | null;
	}

	let {
		sheets,
		pages,
		pageIndex,
		edition,
		grid,
		focus,
		activeKeys,
		readyKeys = [],
		gallery = false,
		labelVisible,
		labelScale = 1,
		targetKey,
		sectionTitles,
		glide = false,
		onFollow,
		plan = null
	}: Props = $props();

	// A default, not a required prop: the reader resolves these once and passes
	// them down, and a bare sheet still has to render without them.
	const titles = $derived(sectionTitles ?? new Map<string, string>());
</script>

{#each sheets as sheet (sheet.key)}
	{@const page = pages[pageIndex(sheet.key)]}
	{#if page}
		<!-- Positioned by transform, not left/top: animating left/top would lay
			 the whole desk out on every frame of the glide. -->
		<div
			class:glide
			style="position: absolute; left: 0; top: 0; transform: translate3d({sheet.x}px, {sheet.y}px, 0);"
			style:view-transition-name="sheet-{sheet.key}"
		>
			<Sheet
				{page}
				{plan}
				{edition}
				width={sheet.w}
				height={sheet.h}
				x={0}
				y={0}
				off={focus && !activeKeys.includes(sheet.key)}
				ready={readyKeys.includes(sheet.key)}
				sectionTitle={titles.get(page.sectionKey) ?? page.sectionKey}
				labelVisible={labelVisible}
				{labelScale}
				onFollow={onFollow}
				highlight={targetKey === sheet.key}
				galleryCurrent={gallery && activeKeys.includes(sheet.key)}
			/>
		</div>
	{/if}
{/each}

<style>
	/* The reading-layout reflow rides the camera's own beat (reader/motion.ts):
		same curve, same duration. If they disagree, the page under the pointer
		slides against the zoom instead of with it.

		Transform-only, and deliberately no `will-change`: a running transform
		transition is composited already, while the hint would promote every slot
		— a full A4 sheet each — in the frame the animation starts and tear them
		all down 100 ms after it ends. */
	.glide {
		transition: transform var(--camera-duration, var(--motion-move)) var(--camera-ease, var(--motion-ease));
	}
</style>
