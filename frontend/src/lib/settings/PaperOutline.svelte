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
		/** The unenhanced form renders each section here. */
		inlineEditor?: boolean;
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
		inlineEditor = true,
		onopen,
		onmove,
		onremove
	}: Props = $props();
	let dragging = $state<number | null>(null);
	let announcement = $state('');
	function moveSection(from: number, to: number) {
		if (from === to || to < 0 || to >= sections.length) return;
		const title = sections[from].title;
		onmove(from, to);
		announcement = `${title} moved to position ${to + 1} of ${sections.length}.`;
	}
	function closeMenu(event: MouseEvent) {
		const details = (event.currentTarget as HTMLElement).closest('details');
		if (details) details.open = false;
	}
</script>

{#if openKey}
	<button type="button" class="back-to-sections" onclick={() => onopen(null)}>← All sections</button>
{/if}
<ol class="outline" data-testid="outline" class:editing={openKey !== null}>
	{#each sections as section, index (section.key)}
		{@const open = openKey === section.key}
		{@const drawn = printed?.(section) ?? null}
		{@const letter = startsOn?.(section) ?? null}
		<li class="row" data-testid="section-card" data-open={open} aria-current={open ? 'true' : undefined} ondragover={(event) => { if (dragging !== null) event.preventDefault(); }} ondrop={(event) => { if (dragging !== null) { event.preventDefault(); moveSection(dragging, index); dragging = null; } }}>
			<div class="row-head">
				<button
					type="button"
					class="open"
					draggable={!inlineEditor}
					ondragstart={(event) => { dragging = index; event.dataTransfer?.setData('text/plain', section.key); }}
					ondragend={() => { dragging = null; }}
					aria-expanded={open}
					aria-controls="section-{section.key}"
					onclick={() => onopen(section.key)}
					data-testid="outline-open"
				>
					<span class="chev" aria-hidden="true"></span>
					{#if letter}
						<span class="page" aria-hidden="true">{letter}</span>
					{:else}
						<span class="ordinal" aria-hidden="true">{index + 1}</span>
					{/if}
					<span class="name"><span data-testid="section-name">{section.title}</span><span class="compact-summary" aria-hidden="true">{section.pages === 'dynamic' ? 'As needed' : `Up to ${section.pages ?? 1} ${(section.pages ?? 1) === 1 ? 'page' : 'pages'}`}</span></span>
					<span class="count" data-testid="outline-count">
						{#if drawn !== null}
							{drawn} {drawn === 1 ? 'item' : 'items'} drawn
						{:else if section.blocks?.length}
							{section.blocks.length}
							{section.blocks.length === 1 ? 'block' : 'blocks'}
						{/if}
					</span>
				</button>

				{#if inlineEditor}<div class="tools">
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
				</div>{:else}
				<details class="actions">
					<!-- svelte-ignore a11y_no_redundant_roles: Chromium exposes a labelled summary as generic without this role. -->
					<summary role="button" aria-label="Section actions for {section.title}">⋯</summary>
					<div class="action-menu">
						<button type="button" disabled={index === 0} onclick={(event) => { closeMenu(event); moveSection(index, index - 1); }}>Move {section.title} up</button>
						<button type="button" disabled={index === sections.length - 1} onclick={(event) => { closeMenu(event); moveSection(index, index + 1); }}>Move {section.title} down</button>
						<button type="button" disabled={sections.length === 1} onclick={(event) => { closeMenu(event); onremove(index); }}>Remove {section.title}</button>
					</div>
				</details>{/if}
			</div>

			<p class="sentence" data-testid="section-summary">{sentence(section, index)}</p>

			<!-- The fold is a grid row that grows from 0fr to 1fr: a height the
			     browser can interpolate without measuring, so a fast reader who
			     clicks three sections in a row never sees a jump. A closed section is
			     `visibility: hidden`, so it is out of the tab order and out of a
			     screen reader while it keeps its height at zero. -->
			{#if inlineEditor}
				<div class="editor" id="section-{section.key}" data-open={open}>
					<div class="editor-inner">
						{@render editor(section, index)}
					</div>
				</div>
			{/if}
		</li>
	{/each}
</ol>
<p class="sr-status" role="status">{announcement}</p>

<style>
	.sr-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
	.actions summary { display: grid; place-items: center; flex: none; width: 2rem; height: 2.5rem; padding: 0; border: 0; background: transparent; color: var(--pp-ink-3); font: 1.15rem/1 var(--font-ui); cursor: pointer; }
	.actions summary:focus-visible, .action-menu button:focus-visible { outline: 2px solid var(--pp-mark); outline-offset: 1px; }
	.actions { position: relative; flex: none; }
	.actions summary { list-style: none; }
	.actions summary::-webkit-details-marker { display: none; }
	.actions[open] summary, .actions summary:hover { color: var(--pp-mark); }
	.action-menu { position: absolute; z-index: 20; right: 0; top: 100%; width: max-content; min-width: 10rem; padding: .25rem; border: 1px solid var(--pp-rule-2); background: var(--pp-paper); box-shadow: 0 7px 12px color-mix(in srgb, var(--pp-ink) 13%, transparent); }
	.action-menu button { display: block; width: 100%; padding: .5rem .65rem; border: 0; background: transparent; color: var(--pp-ink); text-align: left; font: .8rem/1.3 var(--font-ui); cursor: pointer; }
	.action-menu button:hover:not(:disabled) { background: var(--pp-wash); }
	.action-menu button:disabled { opacity: .4; cursor: default; }
	.back-to-sections { border: 0; background: transparent; color: var(--pp-mark); cursor: pointer; padding: .5rem 0; font: 600 .75rem var(--font-ui); }
	.back-to-sections:focus-visible { outline: 2px solid var(--pp-mark); outline-offset: 3px; }
	/* Keep the whole table of contents in view while the folio is open. */
	.outline {
		outline: none;
		list-style: none;
		margin: 0;
		padding: 0;
	}
	/* A fine rule ties the outline to the rest of the proofing table. */
	.row {
		border-top: 1px solid var(--pp-rule-3);
		/* A new section fades in rather than appearing mid-list. A moved row is
		   the same node, so it does not animate. */
		animation: row-in 160ms ease-out;
	}
	@keyframes row-in {
		from {
			opacity: 0;
			translate: 0 4px;
		}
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
		min-height: 36px;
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
	@media (min-width: 1200px) {
		:global(html[data-js]) .row-head { display: block; padding: .3rem .55rem; }
		:global(html[data-js]) .open { width: 100%; min-height: 2.75rem; }
		:global(html[data-js]) .open .name { font-size: 1rem; }
		:global(html[data-js]) .open .count { display: none; }
		:global(html[data-js]) .tools { display: flex; margin: 0 0 .2rem 1.5rem; opacity: 0; }
		:global(html[data-js]) .row:hover .tools,
		:global(html[data-js]) .row:focus-within .tools,
		:global(html[data-js]) .row[data-open='true'] .tools { opacity: 1; }
		:global(html[data-js]) .tools button { min-height: 1.8rem; }
		:global(html[data-js]) .sentence { padding: 0 .5rem .8rem 2.25rem; font-size: .72rem; }
	}
	@media (max-width: 899px) {
		:global(html[data-js]) .outline { display: flex; overflow-x: auto; gap: .35rem; overscroll-behavior-inline: contain; }
		:global(html[data-js]) .row { flex: 0 0 11rem; min-width: 0; border: 0; }
		:global(html[data-js]) .row-head { display: block; }
		:global(html[data-js]) .open { width: 100%; }
		:global(html[data-js]) .count { display: none; }
		:global(html[data-js]) .tools { margin-left: 1rem; }
	}
	@media (max-width: 640px) {
		.sentence { padding-left: 1rem; }
		.editor-inner,
		.editor[data-open='true'] .editor-inner,
		:global(html:not([data-js])) .editor-inner { padding-left: 1rem; padding-right: 0.5rem; }
	}
	/* Compact study cards: the index is the navigation; the editing tools remain
	   reachable on hover and keyboard focus, without occupying a permanent row. */
	:global(html[data-js]) .back-to-sections { display: none; }
	:global(html[data-js]) .outline { display: grid; gap: .5rem; }
	:global(html[data-js]) .row { position: relative; border-top: 1px solid var(--pp-edge-2); border-radius: 0; }
	:global(html[data-js]) .row[data-open='true'] { background: var(--pp-wash); }
	:global(html[data-js]) .row[data-open='true'] > .row-head { background: transparent; }
	:global(html[data-js]) .row-head { border-radius: 0; }
	:global(html[data-js]) .row-head { display: flex; gap: 0; padding: 0 0 0 .65rem; align-items: center; }
	:global(html[data-js]) .actions summary { width: 22px; }
	:global(html[data-js]) .open { width: auto; min-height: 4.75rem; align-items: start; gap: .5rem; padding: 1rem 0; }
	:global(html[data-js]) .ordinal, :global(html[data-js]) .page { min-width: 19px; font: 14px/1.1 Georgia, serif; letter-spacing: 0; color: var(--desk-number); }
	:global(html[data-js]) .compact-summary { display: block; margin-top: .35rem; color: var(--pp-ink-3); font: 400 .6875rem/1.3 var(--font-ui); }
	:global(html[data-js]) .sentence { position: absolute; width: 1px; height: 1px; padding: 0; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
	:global(html[data-js]) .chev { display: none; }
	:global(html[data-js]) .open .name { font: 600 1rem/1.2 var(--font-display); }
	:global(html[data-js]) .open .count { display: none; }
	:global(html[data-js]) .row[data-open='true'] .name { color: var(--pp-mark); }
	:global(html[data-js]) .tools { position: absolute; z-index: 1; right: .15rem; top: .1rem; margin: 0; opacity: 0; background: var(--pp-paper); }
	:global(html[data-js]) .row:hover .tools, :global(html[data-js]) .row:focus-within .tools { opacity: 1; }
	:global(html[data-js]) .tools button { min-height: 1.8rem; }
	.compact-summary { display: none; }
	@media (prefers-reduced-motion: reduce) {
		.editor {
			transition: none;
		}
		.row {
			animation: none;
		}
	}
</style>
