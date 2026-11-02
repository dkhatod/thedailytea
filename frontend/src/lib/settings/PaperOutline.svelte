<script lang="ts">
	/**
	 * The paper's sections as an outline (ADR-0043; TASK-DK0104).
	 *
	 * The review's third finding was a column of ~200 equal-weight fields with no
	 * map. This is the map: one row per section, in print order, with the sentence
	 * that says what it will print. A row opens its controls; the page inside is
	 * the caller's, so this component owns order, naming and disclosure only.
	 */
	import type { Snippet } from 'svelte';
	import type { Section } from '../paper/layout';

	interface Props {
		sections: Section[];
		/** The section whose controls are open, or null when all are collapsed. */
		openKey: string | null;
		/** One sentence about what this section will print. */
		sentence: (section: Section, index: number) => string;
		/** How many items the preview drew for this section, when it drew any. */
		printed?: (section: Section) => number | null;
		/**
		 * The page this section opens on ("A1"), when the preview knows it. The
		 * study's row wears the page letter, because that is what a reader looks
		 * for when the paper says "continued on B1".
		 */
		startsOn?: (section: Section) => string | null;
		/** The controls for an open section. */
		editor: Snippet<[Section, number]>;
		onopen: (key: string | null) => void;
		onmove: (index: number, to: number) => void;
		onremove: (index: number) => void;
	}

	let {
		sections,
		openKey,
		sentence,
		printed,
		startsOn,
		editor,
		onopen,
		onmove,
		onremove
	}: Props = $props();
</script>

