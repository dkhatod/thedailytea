<script lang="ts">
	/**
	 * The edition's contents, drawn from the plan's own rows (`TASK-DK0340`).
	 *
	 * The plan fills an index page's `index` after every sheet exists, so its page numbers are the
	 * printed ones; the sheet draws what the plan states and numbers nothing itself. A held story
	 * lists with its reason and no page, because it was not printed.
	 */
	import type { EditionItem } from '../layout/types';

	let { item, headPx, rowPx }: { item: EditionItem; headPx?: number | null; rowPx: number } = $props();
</script>

<div class="index-sheet" data-index="">
	<p
		class="story-headline font-headline font-bold"
		style="font-size: {headPx ?? rowPx}px; line-height: 1.14;"
	>
		{item.title}
	</p>
	<p
		class="story-deck font-body mt-1"
		style="font-size: calc(var(--reader-leading, 1.5) * var(--reader-size, 15px) * 0.6); line-height: 1.3;"
		data-index-rows=""
	>
		{item.summary}
	</p>
</div>
