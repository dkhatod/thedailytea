<script lang="ts">
	import { textColumnClass } from '../layout/columns';
	import Blocks from './Blocks.svelte';
	import Label from './Label.svelte';
	import Media from './Media.svelte';
	import type { ItemProps } from './props';

	// Also the generic fallback for unknown item types (registry in ./index.ts).
	// A story is printed whole, in as many narrow columns as it spans.
	let { item, style, span = 1 }: ItemProps = $props();

	// No body (an older API, or a source with none): the summary stands in for it.
	const blocks = $derived(
		item.body ?? (item.summary ? [{ kind: 'paragraph' as const, text: item.summary }] : [])
	);
	const lead = $derived(style === 'lead');
	// A lead's italic deck, set under the banner, when there is body text to follow.
	const deck = $derived(lead && item.body && item.summary ? item.summary : null);
	const dropCap =
		'[&>p:first-of-type]:first-letter:float-left [&>p:first-of-type]:first-letter:mr-1.5 [&>p:first-of-type]:first-letter:font-headline [&>p:first-of-type]:first-letter:text-[3.6rem] [&>p:first-of-type]:first-letter:leading-[0.78] [&>p:first-of-type]:first-letter:font-bold';
</script>

<Label {item} />
<!-- svelte-ignore a11y_no_noninteractive_tabindex (a headline is the keyboard handle for its article) -->
<h3
	tabindex="0"
	class={[
		'story-headline font-headline mt-1 font-bold',
		lead
			? 'text-center text-[2rem] leading-[1.04] tracking-tight uppercase min-[900px]:text-[2.6rem]'
			: style === 'compact'
				? 'text-[16px] leading-[1.25]'
				: span >= 2
					? 'text-[30px] leading-[1.1]'
					: 'text-[24px] leading-[1.12]'
	]}
>
	{item.title ?? 'Untitled'}
</h3>

{#if deck}
	<p
		class="font-headline mx-auto mt-2 max-w-[44ch] border-y border-(--rule) py-2 text-center text-[17px] leading-snug italic"
	>
		{deck}
	</p>
{/if}

{#if item.image}
	<figure class="mt-3">
		<Media image={item.image} ratio={lead ? 'aspect-[21/9]' : 'aspect-[4/3]'} />
		{#if item.image.caption}
			<figcaption class="font-headline mt-1 text-[12px] leading-snug text-(--muted) italic">
				{item.image.caption}
			</figcaption>
		{/if}
	</figure>
{/if}

{#if lead && item.pullQuote}
	<aside class="mx-auto mt-3 max-w-md border-y-[3px] border-double border-(--rule-strong) py-2 text-center">
		<p class="font-headline text-[20px] leading-tight font-bold italic">{item.pullQuote}</p>
	</aside>
{/if}

{#if blocks.length > 0 && style !== 'compact'}
	<div
		class={[
			'story-body mt-3 text-justify text-[15px] leading-[1.55] hyphens-auto [&>p]:mb-2.5 [&>p]:indent-4',
			textColumnClass(span),
			span > 1 && 'min-[900px]:gap-x-[18px] min-[900px]:[column-rule:1px_solid_rgb(31_26_20/0.3)]',
			(lead || span >= 2) && dropCap
		]}
	>
		<Blocks {blocks} skipImageUrl={item.image?.url} />
	</div>
{/if}
