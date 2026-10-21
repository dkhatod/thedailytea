<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass } from '#lib';
	import { formatNextEdition, summarizeDays, WEEKDAYS } from '../../../../lib/paper/schedule';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let saving = $state(false);

	const schedule = $derived(data.schedule);
	const chosen = $derived(new Set(schedule.days));
</script>

<svelte:head>
	<title>Paper settings · The Daily Tea</title>
</svelte:head>

<main class="mx-auto max-w-3xl px-4 py-10 font-serif text-neutral-900">
	<header class="border-b-4 border-double border-neutral-800 pb-4 text-center">
		<p class="text-xs tracking-[0.3em] text-neutral-500 uppercase">The Daily Tea</p>
		<h1 class="mt-1 text-4xl font-bold tracking-tight">Paper settings</h1>
	</header>

	<p class="mt-4 text-sm"><a href="/home" class="underline">← Back to your paper</a></p>

	<section aria-labelledby="schedule" class="mt-6">
		<h2 id="schedule" class="border-b border-neutral-400 pb-1 text-xl font-bold">Schedule</h2>

		<p role="status" class="mt-3 text-base" data-testid="next-edition">
			{#if schedule.next_compose_at}
				Next edition: <strong>{formatNextEdition(schedule.next_compose_at, schedule.timezone)}</strong>
			{:else}
				No edition is scheduled. Save a schedule to start one.
			{/if}
		</p>
		<p class="mt-1 text-sm text-neutral-700">
			{summarizeDays(schedule.days)} at {schedule.time}, {schedule.timezone} time. A new edition is
			waiting the next time you visit after it is made.
		</p>

		<form
			method="POST"
			action="?/schedule"
			class="mt-4 flex flex-col gap-4"
			use:enhance={() => {
				saving = true;
				return async ({ update }) => {
					// Keep the user's edits on failure; reload the server data on success.
					await update({ reset: false });
					saving = false;
				};
			}}
		>
			<fieldset>
				<legend class="text-sm font-semibold">Days</legend>
				<div class="mt-1.5 flex flex-wrap gap-2">
					{#each WEEKDAYS as day (day.iso)}
						<label
							class="flex items-center gap-1.5 rounded border-2 border-neutral-500 px-2.5 py-1.5 text-sm has-checked:border-neutral-900 has-checked:bg-neutral-900 has-checked:text-white"
						>
							<input
								type="checkbox"
								name="day"
								value={day.iso}
								checked={chosen.has(day.iso)}
								class="accent-neutral-900"
							/>
							<abbr title={day.long} class="no-underline">{day.short}</abbr>
						</label>
					{/each}
				</div>
			</fieldset>

			<label class="flex max-w-48 flex-col gap-1.5 text-sm font-semibold">
				Time ({schedule.timezone})
				<input type="time" name="time" required value={schedule.time} step="60" class={inputClass} />
			</label>

			<div class="max-w-48">
				<button disabled={saving} class={buttonClass}>Save schedule</button>
			</div>

			{#if form && 'message' in form}
				<p role="alert" class="text-sm text-red-700">{form.message}</p>
			{:else if form && 'saved' in form}
				<p role="status" class="text-sm text-neutral-700">Schedule saved.</p>
			{/if}
		</form>
	</section>
</main>
