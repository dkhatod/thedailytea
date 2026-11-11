<script lang="ts">
	/**
	 * A block's look, width and size, behind one disclosure (ADR-0076; Q49, Q54).
	 *
	 * These three are the composer's unless a person chooses them, so the panel
	 * must not ask for them as though the page could not decide. The resting
	 * option of each is *derived*: no value, and the paper's own answer printed
	 * beside it. Picking one stores it exactly as before; returning to "no
	 * choice" deletes the key, so a saved paper never freezes today's default.
	 *
	 * The radios carry the form field names, so the disclosure works without
	 * JavaScript too: the body is hidden with `hidden` and shown again by CSS
	 * when `html` has no `data-js`.
	 */
	import { DERIVED, HEIGHT_CHOICES, WIDTH_CHOICES, type Block } from '../paper/layout';
	import LookPicker from './LookPicker.svelte';
	import SpanPicker from './SpanPicker.svelte';
	import {
		chooseGeometry,
		choseAnything,
		derivedLabel,
		derivedSentence,
		fieldValue,
		hasStoredValue,
		isSized,
		overrideNote,
		type GeometryField
	} from './blockGeometry';

	interface Props {
		block: Block;
		/** The form field prefix, e.g. `sections.0.blocks.1`. */
		prefix: string;
		/** What this block is called, so two blocks keep distinct accessible names. */
		label: string;
		/** Whether the disclosure is open. The outline owns it, as it owns the block. */
		open: boolean;
		ontoggle: () => void;
	}

	let { block, prefix, label, open, ontoggle }: Props = $props();

	const bodyId = $derived(`${prefix.replaceAll('.', '-')}-geometry`);
	const sized = $derived(isSized(block));
	const overruled = $derived(overrideNote(block));
	// What the surface says: the server's answer to "did a person choose?" (Q73).
	const chose = $derived(choseAnything(block));

	function choose(field: GeometryField, value: string): void {
		chooseGeometry(block, field, value);
	}
</script>

