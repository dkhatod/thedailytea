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
				{#if letter}
					<span class="page" aria-hidden="true">{letter}</span>
				{:else}
					<span class="ordinal" aria-hidden="true">{index + 1}</span>
				{/if}
				<button
					type="button"
					class="open"
					aria-expanded={open}
					aria-controls="section-{section.key}"
					onclick={() => onopen(open ? null : section.key)}
					data-testid="outline-open"
				>
					<span class="name-line">
						<span class="name">{section.title}</span>
						<span class="count" data-testid="outline-count">
							{#if drawn !== null}
								{drawn} {drawn === 1 ? 'item' : 'items'} drawn
							{:else if section.blocks?.length}
								{section.blocks.length}
								{section.blocks.length === 1 ? 'block' : 'blocks'}
							{/if}
						</span>
					</span>
					<span class="sentence" data-testid="section-summary">{sentence(section, index)}</span>
				</button>
			</div>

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

			<div class="editor" id="section-{section.key}" hidden={!open}>
				{@render editor(section, index)}
			</div>
		</li>
	{/each}
</ol>

<style>
	.outline {
		list-style: none;
		margin: 0;
		padding: 0;
		border-top: 1px solid var(--pp-edge-2);
	}
	.row {
		border-bottom: 1px solid var(--pp-edge-2);
	}
	.row-head {
		display: flex;
		align-items: baseline;
		gap: 0.6rem;
		padding: 0.6rem 0 0.3rem;
	}
	.ordinal {
		font-family: var(--font-ui);
		font-size: 0.7rem;
		letter-spacing: 0.14em;
		color: var(--pp-ink-3);
		min-width: 1.2rem;
	}
	/* The page a section opens on, in the study's accent. */
	.page {
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.14em;
		color: var(--pp-coffee);
		min-width: 1.5rem;
	}
	.open {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		text-align: left;
		background: none;
		border: 0;
		padding: 0;
		color: inherit;
		cursor: pointer;
	}
	/* A focus mark in the paper's language: a rule in the margin, not a box. */
	.open:focus-visible {
		outline: none;
		box-shadow: inset 2px 0 0 var(--pp-coffee);
		padding-left: 0.5rem;
		margin-left: -0.5rem;
	}
	.open:focus-visible .name {
		text-decoration: underline;
		text-decoration-thickness: 2px;
		text-underline-offset: 4px;
	}
	.name-line {
		display: flex;
		align-items: baseline;
		gap: 0.6rem;
		flex-wrap: wrap;
	}
	.name {
		font-family: var(--font-headline);
		font-size: 1.05rem;
		font-weight: 600;
	}
	.sentence {
		font-size: 0.82rem;
		line-height: 1.35;
		color: var(--pp-ink-2);
	}
	.count {
		font-family: var(--font-ui);
		font-size: 0.6rem;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
		white-space: nowrap;
	}
	.tools {
		display: flex;
		gap: 0.25rem;
		padding-bottom: 0.5rem;
		/* Aligned under the name, clear of the ordinal. */
		padding-left: 1.8rem;
	}
	.tools button {
		font-family: var(--font-ui);
		font-size: 0.68rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		border: 1px solid var(--pp-edge-2);
		background: none;
		color: var(--pp-ink-2);
		padding: 0.15rem 0.45rem;
		min-height: 24px;
		cursor: pointer;
	}
	.tools button:disabled {
		opacity: 0.35;
		cursor: default;
	}
	.tools button:focus-visible {
		outline: 2px solid var(--pp-coffee);
		outline-offset: 2px;
	}
	/* The controls are indented to the section's name, and they stop short of the
	   card's rule: a segmented group pinned to the edge reads as clipped. */
	.editor {
		padding: 0.25rem 1rem 1rem 1.8rem;
	}
	.editor[hidden] {
		display: none;
	}
</style>
