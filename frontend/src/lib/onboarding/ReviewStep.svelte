<script lang="ts">
	import { linkClass } from '#lib';
	import { summarizeDays, type PaperSchedule } from '../paper/schedule';
	import { stepPath } from './steps';
	import type { Source } from '../paper/types';

	/**
	 * Setup's last step (issue 109): what the first paper will be made from, with
	 * a way back to each choice. "Make my paper" itself is the page's own form.
	 */
	let { sources, schedule }: { sources: Source[]; schedule: PaperSchedule | null } = $props();

	const clock = (time: string) => {
		const [hours, minutes] = time.split(':').map(Number);
		const hour = hours % 12 || 12;
		return `${hour}:${String(minutes).padStart(2, '0')} ${hours < 12 ? 'AM' : 'PM'}`;
	};
</script>

<section aria-labelledby="review-title">
	<h2 id="review-title" class="font-display text-3xl font-black tracking-tight">
		Ready to make your first paper
	</h2>

	<dl class="mt-6 divide-y divide-(--pp-edge) border-y border-(--pp-edge)">
		<div class="flex items-baseline justify-between gap-4 py-4">
			<dt class="font-bold">Sources</dt>
			<dd class="text-right">
				{#if sources.length === 0}
					None yet
				{:else}
					{sources.length}: {sources
						.slice(0, 4)
						.map((source) => source.name)
						.join(', ')}{sources.length > 4 ? `, and ${sources.length - 4} more` : ''}
				{/if}
				<a class={`${linkClass} ml-3 text-sm`} href={stepPath('sources')}>Change</a>
			</dd>
		</div>
		<div class="flex items-baseline justify-between gap-4 py-4">
			<dt class="font-bold">Delivery</dt>
			<dd class="text-right">
				{#if schedule}
					{summarizeDays(schedule.days)} at {clock(schedule.time)}
					<span class="text-sm text-(--pp-ink-3)">({schedule.timezone})</span>
				{:else}
					Weekdays at 7:00 AM
				{/if}
				<a class={`${linkClass} ml-3 text-sm`} href={stepPath('delivery')}>Change</a>
			</dd>
		</div>
	</dl>

	<p class="mt-4 text-sm text-(--pp-ink-2)">
		You can change all of this later, on your Sources page and in your paper's settings.
	</p>
</section>