<div class="geometry">
	<button
		type="button"
		class="toggle"
		data-testid="block-geometry"
		aria-expanded={open}
		aria-controls={bodyId}
		onclick={ontoggle}
	>
		<span>Look, width and size</span>
		<span class="state" data-testid="block-geometry-state">{chose ? 'chosen' : 'the paper decides'}</span>
		<svg class="chevron" aria-hidden="true" viewBox="0 0 16 16"><path d="m4 6 4 4 4-4" /></svg>
	</button>
	<div class="body" id={bodyId} data-testid="block-geometry-body" hidden={!open}>
		<p class="hint">
			The paper decides these unless you do. Leave one alone and nothing is saved for it.
		</p>

		<div class="field">
			<span class="k">Look</span>
			{#if overruled}
				<!-- The choice and the page, in one sentence: a tile chosen for a lead prints as
				     a story, and the panel may not show the choice alone (Q70). -->
				<p class="now overrule" data-testid="look-override">{overruled}</p>
			{/if}
			<p class="now" data-testid="look-now">{derivedSentence(block, 'look')}</p>
			<label class="derive">
				<input
					type="radio"
					name="{prefix}.look"
					value={DERIVED}
					checked={!hasStoredValue(block, 'look')}
					data-derived="true"
					data-decided-by={block.resolved?.decided_by?.code}
					onchange={() => choose('look', DERIVED)}
				/>
				<span data-testid="look-default">{derivedLabel(block, 'look')}</span>
			</label>
			<LookPicker
				name="{prefix}.look"
				value={fieldValue(block, 'look')}
				{label}
				onchange={(look) => choose('look', look)}
			/>
		</div>

		<div class="field">
			<span class="k">Width</span>
			<p class="now" data-testid="width-now">{derivedSentence(block, 'width')}</p>
			<label class="derive">
				<input
					type="radio"
					name="{prefix}.width"
					value={DERIVED}
					checked={!hasStoredValue(block, 'width')}
					data-derived="true"
					onchange={() => choose('width', DERIVED)}
				/>
				<span data-testid="width-default">{derivedLabel(block, 'width')}</span>
			</label>
			<SpanPicker
				name="{prefix}.width"
				value={fieldValue(block, 'width')}
				{label}
				axis="width"
				choices={WIDTH_CHOICES}
				onchange={(width) => choose('width', width)}
			/>
		</div>

		{#if sized}
			<div class="field">
				<span class="k">Size</span>
				<p class="now" data-testid="height-now">{derivedSentence(block, 'height')}</p>
				<label class="derive">
					<input
						type="radio"
						name="{prefix}.height"
						value={DERIVED}
						checked={!hasStoredValue(block, 'height')}
						data-derived="true"
						onchange={() => choose('height', DERIVED)}
					/>
					<span data-testid="height-default">{derivedLabel(block, 'height')}</span>
				</label>
				<SpanPicker
					name="{prefix}.height"
					value={fieldValue(block, 'height')}
					{label}
					axis="height"
					choices={HEIGHT_CHOICES}
					onchange={(height) => choose('height', height)}
				/>
			</div>
		{/if}
	</div>
</div>

<style>
	.geometry {
		border-top: 1px dotted var(--pp-rule-3);
	}
	.toggle {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		width: 100%;
		padding: 0.6rem 0;
		border: 0;
		background: none;
		cursor: pointer;
		text-align: left;
		font-family: var(--font-ui);
		font-size: 0.7rem;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--pp-ink-2);
	}
	.toggle:hover {
		color: var(--pp-ink);
	}
	.toggle:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 1px;
	}
	/* What the disclosure holds, in one word: the reader's choice or the page's. */
	.state {
		margin-left: auto;
		font-family: var(--font-body);
		font-style: italic;
		font-size: 0.78rem;
		font-weight: 400;
		letter-spacing: 0;
		text-transform: none;
		color: var(--pp-ink-3);
	}
	.chevron {
		flex: none;
		width: 14px;
		height: 14px;
		fill: none;
		stroke: currentColor;
		stroke-width: 1.5;
		transition: transform 0.18s ease;
	}
	.toggle[aria-expanded='true'] .chevron {
		transform: rotate(180deg);
	}
	.body {
		padding-bottom: 0.4rem;
	}
	.body[hidden] {
		display: none;
	}
	/* Without JavaScript the disclosure stands open, like the block bodies: a
	   control nothing can open is a control the reader cannot reach. */
	:global(html:not([data-js])) .body[hidden] {
		display: block;
	}
	.hint {
		margin: 0 0 0.35rem;
		color: var(--pp-ink-3);
		font-size: 0.78rem;
		line-height: 1.4;
	}
	.field {
		padding: 0.55rem 0 0.6rem;
		border-top: 1px solid var(--pp-rule-3);
	}
	.field > .k {
		display: block;
		margin-bottom: 0.15rem;
	}
	.now {
		margin: 0 0 0.45rem;
		font-family: var(--font-body);
		font-style: italic;
		font-size: 0.82rem;
		line-height: 1.35;
		color: var(--pp-ink-3);
	}
	/* The one line that states a difference between what the reader chose and
	   what prints: darker, so it reads as a fact and not as a hint. */
	.overrule {
		color: var(--pp-ink-2);
	}
	/* The resting option: silence, named as what the paper will print. */
	.derive {
		display: flex;
		align-items: baseline;
		gap: 0.45rem;
		padding: 0.2rem 0 0.45rem;
		cursor: pointer;
		font-family: var(--font-ui);
		font-size: 0.74rem;
		line-height: 1.4;
		color: var(--pp-ink-2);
	}
	.derive input {
		flex: none;
		margin: 0;
		accent-color: var(--pp-mark);
	}
	.derive:has(input:checked) {
		color: var(--pp-ink);
	}
	.derive:has(input:focus-visible) {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	@media (prefers-reduced-motion: reduce) {
		.chevron {
			transition: none;
		}
	}
</style>
