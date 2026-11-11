<script lang="ts">
	import type { BodyBlock } from '../layout/types';
	import Media from './Media.svelte';
	import Paragraph from './Paragraph.svelte';

	interface Props {
		blocks: BodyBlock[];
		/** A story's lead image is drawn above the text; skip its copy in the body. */
		skipImageUrl?: string;
		/** A placed page uses a measured, uncropped photo box. */
		preview?: boolean;
		/** The frozen plate ratio; a pre-contract edition keeps the old float. */
		imageAspect?: string | null;
		/** The body index of `blocks[0]`, so a run's inline rows can be looked up. */
		offset?: number;
		/** Rows the composer charged for an inline picture, by body index. */
		inlineRows?: Map<number, number>;
		/** A page row in page pixels, so a measured box is a real length. */
		rowPx?: number;
	}

	let {
		blocks,
		skipImageUrl,
		preview = false,
		imageAspect = null,
		offset = 0,
		inlineRows,
		rowPx = 26
	}: Props = $props();

	/* The body index rides with each block: an inline picture's rows are keyed
	   by the index the composer used, and a skipped plate must not shift it. */
	const shown = $derived(
		blocks
			.map((block, index) => ({ block, index }))
			.filter(
				({ block }) =>
					!(block.kind === 'image' && block.url === skipImageUrl)
			)
	);
</script>

<style>
	/* A legacy cut (no frozen ratio) takes a third of its column and lets the
	   type wrap beside it, so the measure that remains still reads as a line
	   of type. A contract edition spans every column instead. */
	.cut {
		float: left;
		width: 33.333%;
		margin-right: 10px;
	}

	/* A pull-quote interrupts every column of the story it sits in. */
	.span-all {
		column-span: all;
	}
</style>

<!--
	The six block kinds of ADR-0010, in document order. Text is escaped by
	Svelte; an image only becomes an <img> when its URL is http(s) (see Media).
-->
{#each shown as { block, index } (index)}
	{#if block.kind === 'paragraph'}<Paragraph {block} {preview} />
	{:else if block.kind === 'heading'}
		<h4 class="font-headline mt-1 mb-1.5 text-[17px] leading-snug font-bold [column-span:none]">
			{block.text}
		</h4>
	{:else if block.kind === 'image'}
		{@const rows = inlineRows?.get(offset + index)}
		{#if rows}
			<!-- The composer measured this picture: a divider prints as a thin
			     line, a small picture at its own size. Never inflated. -->
			<figure
				class="mx-auto break-inside-avoid"
				style="height: {rows * rowPx}px;"
			>
				<Media
					image={{ url: block.url, alt: block.alt ?? '' }}
					ratio=""
					fill
					natural
					fit="contain"
				/>
			</figure>
		{:else}
			<!-- On a printed page a picture prints at the column measure, where
			     the composer charged its box; a pre-contract edition keeps the old
			     floated cut. In the article view it is the full image. -->
			<figure
				class="mb-2 break-inside-avoid"
				class:w-full={preview && !!imageAspect}
				class:cut={preview && !imageAspect}
				class:mx-0={preview}
			>
				<Media
					image={{ url: block.url, alt: block.alt ?? '' }}
					ratio={preview && !imageAspect ? 'aspect-[4/5]' : ''}
					aspectRatio={imageAspect}
					fit={preview && imageAspect ? 'cover' : 'contain'}
				/>
			</figure>
		{/if}
	{:else if block.kind === 'list'}
		{#if block.ordered}
			<ol class="mb-2.5 list-decimal pl-5">
				{#each block.items as entry, itemIndex (itemIndex)}<li>{entry}</li>{/each}
			</ol>
		{:else}
			<ul class="mb-2.5 list-disc pl-5">
				{#each block.items as entry, itemIndex (itemIndex)}<li>{entry}</li>{/each}
			</ul>
		{/if}
	{:else if block.kind === 'quote'}
		<blockquote
			class="font-headline mb-2.5 border-l-[3px] border-(--rule-strong) pl-3 text-[17px] leading-snug italic"
			class:span-all={preview}
		>
			{block.text}
		</blockquote>
	{:else if block.kind === 'code'}
		<pre
			class="font-label mb-2.5 overflow-x-auto border border-(--rule) bg-(--paper-2) p-2 text-[13px] leading-snug break-inside-avoid whitespace-pre-wrap">{block.text}</pre>
	{/if}
{/each}
