<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { markEditionViewed } from '#lib/paper/editionViews.js';
	import { curatedFailureLine, curatedFailureMessage, pageLimitMessage } from '#lib/paper/composeErrors.js';
	import Reader from '#lib/reader/Reader.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	afterNavigate(() => {
		markEditionViewed(data.slug, data.edition.number);
	});

	// Why the paper's newest compose did not print, in the reader's words (ADR-0089 §2), with
	// the structured reason beside it: a code the reader can quote beats a sentence alone.
	const failure = $derived(data.composeFailure ?? null);
	const failureText = $derived(
		failure
			? (curatedFailureMessage(failure.reason) ?? pageLimitMessage(failure.error))
			: null
	);
	const failureLine = $derived(curatedFailureLine(failure?.reason ?? null));
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>

{#if failureText}
	<aside class="compose-failure" role="status" aria-live="polite">
		<p class="compose-failure-headline">Today’s edition could not be printed</p>
		<p class="compose-failure-why">{failureText}</p>
		{#if failureLine}
			<p class="compose-failure-reason"><code>{failureLine}</code></p>
		{/if}
	</aside>
{/if}

<Reader {data} prefs={data.prefs ?? null} />

<style>
	/* A failing compose is a status line over the paper, not a screen of its own: the
	   reading continues under it, and the reason is one calm sentence plus its code. */
	.compose-failure {
		position: sticky;
		top: 0;
		z-index: 60;
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.25rem 0.75rem;
		padding: 0.6rem 1rem;
		border-bottom: 1px solid var(--rule, #d8d2c4);
		background: var(--paper, #fbf8f1);
		color: var(--ink, #1a1712);
		font-family: var(--font-label, ui-sans-serif, system-ui, sans-serif);
		font-size: 0.8125rem;
		line-height: 1.4;
	}
	.compose-failure-headline {
		font-weight: 700;
	}
	.compose-failure-why {
		color: var(--muted, #6a6252);
	}
	.compose-failure-reason code {
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
		font-size: 0.75rem;
		color: var(--muted, #6a6252);
	}
	@media print {
		.compose-failure {
			display: none;
		}
	}
</style>
