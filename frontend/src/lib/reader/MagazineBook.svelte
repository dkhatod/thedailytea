<script lang="ts">
	// The magazine book: the closed cover, the settled spread, or a leaf
	// mid-turn. All the 3D lives here; the camera never moves under it.
	// The `flip` prop is re-assigned every animation frame by the reader, so
	// the leaf reads the current frame straight off the prop.
	import type { Flip } from './flip';
	import type { PageRef } from './readerModel';	import type { Edition, PageBox } from '../layout/types';
	import { type DrawnPage } from '../layout/page';
	import CoverPage from './CoverPage.svelte';
	import Sheet from './Sheet.svelte';
	import type { PagePlan } from '../curated/page-plan';

	interface Props {
		flip: Flip | null;
		cover: boolean;
		narrow: boolean;
		pageSize: { w: number; h: number };
		book: { x: number; y: number };
		spread: [PageRef, PageRef];
		edition: Edition;
		pages: DrawnPage[];
		grid: PageBox;
		targetKey: string | null;
		onOpen: (index: number, el: HTMLElement) => void;
		onFollow: (page: string) => void;
		/** The edition's page plan, when the curated engine composed it (ADR-0089 §7). */
		plan?: PagePlan | null;
	}
	let {
		flip,
		cover,
		narrow,
		pageSize,
		book,
		spread,
		edition,
		pages,
		grid,
		targetKey,
		onOpen,
		onFollow,
		plan = null
	}: Props = $props();
</script>

