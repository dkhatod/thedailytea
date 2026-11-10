<script lang="ts">
	/**
	 * The tools that float over a selected passage: the four inks, and the way to
	 * turn the selection into a comment.
	 *
	 * The reader measured the selection and places this; the menu knows only
	 * where it sits and which colour was pressed.
	 */
	import type { MarkColour } from './marks';

	interface Props {
		/** Where the selection was measured, in window coordinates. */
		x: number;
		y: number;
		onHighlight: (colour: MarkColour) => void;
		onComment: () => void;
	}

	let { x, y, onHighlight, onComment }: Props = $props();

	/** The four colours the API keeps, in the reader's own inks. */
	const markColours = [
		{ value: 'amber', label: 'Amber' },
		{ value: 'sage', label: 'Sage' },
		{ value: 'sky', label: 'Sky' },
		{ value: 'rose', label: 'Rose' }
	] as const;
</script>

	<div class="selection-menu" style="left: {x}px; top: {y}px" role="toolbar" aria-label="Selected passage">
		{#each markColours as colour (colour.value)}
			<button
				type="button"
				class="ink"
				aria-label="Highlight {colour.label}"
				title="Highlight {colour.label}"
				data-colour={colour.value}
				onpointerdown={(event) => event.preventDefault()}
				onclick={() => onHighlight(colour.value)}
			><span aria-hidden="true"></span></button>
		{/each}
		<span class="hair" aria-hidden="true"></span>
		<button
			type="button"
			class="comment-control"
			aria-label="Add comment"
			title="Add comment"
			onpointerdown={(event) => event.preventDefault()}
			onclick={onComment}
		>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z" /></svg>
		</button>
	</div>

<style>
	.selection-menu {
		position: fixed;
		z-index: 9;
		display: flex;
		gap: 4px;
		padding: 5px;
		border-radius: 10px;
		border: 1px solid var(--r-line);
		background: var(--r-note);
		box-shadow:
			0 14px 36px rgb(20 15 10 / 0.26),
			0 2px 6px rgb(20 15 10 / 0.12);
		transform: translate(-50%, -100%);
		font-family: system-ui, -apple-system, sans-serif;
	}
	.selection-menu button {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--r-fg);
		font: 500 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.selection-menu button:hover {
		background: var(--r-soft);
	}
	/* The ink itself is the control: a reader picks a colour, not a word. */
	.selection-menu .ink {
		width: 28px;
		padding: 0;
		justify-content: center;
	}
	.selection-menu .ink > span {
		width: 15px;
		height: 15px;
		border-radius: 50%;
		border: 1px solid rgb(28 26 23 / 0.22);
	}
	.ink[data-colour='amber'] > span { background: #f2e0a4; }
	.ink[data-colour='sage'] > span { background: #cfe0bd; }
	.ink[data-colour='sky'] > span { background: #b8dcf2; }
	.ink[data-colour='rose'] > span { background: #f3bfc9; }
	.selection-menu .comment-control {
		width: 30px;
		padding: 0;
		justify-content: center;
	}
	.comment-control svg {
		width: 15px;
		height: 15px;
		fill: none;
		stroke: currentColor;
		stroke-width: 1.6;
		stroke-linejoin: round;
	}
	.selection-menu .hair {
		width: 1px;
		height: 18px;
		align-self: center;
		background: var(--r-line);
	}
</style>
