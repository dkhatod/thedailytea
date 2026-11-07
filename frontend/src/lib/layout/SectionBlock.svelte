<script lang="ts">
	import { rendererFor } from '../renderers';
	import { pageSpan } from './columns';
	import LeadStory from './LeadStory.svelte';
	import { storyId, storySpans, type PlacedSection } from './plan';
	import SourceNotice from './SourceNotice.svelte';
	import StoryShell from './StoryShell.svelte';

	interface Props {
		section: PlacedSection;
		timezone: string;
		localDate: string;
		regenerateAction: string;
	}

	let { section, timezone, localDate, regenerateAction }: Props = $props();

	// The sheet draws the section's head; "Back" returns to it.
	const headingId = $derived(`section-${section.key}`);
	const count = $derived(section.items.length);
	const spans = $derived(storySpans(count + section.notices.length));
	const isLead = $derived(section.style === 'lead' && count > 0);
</script>

<section aria-labelledby={headingId} class="@container">
	{#if isLead}
		{@const [lead, ...rest] = section.items}
		<LeadStory {lead} {rest} backTo={headingId} {timezone} {localDate} />
	{:else if count > 0 || section.notices.length > 0}
		<!-- Stories side by side across the two columns, a rule between each. -->
		<div
			class="grid grid-cols-1 gap-x-[18px] gap-y-6 min-[900px]:grid-cols-2 [&>*]:border-(--rule) min-[900px]:[&>*]:border-l min-[900px]:[&>*]:pl-[18px] min-[900px]:[&>*:first-child]:border-l-0 min-[900px]:[&>*:first-child]:pl-0"
		>
			{#each section.items as item, index (item.sectionKey + ':' + item.position)}
				{@const Renderer = rendererFor(item.type)}
				<div class={pageSpan(spans[index] ?? 2)}>
					<StoryShell id={storyId(item)} backTo={headingId} {item}>
						<Renderer
							{item}
							style={section.style}
							span={spans[index] ?? 2}
							{timezone}
							{localDate}
						/>
					</StoryShell>
				</div>
			{/each}
			{#each section.notices as notice, index (notice.source)}
				<div class={pageSpan(spans[count + index] ?? 2)}>
					<SourceNotice {notice} {timezone} {regenerateAction} />
				</div>
			{/each}
		</div>
	{:else if section.message}
		<p class="text-center text-[13px] text-(--muted) italic">{section.message}</p>
	{/if}
</section>
