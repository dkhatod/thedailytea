<script lang="ts">
	import { rendererFor } from '../renderers';
	import { storyId } from './plan';
	import StoryShell from './StoryShell.svelte';
	import type { EditionItem } from './types';

	interface Props {
		lead: EditionItem;
		/** The other stories in the section, set beside the lead. */
		rest: EditionItem[];
		/** The heading id "Back to the page" returns to. */
		backTo: string;
		timezone: string;
		localDate: string;
	}

	let { lead, rest, backTo, timezone, localDate }: Props = $props();

	const Lead = $derived(rendererFor(lead.type));
</script>

<div class="grid gap-x-8 gap-y-8 min-[1024px]:grid-cols-12">
	<!-- The lead: banner headline, photograph and the story in justified columns. -->
	<div class={rest.length > 0 ? 'min-[1024px]:col-span-8' : 'min-[1024px]:col-span-12'}>
		<StoryShell id={storyId(lead)} {backTo}>
			<Lead item={lead} style="lead" {timezone} {localDate} />
		</StoryShell>
	</div>

	<!-- The rest of the front page, each in its own panel. -->
	{#if rest.length > 0}
		<div
			class="divide-y divide-(--rule) min-[1024px]:col-span-4 min-[1024px]:border-l min-[1024px]:border-(--rule) min-[1024px]:pl-6 [&>*]:py-4 first:[&>*]:pt-0"
		>
			{#each rest as item (item.sectionKey + ':' + item.position)}
				{@const Renderer = rendererFor(item.type)}
				<div>
					<StoryShell id={storyId(item)} {backTo}>
						<Renderer {item} style="list" {timezone} {localDate} />
					</StoryShell>
				</div>
			{/each}
		</div>
	{/if}
</div>
