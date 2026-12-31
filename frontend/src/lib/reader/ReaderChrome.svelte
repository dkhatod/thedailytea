<script lang="ts">
	/**
	 * The reader's chrome: what just happened (the edge hint and the flash),
	 * how to move (the help line), and the print edition, which is a separate
	 * output rather than a style of the screen.
	 *
	 * All of it is inert decoration over the paper. None of it holds state: the
	 * reader decides what shows, so a chrome change can never move the camera.
	 */

	import CreditLine from '../layout/CreditLine.svelte';
	import type { Credit } from '../layout/credits';
	import EditionStamp from '../layout/EditionStamp.svelte';
	import type { EditionStampHeader, EditionStampView } from '../layout/editionStamp';

	interface Props {
		edgeHint: string | null;
		edgeSide: 'left' | 'right';
		flash: string | null;
		help: string;
		credits?: readonly Credit[];
		stamp?: EditionStampView | null;
		header?: EditionStampHeader | null;
		replayHref?: string | null;
	}

	let {
		edgeHint,
		edgeSide,
		flash,
		help,
		credits = [],
		stamp = null,
		header = null,
		replayHref = null
	}: Props = $props();
</script>

{#if edgeHint}
	<p class="edge-hint" data-side={edgeSide} role="status">{edgeHint}</p>
{/if}

{#if flash}
	<p class="flash" role="status">{flash}</p>
{/if}

<p class="help" aria-hidden="true">{help}</p>

{#if credits.length > 0}
	<footer class="reader-credit"><CreditLine {credits} compact /></footer>
{/if}

{#if stamp}
	<details class="stamp-disclosure">
		<summary>Edition check</summary>
		<div class="stamp-panel">
			<EditionStamp {stamp} {header} compact />
			{#if replayHref}
				<p class="replay-lab-link"><a href={replayHref}>Replay lab</a></p>
			{/if}
		</div>
	</details>
{/if}

<style>
	.edge-hint {
		position: fixed;
		top: 50%;
		z-index: 44;
		max-width: 190px;
		padding: 9px 13px;
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 10px;
		background: rgb(24 21 17 / 0.92);
		color: #f2e8d4;
		font-size: 11px;
		line-height: 1.45;
		pointer-events: none;
		transform: translateY(-50%);
		backdrop-filter: blur(14px);
	}
	.edge-hint[data-side='right'] {
		right: 16px;
	}
	.edge-hint[data-side='left'] {
		left: 16px;
		text-align: right;
	}
	.flash {
		position: fixed;
		right: 14px;
		bottom: 14px;
		z-index: 44;
		margin: 0;
		padding: 8px 11px;
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 9px;
		background: rgb(24 21 17 / 0.92);
		color: #f2e8d4;
		font-size: 11px;
		pointer-events: none;
	}
	/* Fixed, not absolute: the help line sits beside the paper, not in it. */
	.reader-credit {
		position: fixed;
		left: 12px;
		bottom: 8px;
		z-index: 44;
		max-width: min(42vw, 420px);
		color: rgb(244 236 217 / 0.72);
		font-size: 10px;
	}
	.reader-credit :global(.credit-line) {
		margin: 0;
		color: inherit;
	}
	.help {
		position: fixed;
		left: 50%;
		bottom: 8px;
		z-index: 43;
		max-width: min(560px, calc(100vw - 32px));
		margin: 0;
		transform: translateX(-50%);
		color: rgb(244 236 217 / 0.42);
		font-size: 10px;
		letter-spacing: 0.06em;
		text-align: center;
		/* Decoration: a tap here belongs to the paper underneath it. */
		pointer-events: none;
	}
	@media (max-width: 700px) {
		.help {
			display: none;
		}
	}
	.stamp-disclosure {
		position: fixed;
		left: 12px;
		bottom: 28px;
		z-index: 44;
		max-width: min(46vw, 420px);
		color: rgb(244 236 217 / 0.72);
		font-size: 10px;
	}
	.stamp-disclosure summary {
		cursor: pointer;
		list-style: none;
		padding: 2px 4px;
		letter-spacing: 0.06em;
	}
	.stamp-disclosure summary::-webkit-details-marker {
		display: none;
	}
	.stamp-disclosure summary::before {
		content: '▸ ';
	}
	.stamp-disclosure[open] summary::before {
		content: '▾ ';
	}
	.stamp-disclosure summary:focus-visible {
		outline: 2px solid #cfc5ac;
		outline-offset: 2px;
	}
	.stamp-panel {
		margin-top: 4px;
		padding: 8px 10px;
		max-height: 60vh;
		overflow-y: auto;
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 8px;
		background: rgb(24 21 17 / 0.94);
		color: #f2e8d4;
		backdrop-filter: blur(14px);
	}
	.replay-lab-link {
		margin: 6px 0 0;
		font-size: 11px;
	}
	.replay-lab-link a {
		color: #e9e2d2;
		text-decoration: underline;
	}
	.replay-lab-link a:focus-visible {
		outline: 2px solid #cfc5ac;
		outline-offset: 2px;
	}
	.stamp-panel :global(.edition-stamp) {
		--ink: #f2e8d4;
		--ink-soft: #d8cdb8;
		--muted: #a89c85;
		--rule: rgb(255 255 255 / 0.18);
		--rule-strong: rgb(255 255 255 / 0.28);
		--accent: #e9e2d2;
		margin: 0;
		padding: 0;
		border: 0;
		color: inherit;
	}
	@media (max-width: 700px) {
		.stamp-disclosure {
			max-width: calc(100vw - 24px);
		}
	}
	@media (max-width: 700px), (pointer: coarse) {
		.stamp-disclosure summary {
			display: inline-flex;
			align-items: center;
			min-height: 44px;
			min-width: 44px;
			padding: 0 8px;
		}
		.replay-lab-link a {
			display: inline-flex;
			align-items: center;
			min-height: 44px;
			min-width: 44px;
			padding: 0 4px;
		}
	}
	@media print {
		.flash,
		.edge-hint,
		.help,
		.reader-credit,
		.stamp-disclosure {
			display: none !important;
		}
	}
</style>
