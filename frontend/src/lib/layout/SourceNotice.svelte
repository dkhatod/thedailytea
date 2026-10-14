<script lang="ts">
	import { formatWeekdayClock } from './format';
	import type { SourceNotice } from './types';

	interface Props {
		notice: SourceNotice;
		timezone: string;
		/** Where the Regenerate form posts. The endpoint arrives with #15. */
		regenerateAction: string;
	}

	let { notice, timezone, regenerateAction }: Props = $props();
</script>

<aside
	aria-labelledby="notice-{notice.sectionKey}-{notice.source}"
	class="border border-dashed border-(--rule-strong) p-4 break-inside-avoid"
>
	<p class="font-label text-[10px] tracking-[0.14em] text-(--accent) uppercase">
		Source notice · {notice.source}
	</p>
	<h3
		id="notice-{notice.sectionKey}-{notice.source}"
		class="font-headline mt-1 text-[21px] leading-[1.15] font-bold"
	>
		{notice.source} didn't respond this morning
	</h3>
	<p class="mt-1.5 text-[14px] leading-[1.5] text-(--ink-soft)">
		We couldn't reach it while composing this edition. Everything else here is complete.
	</p>
	{#if notice.lastSuccessfulAt}
		<p class="font-label mt-3 text-[0.68rem] tracking-[0.06em] text-(--muted) uppercase">
			Last successful fetch: {formatWeekdayClock(notice.lastSuccessfulAt, timezone)}
		</p>
	{/if}
	<!-- A plain form, so it works without JavaScript. Wired to #15 later. -->
	<form method="post" action={regenerateAction} class="mt-3 print:hidden">
		<button
			type="submit"
			class="border border-(--rule-strong) px-3 py-1.5 text-[13px] font-semibold hover:bg-(--ink) hover:text-(--paper)"
		>
			Regenerate this edition
		</button>
	</form>
</aside>
