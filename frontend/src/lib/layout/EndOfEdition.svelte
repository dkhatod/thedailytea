<script lang="ts">
	import { formatNextEdition } from '../paper/schedule';
	import type { NextEdition } from './types';

	interface Props {
		weekday: string;
		/** Where "Finish issue" posts. The endpoint does not exist yet. */
		finishAction: string;
		canPrint: boolean;
		nextEdition?: NextEdition | null;
		/** The paper's settings page, where the schedule is changed. */
		settingsHref?: string | null;
	}

	let { weekday, finishAction, canPrint, nextEdition = null, settingsHref = null }: Props =
		$props();
</script>

<section aria-labelledby="end-of-edition" class="py-6 text-center">
	<p class="font-label text-[12px] tracking-[0.3em]">— 30 —</p>
	<h2 id="end-of-edition" class="font-headline mt-2 text-[30px] leading-tight font-bold">
		That's everything in {weekday}'s edition.
	</h2>
	<p class="mx-auto mt-2 max-w-sm text-[15px] text-(--muted)">
		Nothing else will be added to this edition.
	</p>
	{#if nextEdition}
		<p class="mx-auto mt-1 max-w-sm text-[15px]" data-testid="next-edition">
			Your next edition: {formatNextEdition(nextEdition.at, nextEdition.timezone)}.
			{#if settingsHref}
				<a href={settingsHref} class="underline print:hidden">Change schedule</a>
			{/if}
		</p>
	{/if}
	<div class="mt-4 flex flex-wrap items-center justify-center gap-2.5 print:hidden">
		<!-- A plain form, so it works without JavaScript. -->
		<form method="post" action={finishAction}>
			<button
				type="submit"
				class="font-label bg-(--ink) px-4 py-2 text-[13px] font-semibold text-(--paper) hover:opacity-90"
			>
				Finish issue
			</button>
		</form>
		{#if canPrint}
			<button
				type="button"
				onclick={() => window.print()}
				class="font-label border border-(--rule-strong) px-4 py-2 text-[13px] font-semibold hover:bg-(--ink) hover:text-(--paper)"
			>
				Print this edition
			</button>
		{/if}
	</div>
</section>
