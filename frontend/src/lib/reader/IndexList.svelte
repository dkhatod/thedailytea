<script lang="ts">
	/**
	 * The edition's contents, drawn from the plan's own rows (`TASK-DK0340`).
	 *
	 * The plan fills an index page's `index` after every sheet exists, so its page numbers are the
	 * printed ones; the sheet draws what the plan states and numbers nothing itself. A held story
	 * lists with its reason and no page, because it was not printed.
	 *
	 * Two routes reach this sheet and each states the same two facts: the plan's own index item
	 * carries them as `title`/`summary`, and a stored edition carries them as `display.index` on
	 * the row `plan_rows.index_page` writes. One drawer, so the two can never print differently.
	 */
	import type { EditionItem } from '../layout/types';

	// The index lists what is inside; the close states what the edition did and held. One sheet
	// shape, two roles, and the marker says which - so an audit can tell them apart (TASK-DK0340).
	let { item, headPx, rowPx, role = 'index' }: { item: EditionItem; headPx?: number | null; rowPx: number; role?: string } = $props();

	const stated = $derived(item.display?.index);
</script>

<div class="index-sheet" data-index={role === 'index' ? '' : undefined} data-close={role === 'close' ? '' : undefined}>
	<p
		class="story-headline font-headline font-bold"
		style="font-size: {headPx ?? rowPx}px; line-height: 1.14;"
	>
		{stated?.headline ?? item.title}
	</p>
	<p
		class="story-deck font-body mt-1"
		style="font-size: calc(var(--reader-leading, 1.5) * var(--reader-size, 15px) * 0.6); line-height: 1.3;"
		data-index-rows={role === 'index' ? '' : undefined} data-close-rows={role === 'close' ? '' : undefined}
	>
		{stated?.text ?? item.summary}
	</p>
</div>
