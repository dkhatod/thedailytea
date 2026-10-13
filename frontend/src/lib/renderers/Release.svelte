<script lang="ts">
	import Label from './Label.svelte';
	import type { ItemProps } from './props';

	let { item }: ItemProps = $props();

	const paragraphs = $derived(item.body ?? (item.summary ? [item.summary] : []));
</script>

<Label {item} />
<h3 class="story-headline font-headline mt-1.5 text-xl leading-[1.12] font-bold">
	{item.title ?? 'Untitled'}
</h3>
{#if paragraphs.length > 0}
	<div class="story-body mt-2 text-justify text-[0.86rem] leading-[1.45] hyphens-auto [&>p]:mb-3">
		{#each paragraphs as paragraph, index (index)}
			<p>{paragraph}</p>
		{/each}
	</div>
{/if}
