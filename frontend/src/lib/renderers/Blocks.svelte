<script lang="ts">
	import type { BodyBlock } from '../layout/types';
	import Media from './Media.svelte';

	interface Props {
		blocks: BodyBlock[];
		/** A story's lead image is drawn above the text; skip its copy in the body. */
		skipImageUrl?: string;
	}

	let { blocks, skipImageUrl }: Props = $props();

	const shown = $derived(
		blocks.filter((block) => !(block.kind === 'image' && block.url === skipImageUrl))
	);
</script>

<!--
	The six block kinds of ADR-0010, in document order. Text is escaped by
	Svelte; an image only becomes an <img> when its URL is http(s) (see Media).
-->
{#each shown as block, index (index)}
	{#if block.kind === 'paragraph'}
		<p>{block.text}</p>
	{:else if block.kind === 'heading'}
		<h4 class="font-headline mt-1 mb-1.5 text-[17px] leading-snug font-bold [column-span:none]">
			{block.text}
		</h4>
	{:else if block.kind === 'image'}
		<figure class="mb-2.5 break-inside-avoid">
			<Media image={{ url: block.url, alt: block.alt ?? '' }} ratio="aspect-[4/3]" />
		</figure>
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
			class="font-headline mb-2.5 border-l-[3px] border-(--rule-strong) pl-3 text-[16px] leading-snug italic"
		>
			{block.text}
		</blockquote>
	{:else if block.kind === 'code'}
		<pre
			class="font-label mb-2.5 overflow-x-auto border border-(--rule) bg-(--paper-2) p-2 text-[12px] leading-snug break-inside-avoid whitespace-pre-wrap">{block.text}</pre>
	{/if}
{/each}
