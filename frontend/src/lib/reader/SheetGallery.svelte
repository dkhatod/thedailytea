<script lang="ts">
	// The desk of placed sheets: the reading grid at a rung, the contact
	// sheet in the gallery. Each sheet sits where the desk laid it out; the
	// camera frames them.
	import type { Edition, PageBox } from '../layout/types';
	import { type DrawnPage } from '../layout/page';
	import { type SheetBox } from './desk';
	import PlacedSheet from './PlacedSheet.svelte';

	interface Props {
		sheets: SheetBox[];
		pages: DrawnPage[];
		pageIndex: (key: string) => number;
		edition: Edition;
		grid: PageBox;
		/** The focus band: dim every sheet that is not on the current spread. */
		focus: boolean;
		activeKeys: string[];
		gallery?: boolean;
		labelVisible: boolean;
		targetKey: string | null;
		/** While true, sheets glide to a new desk position as the layout reflows. */
		glide?: boolean;
		onFollow: (page: string) => void;
	}
	let { sheets, pages, pageIndex, edition, grid, focus, activeKeys, gallery = false, labelVisible, targetKey, glide = false, onFollow }:
		Props =
		$props();
</script>

{#each sheets as sheet (sheet.key)}
		{@const page = pages[pageIndex(sheet.key)]}
		{#if page}
			<!-- Positioned by transform, not left/top: animating left/top
would lay the whole desk out on every frame of the glide.				-->
			<div
class:glide
style="position: absolute; left: 0; top: 0; transform: translate3d({sheet.x}px, {sheet.y}px, 0);"
			>
			<PlacedSheet
				{page}
				{edition}
				width={sheet.w}
				height={sheet.h}
				columns={grid.columns}
				gutter={grid.gutter_px}
				rows={grid.rows}
				rowPx={grid.row_px}
				x={0}
				y={0}
				dim={focus && !activeKeys.includes(sheet.key)}
				off={focus && !activeKeys.includes(sheet.key)}
				sectionTitle={edition.layout.sections.find(
					(candidate) => candidate.key === page.sectionKey
				)?.title ?? page.sectionKey}
				labelVisible={labelVisible}
				onFollow={onFollow}
				highlight={targetKey === sheet.key}
				galleryCurrent={gallery && activeKeys.includes(sheet.key)}
			/>
		</div>
	{/if}
{/each}

<style>
	/* The reading-layout reflow must glide at the same speed the camera
		tweens, or the page under the pointer jumps while the zoom runs.
		Transform-only: a left/top transition reflows the whole desk every
		frame, which is what made the gallery zoom-out stutter. */
	.glide {
		transition: transform 420ms cubic-bezier(0.16, 0.84, 0.3, 1);
		will-change: transform;
	}
	@media (prefers-reduced-motion: reduce) {
		.glide {
			transition: none;
		}
	}
</style>