{#snippet pageFace(ref: PageRef)}
	{#if ref === 'cover'}
		<CoverPage {edition} {pages} {pageSize} grid={grid} onOpen={onOpen} {plan} />
	{:else if ref === 'inside'}
		<div class="blank-sheet" aria-hidden="true"></div>
	{:else if typeof ref === 'number' && pages[ref]}
		{@const page = pages[ref] as DrawnPage}
		<Sheet
			{page}
			{plan}
			{edition}
			width={pageSize.w}
			height={pageSize.h}
			x={0}
			y={0}
			sectionTitle={edition.layout.sections.find((candidate) => candidate.key === page.sectionKey)?.title ??
				page.sectionKey}
			onFollow={onFollow}
			highlight={targetKey === page.key}
		/>
	{/if}
{/snippet}

{#if flip}
	<!-- Both directions use the same spine and two-sided leaf. Backward starts
	     folded left (back/current page visible), then reveals the front. -->
	{@const progress = flip.dir > 0 ? flip.p : 1 - flip.p}
	{@const angle = -180 * progress}
	{@const lift = Math.sin(Math.PI * flip.p) * 6}
	{@const frontSide = Math.abs(angle) <= 90}
	<div
		class="magazine-book is-turning"
		class:is-single={narrow}
		style="left: {flip.book.x}px; top: {flip.book.y}px; width: {narrow ? pageSize.w : pageSize.w * 2}px; height: {pageSize.h}px;"
	>
		{#if !narrow && flip.underLeft !== null}
			<div class="book-page left">
				{@render pageFace(flip.underLeft)}
			</div>
		{/if}
		<div class="book-page right">
			{@render pageFace(flip.underRight)}
		</div>
		{#if !narrow}
			<div
				class="page-shade left"
				style="opacity: {progress > 0.5 ? Math.sin(Math.PI * ((progress - 0.5) / 0.5)) * 0.6 : 0};"
			></div>
		{/if}
		<div
			class="page-shade right"
			style="opacity: {progress < 0.5 ? Math.sin(Math.PI * (progress / 0.5)) * 0.6 : 0};"
		></div>
		<div
			class="leaf"
			style="left: {narrow ? 0 : pageSize.w}px; width: {pageSize.w}px; height: {pageSize.h}px; transform-origin: left center; transform: translateZ({lift}px) rotateY({angle}deg);"
		>
			<div class="face front" style="visibility: {frontSide ? 'visible' : 'hidden'};">
				{@render pageFace(flip.front)}
				<span
					class="face-shade"
					style="opacity: {Math.min(1, progress / 0.5) * 0.5};"
				></span>
			</div>
			<div class="face back" style="visibility: {frontSide ? 'hidden' : 'visible'};">
				{@render pageFace(flip.back)}
				<span
					class="face-shade"
					style="opacity: {Math.min(1, (1 - progress) / 0.5) * 0.55};"
				></span>
			</div>
		</div>
		<div class="book-spine" aria-hidden="true"></div>
	</div>
{:else}
	<div
		class="magazine-book"
		class:is-cover={cover}
		class:is-single={narrow}
		style="left: {book.x}px; top: {book.y}px; width: {narrow ? pageSize.w : pageSize.w * 2}px; height: {pageSize.h}px;"
	>
		{#if cover}
			<!-- The closed magazine is the cover leaf alone; the inside cover
			     is only revealed while the leaf turns. -->
			<div class="book-page right">
				{@render pageFace('cover')}
			</div>
		{:else}
			{#if !narrow}
				<div class="book-page left" style:--cover-sheet={typeof spread[0] === 'number' ? `sheet-${pages[spread[0]]?.key}` : 'none'}>
					{@render pageFace(spread[0])}
				</div>
			{/if}
			<div class="book-page right" style:--cover-sheet={typeof spread[1] === 'number' ? `sheet-${pages[spread[1]]?.key}` : 'none'}>
				{@render pageFace(spread[1])}
			</div>
		{/if}
		<div class="book-spine" aria-hidden="true"></div>
	</div>
{/if}

<style>
	:global(html[data-vt-cover-zoom]) .book-page {
		view-transition-name: var(--cover-sheet, none);
	}
	.magazine-book {
		position: absolute;
		/* Perspective belongs here, on the book. The leaf keeps its own 3D faces;
		   the book itself stays flat, so a leaf is never sorted away by a
		   preserve-3d ancestor and no filter flattens the fold. */
		perspective: 9000px;
		perspective-origin: 50% 50%;
	}
	.book-page {
		position: absolute;
		top: 0;
		width: 50%;
		height: 100%;
		overflow: hidden;
		background: var(--paper);
		box-shadow: 0 24px 48px rgb(0 0 0 / 0.45);
	}
	.book-page.left {
		left: 0;
		box-shadow:
			0 24px 48px rgb(0 0 0 / 0.45),
			inset -18px 0 26px -22px rgb(0 0 0 / 0.7);
	}
	.book-page.right {
		right: 0;
		box-shadow:
			0 24px 48px rgb(0 0 0 / 0.45),
			inset 18px 0 26px -22px rgb(0 0 0 / 0.7);
	}
	/* A one-page book: the page fills the book and the fold sits on its left
	   edge, so the leaf sweeps off toward the previous page. */
	.magazine-book.is-single .book-page {
		width: 100%;
	}
	.magazine-book.is-single .book-spine {
		display: none;
	}
	.magazine-book.is-single .page-shade.right {
		right: auto;
		left: 0;
		width: 100%;
		background: linear-gradient(90deg, rgb(0 0 0 / 0.55), transparent 58%);
	}
	.book-page :global(.sheet) {
		box-shadow: none;
	}
	.book-spine {
		position: absolute;
		z-index: 4;
		top: 0;
		bottom: 0;
		left: calc(50% - 5px);
		width: 10px;
		pointer-events: none;
		background: linear-gradient(
			90deg,
			rgb(20 15 10 / 0.3),
			transparent 42%,
			rgb(255 250 240 / 0.34) 50%,
			transparent 58%,
			rgb(20 15 10 / 0.3)
		);
	}
	.leaf {
		position: absolute;
		z-index: 3;
		top: 0;
		transform-style: preserve-3d;
		will-change: transform;
		box-shadow: 0 18px 40px rgb(0 0 0 / 0.4);
	}
	.face {
		position: absolute;
		inset: 0;
		overflow: hidden;
		backface-visibility: hidden;
		-webkit-backface-visibility: hidden;
		background: var(--paper);
	}
	.face.back {
		transform: rotateY(180deg);
	}
	.face-shade {
		position: absolute;
		inset: 0;
		pointer-events: none;
	}
	.face.front .face-shade {
		background: linear-gradient(90deg, rgb(0 0 0 / 0.5), transparent 58%);
	}
	.face.back .face-shade {
		background: linear-gradient(270deg, rgb(0 0 0 / 0.5), transparent 58%);
	}
	/* The shadow the lifted leaf casts on the page it has not left or reached. */
	.page-shade {
		position: absolute;
		z-index: 2;
		top: 0;
		width: 50%;
		height: 100%;
		pointer-events: none;
	}
	.page-shade.left {
		left: 0;
		background: linear-gradient(90deg, transparent 46%, rgb(0 0 0 / 0.55));
	}
	.page-shade.right {
		right: 0;
		background: linear-gradient(270deg, transparent 46%, rgb(0 0 0 / 0.55));
	}
	.blank-sheet {
		height: 100%;
		background:
			radial-gradient(72% 58% at 24% 12%, rgb(255 255 255 / 0.26), transparent 70%),
			var(--paper);
	}
</style>
