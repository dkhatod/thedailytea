<script lang="ts">
	import { labelClass } from '#lib';
	import { WEEKDAYS, type PaperSchedule } from '../paper/schedule';

	/**
	 * Setup's second step (issue 109): when the paper arrives. The days and the
	 * time; the timezone is the one chosen at sign-up, shown, not asked again.
	 * A plain form: Continue saves and goes to the review.
	 */
	let {
		paperId,
		schedule,
		message = null
	}: {
		paperId: string;
		/** The paper's current schedule (weekdays at 07:00 unless changed). */
		schedule: PaperSchedule | null;
		message?: string | null;
	} = $props();

	const days = $derived(new Set(schedule?.days ?? [1, 2, 3, 4, 5]));
</script>

<section aria-labelledby="delivery-title">
	<h2 id="delivery-title" class="font-display text-3xl font-black tracking-tight">
		When should it arrive?
	</h2>
	<p class="mt-2 leading-relaxed text-(--pp-ink-2)">
		A new edition is made on these days, at this time. Each one has an end; nothing arrives in
		between.
	</p>

	<form id="delivery-form" method="POST" action="?step=delivery&/saveDelivery" class="mt-6">
		<input type="hidden" name="profile_id" value={paperId} />
		<fieldset>
			<legend class={labelClass}>Days</legend>
			<div class="mt-2 flex flex-wrap gap-2">
				{#each WEEKDAYS as day (day.iso)}
					<label class="day">
						<input type="checkbox" name="day" value={day.iso} checked={days.has(day.iso)} />
						<span aria-hidden="true">{day.short}</span>
						<span class="sr-only">{day.long}</span>
					</label>
				{/each}
			</div>
		</fieldset>

		<label for="delivery-time" class={`${labelClass} mt-6 block`}>Time</label>
		<input
			id="delivery-time"
			name="time"
			type="time"
			required
			value={schedule?.time ?? '07:00'}
			class="mt-1 border-0 border-b border-(--pp-ink-3) bg-transparent py-2 text-lg"
		/>
		{#if schedule?.timezone}
			<p class="mt-2 text-sm text-(--pp-ink-3)">
				In your timezone, {schedule.timezone}. You can change it later in your profile.
			</p>
		{/if}

		{#if message}
			<p role="alert" class="mt-4 text-sm font-bold text-(--pp-red)">{message}</p>
		{/if}
	</form>
</section>

<style>
	.day {
		position: relative;
		display: inline-flex;
		cursor: pointer;
	}
	.day input {
		position: absolute;
		opacity: 0;
		inset: 0;
		cursor: pointer;
	}
	.day span[aria-hidden] {
		min-width: 3.2rem;
		padding: 8px 10px;
		text-align: center;
		border: 1.5px solid var(--pp-coffee, #3f2417);
		border-radius: 5px;
		font:
			600 11px/1 'Inter',
			system-ui,
			sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--pp-coffee, #3f2417);
	}
	.day input:checked + span {
		background: var(--pp-coffee, #3f2417);
		color: var(--pp-paper, #f6f2ea);
	}
	.day input:focus-visible + span {
		outline: 2px solid var(--pp-tea, #8e5f2e);
		outline-offset: 2px;
	}
</style>
