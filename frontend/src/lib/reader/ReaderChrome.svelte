<script lang="ts">
	/**
	 * The reader's chrome: what just happened (the edge hint and the flash),
	 * how to move (the help line), and the print edition, which is a separate
	 * output rather than a style of the screen.
	 *
	 * All of it is inert decoration over the paper. None of it holds state: the
	 * reader decides what shows, so a chrome change can never move the camera.
	 */
	import type { EditionPageData } from '../layout/types';
	import EditionPage from '../layout/EditionPage.svelte';
	import QuietNotice from '../layout/QuietNotice.svelte';

	interface Props {
		edgeHint: string | null;
		edgeSide: 'left' | 'right';
		flash: string | null;
		help: string;
		data: EditionPageData;
	}

	let { edgeHint, edgeSide, flash, help, data }: Props = $props();
</script>

{#if edgeHint}
	<p class="edge-hint" data-side={edgeSide} role="status">{edgeHint}</p>
{/if}

{#if flash}
	<p class="flash" role="status">{flash}</p>
{/if}

{#if data.edition.quietSections?.length}
	<div class="quiet" role="status">
		<QuietNotice quiet={data.edition.quietSections} />
	</div>
{/if}

<p class="help" aria-hidden="true">{help}</p>

<!-- Print is a separate output: white stock, black ink, semantic order. -->
<div class="print-edition" aria-hidden="true">
	<EditionPage {...data} />
</div>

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
	/* Where the paper had nothing: a note beside it, never on it. */
	.quiet {
		position: fixed;
		top: 76px;
		left: 50%;
		z-index: 44;
		width: min(420px, calc(100vw - 32px));
		padding: 10px 14px;
		transform: translateX(-50%);
		border: 1px solid rgb(255 255 255 / 0.12);
		border-radius: 10px;
		background: rgb(24 21 17 / 0.92);
		color: #f2e8d4;
		backdrop-filter: blur(14px);
		pointer-events: none;
	}
	/* Fixed, not absolute: the help line sits beside the paper, not in it. */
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
	.print-edition {
		display: none;
	}
	@media (max-width: 700px) {
		.help {
			display: none;
		}
	}
	@media print {
		.quiet,
		.flash,
		.edge-hint,
		.help {
			display: none !important;
		}
		.print-edition {
			display: block;
		}
	}
</style>
