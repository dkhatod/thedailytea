<script lang="ts">
	import { rendererFor } from '../renderers';
	import { pageSpan } from './columns';
	import { storyId, storySpans } from './plan';
	import StoryShell from './StoryShell.svelte';
	import type { EditionItem } from './types';

	interface Props {
		lead: EditionItem;
		/** The other stories in the section, set in a row beneath the lead. */
		rest: EditionItem[];
		/** The heading id "Back to the page" returns to. */
		backTo: string;
		timezone: string;
		localDate: string;
	}

	let { lead, rest, backTo, timezone, localDate }: Props = $props();

	const Lead = $derived(rendererFor(lead.type));
	const spans = $derived(storySpans(rest.length));
</script>

<!--
	The lead runs the full width of the page under its banner headline, its
	text in two columns. The other front-page stories follow in a ruled row.
	All of it, in full.
-->
<StoryShell id={storyId(lead)} {backTo} item={lead}>
	<Lead item={lead} style="lead" span={2} {timezone} {localDate} />
</StoryShell>

{#if rest.length > 0}
	<div
		class="mt-6 grid grid-cols-1 gap-x-[18px] gap-y-6 border-t-[3px] border-double border-(--rule-strong) pt-4 min-[900px]:grid-cols-2 [&>*]:border-(--rule) min-[900px]:[&>*]:border-l min-[900px]:[&>*]:pl-[18px] min-[900px]:[&>*:first-child]:border-l-0 min-[900px]:[&>*:first-child]:pl-0"
	>
		{#each rest as item, index (item.sectionKey + ':' + item.position)}
			{@const Renderer = rendererFor(item.type)}
			<div class={pageSpan(spans[index] ?? 1)}>
				<StoryShell id={storyId(item)} {backTo} {item}>
					<Renderer {item} style="list" span={spans[index] ?? 1} {timezone} {localDate} />
				</StoryShell>
			</div>
		{/each}
	</div>
{/if}
