<script lang="ts">
	/**
	 * The reader's chrome: where you are (the section rail), what just happened
	 * (the edge hint and the flash), how to move (the help line), and the print
	 * edition, which is a separate output rather than a style of the screen.
	 *
	 * All of it is inert decoration over the paper. None of it holds state: the
	 * reader decides what shows, so a chrome change can never move the camera.
	 */
	import type { EditionPageData } from '../layout/types';
	import EditionPage from '../layout/EditionPage.svelte';
	import { lettersOf } from './groups';

	interface Props {
		/** One letter per section present in this edition. */
		sections: string[];
		activeKeys: string[];
		/** Show the rail: a group is open, so a letter has somewhere to go. */
		railVisible: boolean;
		edgeHint: string | null;
		edgeSide: 'left' | 'right';
		flash: string | null;
		help: string;
		data: EditionPageData;
		onLetter: (letter: string) => void;
	}

	let { sections, activeKeys, railVisible, edgeHint, edgeSide, flash, help, data, onLetter }: Props =
		$props();

	const pressed = $derived(new Set(lettersOf(activeKeys)));
</script>

{#if railVisible}
	<div class="section-rail" aria-label="Sections">
		{#each sections as letter (letter)}
			<button type="button" aria-pressed={pressed.has(letter)} onclick={() => onLetter(letter)}>
				{letter}
			</button>
		{/each}
	</div>
{/if}

{#if edgeHint}
	<p class="edge-hint" data-side={edgeSide} role="status">{edgeHint}</p>
{/if}

{#if flash}
	<p class="flash" role="status">{flash}</p>
{/if}

<p class="help" aria-hidden="true">{help}</p>

<!-- Print is a separate output: white stock, black ink, semantic order. -->
<div class="print-edition" aria-hidden="true">
	<EditionPage {...data} />
</div>

<style>
	.section-rail {
		position: fixed;
		top: 50%;
		left: 0;
		z-index: 44;
		display: flex;
		flex-direction: column;
		gap: 4px;
		transform: translateY(-50%);
		padding-left: 4px;
	}
	.section-rail button {
		width: 24px;
		padding: 9px 0;
		border: 1px solid rgb(244 236 217 / 0.16);
		border-left: 0;
		border-radius: 0 7px 7px 0;
		background: rgb(28 25 21 / 0.5);
		color: rgb(244 236 217 / 0.55);
		font: 650 9.5px/1 system-ui, -apple-system, sans-serif;
		letter-spacing: 0.14em;
		cursor: pointer;
		backdrop-filter: blur(10px);
		transition:
			background 150ms ease,
			color 150ms ease;
	}
	.section-rail button:hover {
		color: #fff8e9;
		background: rgb(244 236 217 / 0.12);
	}
	.section-rail button[aria-pressed='true'] {
		background: #efe4cf;
		color: #241f18;
		border-color: transparent;
	}
	.section-rail button:focus-visible {
		outline: 2px solid #e3b978;
		outline-offset: 1px;
	}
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
		.section-rail,
		.help {
			display: none;
		}
	}
	@media print {
		.section-rail,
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
