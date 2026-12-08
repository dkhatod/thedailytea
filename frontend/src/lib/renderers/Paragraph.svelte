<script lang="ts">
	import type { BodyBlock } from '../layout/types';

	interface Props {
		/** One paragraph: the words this page prints, and the piece it is, if a break split it. */
		block: Extract<BodyBlock, { kind: 'paragraph' }>;
		/** A placed page's tighter spacing. */
		preview: boolean;
	}

	let { block, preview }: Props = $props();
</script>

<!--
	A paragraph a page break continued prints its own piece, and the plan's numbers
	ride on it: the piece it is, of how many, and the line the plan cut at
	(TASK-DK0321). Nothing here cuts text — the piece was cut once, by the plan.
-->
<p
	class={preview ? 'mb-[10px]' : ''}
	data-part={block.part?.index}
	data-parts={block.part?.of}
	data-split-after={block.part?.splitAfterLines}
	data-split-at={block.part?.splitOffsetUtf16}
	data-lines={block.part?.lines}
>
	{block.text}
</p>
