<script lang="ts">
	interface Props {
		weekday: string;
		/** Where "Finish issue" posts. The endpoint does not exist yet. */
		finishAction: string;
		canPrint: boolean;
	}

	let { weekday, finishAction, canPrint }: Props = $props();
</script>

<section
	aria-labelledby="end-of-edition"
	class="mt-14 border-t border-(--rule-strong) pt-8 text-center"
>
	<p class="font-label text-sm tracking-[0.3em]">— 30 —</p>
	<h2
		id="end-of-edition"
		class="font-headline mt-3 text-3xl leading-tight font-bold sm:text-4xl"
	>
		That's everything in {weekday}'s edition.
	</h2>
	<p class="mx-auto mt-3 max-w-xl text-lg text-(--muted)">
		Nothing else will be added to this edition.
	</p>
	<div class="mt-6 flex flex-wrap items-center justify-center gap-3 print:hidden">
		<!-- A plain form, so it works without JavaScript. -->
		<form method="post" action={finishAction}>
			<button
				type="submit"
				class="bg-(--ink) px-5 py-2.5 text-sm font-semibold text-(--paper) hover:opacity-90"
			>
				Finish issue
			</button>
		</form>
		{#if canPrint}
			<button
				type="button"
				onclick={() => window.print()}
				class="border border-(--rule-strong) px-5 py-2.5 text-sm font-semibold hover:bg-(--ink) hover:text-(--paper)"
			>
				Print this edition
			</button>
		{/if}
	</div>
</section>