<ol class="outline" data-testid="outline">
	{#each sections as section, index (section.key)}
		{@const open = openKey === section.key}
		{@const drawn = printed?.(section) ?? null}
		{@const letter = startsOn?.(section) ?? null}
		<li class="row" data-testid="section-card" data-open={open} aria-current={open ? 'true' : undefined}>
			<div class="row-head">
				<button
					type="button"
					class="open"
					aria-expanded={open}
					aria-controls="section-{section.key}"
					onclick={() => onopen(open ? null : section.key)}
					data-testid="outline-open"
				>
					<span class="chev" aria-hidden="true"></span>
					{#if letter}
						<span class="page" aria-hidden="true">{letter}</span>
					{:else}
						<span class="ordinal" aria-hidden="true">{index + 1}</span>
					{/if}
					<span class="name">{section.title}</span>
					<span class="count" data-testid="outline-count">
						{#if drawn !== null}
							{drawn} {drawn === 1 ? 'item' : 'items'} drawn
						{:else if section.blocks?.length}
							{section.blocks.length}
							{section.blocks.length === 1 ? 'block' : 'blocks'}
						{/if}
					</span>
				</button>

				<div class="tools">
					<button
						type="button"
						disabled={index === 0}
						onclick={() => onmove(index, index - 1)}
						aria-label="Move {section.title} up">↑</button
					>
					<button
						type="button"
						disabled={index === sections.length - 1}
						onclick={() => onmove(index, index + 1)}
						aria-label="Move {section.title} down">↓</button
					>
					<button
						type="button"
						disabled={sections.length === 1}
						onclick={() => onremove(index)}
						aria-label="Remove {section.title}">Remove</button
					>
				</div>
			</div>

			<p class="sentence" data-testid="section-summary">{sentence(section, index)}</p>

			<!-- The fold is a grid row that grows from 0fr to 1fr: a height the
			     browser can interpolate without measuring, so a fast reader who
			     clicks three sections in a row never sees a jump. A closed section is
			     `visibility: hidden`, so it is out of the tab order and out of a
			     screen reader while it keeps its height at zero. -->
			<div class="editor" id="section-{section.key}" data-open={open}>
				<div class="editor-inner">
					{@render editor(section, index)}
				</div>
			</div>
		</li>
	{/each}
</ol>

<style>
	.outline {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	/* Sections are divided by the study's dotted leader, not a rule per row: a
	   stack of solid rules made the outline read as a form. */
	.row {
		border-top: 1px dotted var(--pp-rule-2);
	}
	.row:first-child {
		border-top: 0;
	}
	/* The open section wears the accent in the margin, so the reader can see
	   which row the controls below belong to without hunting. */
	.row[data-open='true'] {
		box-shadow: inset 2px 0 0 var(--pp-mark);
	}
	/* The open row keeps the wash, so the accent rail has a field to sit in
	   rather than floating beside the name. */
	.row[data-open='true'] > .row-head {
		background: var(--pp-wash);
	}
	.row-head {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		padding: 0.1rem 0.55rem 0.1rem 0.4rem;
		transition: background 120ms ease;
	}
	.row-head:hover {
		background: var(--pp-wash);
	}
	.open {
		flex: 1;
		display: flex;
		align-items: center;
		gap: 0.55rem;
		min-width: 0;
		min-height: 46px;
		padding: 0.3rem 0;
		text-align: left;
		background: none;
		border: 0;
		color: inherit;
		cursor: pointer;
	}
	/* A disclosure triangle, as the study draws it: a small mark that turns. */
	.chev {
		flex: none;
		width: 0.6rem;
		font-family: var(--font-ui);
		font-size: 0.6rem;
		line-height: 1;
		color: var(--pp-ink-3);
	}
	.chev::before {
		content: '';
		display: block;
		width: 0;
		height: 0;
		margin-left: 2px;
		border-top: 3.5px solid transparent;
		border-bottom: 3.5px solid transparent;
		border-left: 4.5px solid currentColor;
		transition: rotate 150ms ease;
	}
	.open[aria-expanded='true'] .chev::before {
		rotate: 90deg;
	}
	.ordinal {
		font-family: var(--font-ui);
		font-size: 0.68rem;
		letter-spacing: 0.14em;
		color: var(--pp-ink-3);
		min-width: 1.6rem;
	}
	/* The page a section opens on, in the paper's accent. */
	.page {
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.14em;
		color: var(--pp-mark);
		min-width: 1.6rem;
	}
	.name {
		flex: 1;
		min-width: 0;
		font-family: var(--font-display);
		font-size: 1.2rem;
		font-weight: 600;
		line-height: 1.2;
		letter-spacing: -0.012em;
		overflow-wrap: anywhere;
	}
	/* A focus mark in the paper's language: a rule in the margin, not a box. */
	.open:focus-visible {
		outline: none;
		box-shadow: inset 2px 0 0 var(--pp-mark);
		padding-left: 0.5rem;
		margin-left: -0.5rem;
	}
	.open:focus-visible .name {
		text-decoration: underline;
		text-decoration-thickness: 2px;
		text-underline-offset: 4px;
	}
	.count {
		font-family: var(--font-ui);
		font-size: 0.56rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		white-space: nowrap;
	}
	.sentence {
		margin: 0;
		padding: 0 0.9rem 0.5rem 2.75rem;
		font-size: 0.82rem;
		line-height: 1.4;
		color: var(--pp-ink-2);
	}
	.tools {
		display: flex;
		flex: none;
		gap: 2px;
		margin-left: 0.35rem;
	}
	/* The row's tools are quiet until the row is touched: a list of sections
	   should read as names, not as a column of buttons. They stay real buttons
	   for the keyboard, and they keep their accessible names. */
	.tools button {
		min-height: 24px;
		padding: 0 0.35rem;
		border: 1px solid transparent;
		border-radius: 3px;
		background: none;
		color: var(--pp-ink-3);
		font-family: var(--font-ui);
		font-size: 0.62rem;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		opacity: 0.55;
		transition:
			opacity 120ms ease,
			background 120ms ease,
			color 120ms ease;
		cursor: pointer;
	}
	.row-head:hover .tools button,
	.row-head:focus-within .tools button,
	.row[data-open='true'] .tools button {
		opacity: 1;
	}
	.tools button:hover:not(:disabled) {
		border-color: var(--pp-rule-2);
		color: var(--pp-mark);
		background: var(--pp-paper);
	}
	.tools button:disabled {
		opacity: 0.35;
		cursor: default;
	}
	.tools button:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: 2px;
	}
	/* The controls indent to the section's name and stop short of the panel's
	   rule: a segmented group pinned to the edge reads as clipped. */
	.editor {
		display: grid;
		grid-template-rows: 0fr;
		transition: grid-template-rows 220ms cubic-bezier(0.2, 0.7, 0.2, 1);
	}
	.editor[data-open='true'] {
		grid-template-rows: 1fr;
		border-top: 1px solid var(--pp-rule-2);
	}
	.editor-inner {
		min-height: 0;
		overflow: hidden;
		visibility: hidden;
		padding: 0 0.9rem 0 2.75rem;
		transition: visibility 0s linear 220ms;
	}
	.editor[data-open='true'] .editor-inner {
		visibility: visible;
		padding: 0.3rem 0.9rem 0.9rem 2.75rem;
		transition: visibility 0s;
	}
	/* Without JavaScript there is no toggle to press, so the form shows every
	   section's controls and a plain save still works. */
	:global(html:not([data-js])) .editor {
		grid-template-rows: 1fr;
	}
	:global(html:not([data-js])) .editor-inner {
		visibility: visible;
		transition: none;
		padding: 0.3rem 0.9rem 0.9rem 2.75rem;
	}
	@media (prefers-reduced-motion: reduce) {
		.editor {
			transition: none;
		}
	}
</style>
