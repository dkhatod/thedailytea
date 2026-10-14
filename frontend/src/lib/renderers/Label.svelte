<script lang="ts">
	import type { EditionItem } from '../layout/types';

	let { item }: { item: EditionItem } = $props();

	const parts = $derived(
		[item.platform, item.source, item.byline && `By ${item.byline}`].filter(
			(part): part is string => Boolean(part)
		)
	);
</script>

<p class="font-label text-[10px] tracking-[0.16em] text-(--muted) uppercase">
	{parts.join(' · ')}
</p>
