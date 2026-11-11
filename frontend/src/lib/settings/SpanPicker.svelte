<script lang="ts">
	/**
	 * A width or size menu, drawn on the page grid (ADR-0043 §Design).
	 *
	 * "Narrow, Half, Wide, Full" is four words for one idea: how much of the page
	 * the block takes. A drawing says it at a glance and needs no glossary. Each
	 * tile is a radio, so the form still posts the choice without JavaScript, and
	 * the hint is text under the menu rather than a `title` nobody can hover on a
	 * phone.
	 */
	interface Choice {
		value: string;
		label: string;
		hint: string;
		/** Width: how many of the page's twelve columns it fills. */
		span?: number;
		/** Size: what share of the page's depth it fills. */
		share?: number;
	}

	interface Props {
		/** The field name the form posts, e.g. `sections.0.blocks.0.width`. */
		name: string;
		value: string;
		/** What this menu shapes ("Lead story"), so two blocks keep distinct
		   accessible names. */
		label: string;
		axis: 'width' | 'height';
		choices: Choice[];
		onchange: (value: string) => void;
	}

	let { name, value, label, axis, choices, onchange }: Props = $props();

	const chosen = $derived(choices.find((choice) => choice.value === value) ?? choices[0]);
	const columns = 12;
</script>

<fieldset class="spans">
	<legend class="sr-only">{label} {axis === 'width' ? 'width' : 'size'}</legend>
	{#each choices as choice (choice.value)}
		{@const on = choice.value === value}
		<label class="span">
			<input
				type="radio"
				{name}
				value={choice.value}
				checked={on}
				onchange={() => onchange(choice.value)}
				aria-describedby="{name}-hint-{choice.value}"
			/>
			<span class="mini" data-axis={axis} aria-hidden="true">
				<span class="page">
					<i
						data-on={(axis === 'width' ? (choice.span ?? 0) / columns : (choice.share ?? 0)) > 0}
						style="--share: {axis === 'width'
							? (choice.span ?? 0) / columns
							: (choice.share ?? 0)}"
					></i>
				</span>
			</span>
			<span class="span-name">{choice.label}</span>
		</label>
	{/each}
	<!-- The hints sit outside the tiles, so a tile's name stays its label and the
	     sentence is a description a screen reader offers after it. -->
	<div class="sr-only">
		{#each choices as choice (choice.value)}
			<span id="{name}-hint-{choice.value}">{choice.hint}</span>
		{/each}
	</div>
	<p class="caption" data-testid="span-hint">{chosen.hint}</p>
</fieldset>

<style>
	/* The same tiles as the look menu: one grid, no gaps, so five choices read
	   as one object rather than five buttons. */
	.spans {
		display: grid;
		min-inline-size: 0;
		width: 100%;
		grid-template-columns: repeat(auto-fill, minmax(78px, 1fr));
		gap: 0;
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
	.span {
		position: relative;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		min-height: 62px;
		padding: 0.4rem 0.4rem 0.45rem;
		border-right: 1px solid var(--pp-rule-2);
		border-bottom: 1px solid var(--pp-rule-2);
		color: var(--pp-ink-2);
		cursor: pointer;
	}
	.span:hover {
		background: var(--pp-wash);
	}
	.span:has(input:checked) {
		background: var(--pp-wash);
		box-shadow: inset 0 -2px var(--pp-mark);
		color: var(--pp-mark);
	}
	.span:has(input:focus-visible) {
		outline: 2px solid var(--pp-mark);
		outline-offset: -2px;
	}
	/* The radio covers its tile, so a tap anywhere chooses and the drawing never
	   sits between the pointer and the control. */
	.span input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}
	.span-name {
		margin-top: auto;
		font-family: var(--font-ui);
		font-size: 0.65rem;
		font-weight: 600;
		letter-spacing: 0.07em;
		text-transform: uppercase;
		line-height: 1.25;
	}
	/* A page, and how much of it the block takes: a band of ink across the page
	   for a width, down it for a size. Automatic inks nothing, because the
	   composer decides and no share would be true. */
	.mini {
		display: flex;
		height: 24px;
	}
	.page {
		position: relative;
		flex: 1;
		border: 1px solid color-mix(in oklab, currentColor 30%, transparent);
		border-radius: 1px;
	}
	.page i {
		position: absolute;
		left: 0;
		top: 0;
		background: currentColor;
		opacity: 1;
	}
	.mini[data-axis='width'] .page i {
		width: calc(var(--share) * 100%);
		bottom: 0;
	}
	.mini[data-axis='height'] .page i {
		width: 100%;
		height: calc(var(--share) * 100%);
	}
	.page i[data-on='false'] {
		display: none;
	}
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
</style>
