<script lang="ts">
	import { textColumns } from '../layout/columns';
	import Label from './Label.svelte';
	import type { ItemProps } from './props';

	let { item, span = 1 }: ItemProps = $props();

	const paragraphs = $derived(item.body ?? (item.summary ? [item.summary] : []));
</script>

<Label {item} />
<h3 class="story-headline font-headline mt-1 text-[24px] leading-[1.12] font-bold">
	{item.title ?? 'Untitled'}
</h3>
{#if paragraphs.length > 0}
	<div class={['story-body mt-2 text-justify text-[15px] leading-[1.55] hyphens-auto [&>p]:mb-2.5 [&>p]:indent-4', textColumns(span), span > 1 && 'min-[900px]:gap-x-[18px] min-[900px]:[column-rule:1px_solid_rgb(31_26_20/0.3)]']}>
		{#each paragraphs as paragraph, index (index)}
			<p>{paragraph}</p>
		{/each}
	</div>
{/if}
