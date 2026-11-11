<script lang="ts">
	import { formatItemWhen } from '../layout/format';
	import Label from './Label.svelte';
	import { facetsOf } from '../looks/facets';
	import type { ItemProps } from './props';

	// A short status line with its time; no summary.
	let { item, timezone, localDate }: ItemProps = $props();

	const facets = $derived(facetsOf(item));
	const when = $derived(formatItemWhen(facets.when ?? null, timezone, localDate));
</script>

<div>
	<Label {item} />
	<p class="font-headline mt-1 text-lg leading-snug font-semibold">
		{facets.title || 'Update'}{#if when}&nbsp;·&nbsp;<time datetime={facets.when}>{when}</time>{/if}
	</p>
</div>
