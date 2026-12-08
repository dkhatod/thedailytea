<script lang="ts">
	/**
	 * A story the edition could not fit, drawn as a door (TASK-DK0297, DK0336).
	 *
	 * The plan's close page states one brief per story held for length: the source's own title, the
	 * deck it states, and the item's own URL. This is the product reader's half of that promise -
	 * the slice surface drew these links and the product drew nothing, because a close page has no
	 * regions for the adapter to read. Nothing here is invented: a row with no URL says so rather
	 * than pretending to be a link, and a source that states no deck says that too.
	 */
	import { ROLES } from '../layout/page';
	import type { EditionItem } from '../layout/types';

	let { item }: { item: EditionItem } = $props();
</script>

<div class="door" data-door={item.placement?.blockKey ?? item.sectionKey}>
	<h3 class="story-headline font-headline font-bold" style="font-size: {ROLES.brief.titlePx}px; line-height: 1.16;">
		{#if item.url}
			<a href={item.url} target="_blank" rel="noreferrer noopener" data-door-link="">{item.title}</a>
		{:else}
			<span data-door-unavailable="">{item.title} — link unavailable</span>
		{/if}
	</h3>
	{#if item.summary}
		<p class="story-deck font-body mt-1" style="font-size: calc(var(--reader-leading, 22.5px) * 0.6); line-height: 1.3;" data-door-summary="">
			{item.summary}
		</p>
	{:else}
		<p
			class="font-label mt-1 tracking-[0.14em] text-(--muted) uppercase"
			style="font-size: 8px;"
			data-door-absent=""
		>
			the source states no summary
		</p>
	{/if}
</div>
