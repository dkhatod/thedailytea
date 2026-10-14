<script lang="ts">
	import Label from './Label.svelte';
	import Media from './Media.svelte';
	import type { ItemProps } from './props';

	// Also the generic fallback for unknown item types (registry in ./index.ts).
	// Stories are read in place: the full text, no link out.
	let { item, style }: ItemProps = $props();

	const paragraphs = $derived(item.body ?? (item.summary ? [item.summary] : []));
	const lead = $derived(style === 'lead');
</script>

<Label {item} />
<h3
	class={[
		'story-headline font-headline mt-1.5 font-bold tracking-tight',
		lead
			? 'mx-auto max-w-[24ch] text-center text-[2.25rem] leading-[1.03] min-[720px]:text-5xl'
			: style === 'compact'
				? 'text-lg leading-snug'
				: style === 'grid'
					? 'text-xl leading-[1.12]'
					: 'text-2xl leading-[1.1]'
	]}
>
	{item.title ?? 'Untitled'}
</h3>

{#if item.image}
	<figure class="mt-4">
		<Media image={item.image} ratio={lead ? 'aspect-[16/9]' : 'aspect-[4/3]'} />
		{#if item.image.caption}
			<figcaption class="mt-1.5 text-xs leading-snug text-(--muted) italic">
				{item.image.caption}
			</figcaption>
		{/if}
	</figure>
{/if}

{#if lead && item.summary && item.body}
	<p class="font-headline mt-4 text-lg leading-snug font-semibold italic">{item.summary}</p>
{/if}

{#if lead && item.pullQuote}
	<aside class="mx-auto mt-5 max-w-md border border-(--rule-strong) p-3 text-center">
		<p class="font-headline text-lg leading-tight font-bold tracking-tight">{item.pullQuote}</p>
	</aside>
{/if}

{#if paragraphs.length > 0 && style !== 'compact'}
	<div
		class={[
			'story-body mt-3 text-justify text-[0.86rem] leading-[1.45] hyphens-auto [&>p]:mb-3',
			lead &&
				'min-[720px]:columns-2 min-[720px]:gap-6 min-[720px]:[column-rule:1px_solid_var(--rule)] [&>p:first-child]:first-letter:float-left [&>p:first-child]:first-letter:mr-1.5 [&>p:first-child]:first-letter:font-headline [&>p:first-child]:first-letter:text-[3.1rem] [&>p:first-child]:first-letter:leading-[0.8] [&>p:first-child]:first-letter:font-bold'
		]}
	>
		{#each paragraphs as paragraph, index (index)}
			<p>{paragraph}</p>
		{/each}
	</div>
{/if}
