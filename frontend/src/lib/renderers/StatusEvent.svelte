<script lang="ts">
	import { formatItemWhen } from '../layout/format';
	import Label from './Label.svelte';
	import type { ItemProps } from './props';

	// A short status line with its time; no summary.
	let { item, timezone, localDate }: ItemProps = $props();

	const when = $derived(formatItemWhen(item.publishedAt, timezone, localDate));
</script>

<div>
	<Label {item} />
	<p class="font-headline mt-1 text-lg leading-snug font-semibold">
		{item.title ?? 'Update'}{#if when}&nbsp;·&nbsp;<time datetime={item.publishedAt}>{when}</time>{/if}
	</p>
</div>
