<script lang="ts">
	/**
	 * Why the paper's newest compose did not print, over the edition a reader opened
	 * (ADR-0089 §2).
	 *
	 * A failed compose leaves the paper with an older edition, so the reason lives on the
	 * job rather than on the edition: one calm sentence in the reader's words, and the
	 * structured reason beside it so a reader can quote `composer/curated-failed · stage
	 * compose · error flow` instead of describing it. The server sends no sentence of its
	 * own (AGENTS.md, structured reasons), so the words are `composeErrors`'.
	 */
	import { curatedFailureLine, curatedFailureMessage, pageLimitMessage } from '../paper/composeErrors';
	import type { ComposeFailure } from '../server/composeFailure';

	interface Props {
		failure: ComposeFailure | null;
	}

	let { failure }: Props = $props();

	const said = $derived(
		failure ? (curatedFailureMessage(failure.reason) ?? pageLimitMessage(failure.error)) : null
	);
	const line = $derived(curatedFailureLine(failure?.reason ?? null));
</script>

{#if said}
	<aside class="compose-failure" role="status" aria-live="polite">
		<p class="compose-failure-headline">Today’s edition could not be printed</p>
		<p class="compose-failure-why">{said}</p>
		{#if line}
			<p class="compose-failure-reason"><code>{line}</code></p>
		{/if}
	</aside>
{/if}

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
