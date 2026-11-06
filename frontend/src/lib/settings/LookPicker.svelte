<script lang="ts">
	/**
	 * The look menu, drawn (ADR-0043 §Design; the study's `.looks`).
	 *
	 * Eight look names in a dropdown is a list to read and a word to guess. The
	 * same eight choices as small pages are a thing to see: the reader picks the
	 * shape they want instead of decoding a name. Each tile is a radio, so the
	 * form still posts the choice without JavaScript, and the hint is text under
	 * the menu rather than a `title` nobody can hover on a phone.
	 */
	import { LOOK_CHOICES } from '../paper/layout';

	interface Props {
		/** The field name the form posts, e.g. `sections.0.blocks.0.look`. */
		name: string;
		value: string;
		/** What this menu shapes ("Lead story"), so a page with two blocks keeps
		   two distinct accessible names. */
		label: string;
		onchange: (value: string) => void;
	}

	let { name, value, label, onchange }: Props = $props();

	const chosen = $derived(LOOK_CHOICES.find((choice) => choice.value === value) ?? LOOK_CHOICES[0]);
</script>

<fieldset class="looks">
	<legend class="sr-only">{label} look</legend>
	{#each LOOK_CHOICES as choice (choice.value)}
		<label class="look">
			<input
				type="radio"
				{name}
				value={choice.value}
				checked={value === choice.value}
				onchange={() => onchange(choice.value)}
				aria-label="{label}: {choice.label}"
				aria-describedby="{name}-hint-{choice.value}"
			/>
			<span class="mini" data-look={choice.value} aria-hidden="true">
				<i></i><i></i><i></i><i></i>
			</span>
			<span class="lookname">{choice.label}</span>
		</label>
	{/each}
	<!-- The hints sit outside the tiles, so a tile's name stays its label and the
	     sentence is a description a screen reader offers after it. -->
	<div class="sr-only">
		{#each LOOK_CHOICES as choice (choice.value)}
			<span id="{name}-hint-{choice.value}">{choice.hint}</span>
		{/each}
	</div>
	<p class="caption" data-testid="look-hint">{chosen.hint}</p>
</fieldset>

<style>
	/* Tiles share their rules, as the study's do: one grid, no gaps, so eight
	   choices read as one object rather than eight buttons. */
	.looks {
		display: grid;
		/* A fieldset's default min-inline-size is its widest child, which let the
		   grid push past the panel's rule; the grid owns the width instead. */
		min-inline-size: 0;
		width: 100%;
		grid-template-columns: repeat(auto-fill, minmax(88px, 1fr));
		margin: 0;
		padding: 0;
		border-top: 1px solid var(--pp-rule-2);
		border-left: 1px solid var(--pp-rule-2);
	}
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
	.look {
		position: relative;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		min-height: 68px;
		padding: 0.4rem 0.4rem 0.5rem;
		border-right: 1px solid var(--pp-rule-2);
		border-bottom: 1px solid var(--pp-rule-2);
		color: var(--pp-ink-2);
		cursor: pointer;
	}
	.look:hover {
		background: var(--pp-wash);
	}
	.look:has(input:checked) {
		background: var(--pp-wash);
		box-shadow: inset 0 -2px var(--pp-mark);
		color: var(--pp-mark);
	}
	.look:has(input:focus-visible) {
		outline: 2px solid var(--pp-mark);
		outline-offset: -2px;
	}
	/* The radio covers its tile: the whole tile is the target, so a tap or a
	   click anywhere on it chooses the look, and the drawn bars never sit
	   between the pointer and the control. */
	.look input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}
	/* The chosen look's sentence: the same words the tile carried as a `title`,
	   now readable on touch, on the keyboard and by everyone else. */
	.caption {
		grid-column: 1 / -1;
		margin: 0;
		border-right: 1px solid var(--pp-rule-2);
		padding: 0.4rem 0.45rem 0;
		font-family: var(--font-ui);
		font-size: 0.75rem;
		line-height: 1.35;
		color: var(--pp-ink-3);
	}
	.lookname {
		margin-top: auto;
		font-family: var(--font-ui);
		font-size: 0.65rem;
		font-weight: 600;
		letter-spacing: 0.07em;
		text-transform: uppercase;
		line-height: 1.25;
	}
	/* A mini page: ruled bars, at the width the look prints them. */
	.mini {
		display: flex;
		flex-direction: column;
		gap: 3px;
		height: 26px;
		overflow: hidden;
	}
	.mini i {
		display: block;
		height: 3px;
		border-radius: 1px;
		background: currentColor;
		opacity: 0.7;
	}
	/* Automatic: an even run of text. */
	.mini[data-look='auto'] i:nth-child(1) {
		width: 100%;
	}
	.mini[data-look='auto'] i:nth-child(2) {
		width: 76%;
	}
	.mini[data-look='auto'] i:nth-child(3) {
		width: 92%;
	}
	.mini[data-look='auto'] i:nth-child(4) {
		width: 58%;
	}
	/* Story: a headline, then running text. */
	.mini[data-look='story'] i:nth-child(1) {
		height: 8px;
		opacity: 0.85;
	}
	.mini[data-look='story'] i:nth-child(2) {
		width: 100%;
	}
	.mini[data-look='story'] i:nth-child(3) {
		width: 88%;
	}
	.mini[data-look='story'] i:nth-child(4) {
		width: 64%;
	}
	/* Brief: two short columns under one heading. */
	.mini[data-look='brief'] {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 4px 7px;
		align-content: start;
	}
	.mini[data-look='brief'] i:nth-child(odd) {
		width: 100%;
	}
	.mini[data-look='brief'] i:nth-child(even) {
		width: 70%;
	}
	/* Headlines: one line each, like an index. */
	.mini[data-look='line'] i {
		width: 100%;
	}
	.mini[data-look='line'] i:nth-child(even) {
		width: 72%;
	}
	/* List with pictures: a square beside each line. */
	.mini[data-look='row'] i {
		position: relative;
		margin-left: 10px;
		width: auto;
	}
	.mini[data-look='row'] i::before {
		content: '';
		position: absolute;
		left: -10px;
		top: -2px;
		width: 7px;
		height: 7px;
		border-radius: 1px;
		background: currentColor;
		opacity: 0.55;
	}
	/* Covers: a grid of pictures. */
	.mini[data-look='tile'] {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 3px;
	}
	.mini[data-look='tile'] i {
		height: 100%;
	}
	/* Covers is a row of three: a fourth block would read as a second row. */
	.mini[data-look='tile'] i:nth-child(4) {
		display: none;
	}
	/* Calendar: a date header, then grouped entries. */
	.mini[data-look='agenda'] i:nth-child(1) {
		width: 42%;
		opacity: 0.85;
	}
	.mini[data-look='agenda'] i:nth-child(2) {
		margin-top: 3px;
		width: 100%;
	}
	.mini[data-look='agenda'] i:nth-child(3) {
		width: 100%;
	}
	.mini[data-look='agenda'] i:nth-child(4) {
		margin-top: 3px;
		width: 60%;
		opacity: 0.85;
	}
	/* Contents: a headline with the page it runs on. */
	.mini[data-look='contents'] i {
		position: relative;
		width: auto;
		margin-right: 10px;
	}
	.mini[data-look='contents'] i::after {
		content: '';
		position: absolute;
		right: -8px;
		top: -2px;
		width: 5px;
		height: 5px;
		border: 1px solid currentColor;
		opacity: 0.8;
	}
</style>
