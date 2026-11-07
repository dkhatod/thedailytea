<script lang="ts">
	import type { Snippet } from 'svelte';
	import WhyHere from './WhyHere.svelte';
	import type { EditionItem } from './types';

	interface Props {
		/** The URL fragment that zooms into this story. */
		id: string;
		/** Where "Back to the page" returns to: the section's heading id. */
		backTo: string;
		/** The story this shell holds, so it can explain its own place (T5). */
		item: EditionItem;
		children: Snippet;
	}

	let { id, backTo, item, children }: Props = $props();
</script>

<!--
	One story. In the page it is a panel with its full text; with its id in the
	URL fragment it fills the screen (see `.story:target` in layout.css).
-->
<article {id} class="story break-inside-avoid p-1">
	<a class="story-open" href="#{id}"><span class="sr-only">Zoom in to read this story</span></a>
	<div class="story-inner">
		{@render children()}
	</div>
	<p class="story-why mx-auto mt-6 flex max-w-[76rem] items-center gap-2 print:hidden">
		<WhyHere {item} />
		<span class="font-label text-[11px] tracking-[0.08em] uppercase text-(--muted)">Why here?</span>
	</p>
	<p class="story-close mx-auto mt-8 max-w-[76rem] print:hidden">
		<a
			href="#{backTo}"
			class="font-label border border-(--rule-strong) px-3 py-1.5 text-xs tracking-[0.08em] uppercase hover:bg-(--ink) hover:text-(--paper)"
			>← Back to the page</a
		>
	</p>
</article>
