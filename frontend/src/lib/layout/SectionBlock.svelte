<script lang="ts">
	import { rendererFor } from '../renderers';
	import LeadStory from './LeadStory.svelte';
	import { gridColumnsClass, storyId, type PlacedSection } from './plan';
	import SourceNotice from './SourceNotice.svelte';
	import StoryShell from './StoryShell.svelte';

	interface Props {
		section: PlacedSection;
		timezone: string;
		localDate: string;
		regenerateAction: string;
	}

	let { section, timezone, localDate, regenerateAction }: Props = $props();

	const headingId = $derived(`section-${section.key}`);
	const platforms = $derived([
		...new Set(section.items.map((item) => item.platform).filter((p): p is string => !!p))
	]);
	const count = $derived(section.items.length);
	const cells = $derived(count + section.notices.length);

	// "FROM SUBSTACK · 3 STORIES": only what the data actually says.
	const meta = $derived(
		[
			platforms.length > 0 ? `From ${platforms.join(', ')}` : null,
			count > 0 ? `${count} ${count === 1 ? 'story' : 'stories'}` : null
		]
			.filter(Boolean)
			.join(' · ')
	);

	// A hairline centred in the gap, so every cell in a row has the same width.
	const CELL =
		'relative min-[720px]:not-first:before:absolute min-[720px]:not-first:before:inset-y-0 min-[720px]:not-first:before:-left-6 min-[720px]:not-first:before:w-px min-[720px]:not-first:before:bg-(--rule)';
</script>

<section aria-labelledby={headingId} class="@container scroll-mt-6">
	<!-- The section title sits between two rules, as a printed section head does. -->
	<div class="mb-6 break-after-avoid">
		<div class="flex items-center gap-4">
			<span class="h-px flex-1 bg-(--rule-strong)"></span>
			<h2 id={headingId} class="text-[0.8rem] font-bold tracking-[0.28em] uppercase">
				{section.title}
			</h2>
			<span class="h-px flex-1 bg-(--rule-strong)"></span>
		</div>
		{#if meta}
			<p
				class="font-label mt-1.5 text-center text-[0.66rem] tracking-[0.08em] text-(--muted) uppercase"
			>
				{meta}
			</p>
		{/if}
	</div>

	{#if section.style === 'lead' && count > 0}
		{@const [lead, ...rest] = section.items}
		<LeadStory {lead} {rest} backTo={headingId} {timezone} {localDate} />
	{:else if count > 0 || section.notices.length > 0}
		<div
			class={[
				section.style === 'grid'
					? ['grid grid-cols-1 gap-x-12 gap-y-8', gridColumnsClass(cells)]
					: 'divide-y divide-(--rule) [&>*]:py-3 first:[&>*]:pt-0'
			]}
		>
			{#each section.items as item (item.sectionKey + ':' + item.position)}
				{@const Renderer = rendererFor(item.type)}
				<div class={section.style === 'grid' ? CELL : ''}>
					<StoryShell id={storyId(item)} backTo={headingId}>
						<Renderer {item} style={section.style} {timezone} {localDate} />
					</StoryShell>
				</div>
			{/each}
			{#each section.notices as notice (notice.source)}
				<div class={section.style === 'grid' ? CELL : ''}>
					<SourceNotice {notice} {timezone} {regenerateAction} />
				</div>
			{/each}
		</div>
	{:else if section.message}
		<p class="text-center text-sm text-(--muted) italic">{section.message}</p>
	{/if}
</section>
