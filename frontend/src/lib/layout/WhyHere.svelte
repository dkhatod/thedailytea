<script lang="ts">
	import { whyFor, type WhyFacts } from './why';
	import type { EditionItem } from './types';

	interface Props {
		item: EditionItem;
	}

	let { item }: Props = $props();

	/*
	 * A native popover: Escape closes it, a click outside dismisses it, and focus
	 * returns to the button that opened it. That is the platform's behaviour, so
	 * none of it is re-implemented here, and none of it can drift from the
	 * browser's own idea of a dialog. `aria-expanded` is the one thing the
	 * platform does not maintain for us, so the panel's own `toggle` event keeps
	 * it true.
	 */
	let open = $state(false);
	// The paper is in the DOM twice (the placed sheets and the readable
	// fallback), so a panel keyed by placement alone would collide. `$props.id()`
	// is stable across SSR and the browser, which is what hydration needs.
	const uid = $props.id();
	const panelId = $derived(`why-${uid}`);
	const facts = $derived<WhyFacts>(whyFor(item));
	const heading = $derived(item.title ?? 'This story');

	function close() {
		const panel = document.getElementById(panelId);
		if (panel instanceof HTMLElement) panel.hidePopover();
	}
</script>

<!--
	"Why here?" (TASK-DK0095, design §10). It reads only stored reasons and prints
	no item content: the source, how the block was presented, and the reason that
	decided the place. The mark is a print footnote, so it is hidden in print.
-->
<span class="why-here print:hidden">
	<button
		type="button"
		class="why-trigger"
		popovertarget={panelId}
		aria-expanded={open}
		aria-describedby={panelId}
		aria-label="Why is “{heading}” here?"
	>
		<span aria-hidden="true">✳</span>
		<span class="sr-only">Why here?</span>
	</button>
	<div
		id={panelId}
		class="why-panel"
		popover="auto"
		role="dialog"
		aria-label="Why this story is here"
		ontoggle={(event) => (open = event.newState === 'open')}
	>
		<p class="why-heading">Why this story is here</p>
		{#if facts.source}
			<p class="why-line" data-why="source">From {facts.source}</p>
		{/if}
		<p class="why-line why-deciding" data-why="deciding">{facts.deciding}</p>
		{#if facts.presented.length > 0}
			<ul class="why-list" data-why="presented">
				{#each facts.presented as line (line)}
					<li>{line}</li>
				{/each}
			</ul>
		{/if}
		{#if facts.supporting.length > 0}
			<ul class="why-list" data-why="supporting">
				{#each facts.supporting as line (line)}
					<li>{line}</li>
				{/each}
			</ul>
		{/if}
		<button type="button" class="why-close" onclick={close}>Close</button>
	</div>
</span>

<style>
	.why-trigger {
		color: var(--muted);
		font-family: var(--font-label);
		font-size: 12px;
		line-height: 1;
		padding: 2px 4px;
		border: 0;
		background: none;
		cursor: pointer;
	}

	.why-trigger:hover,
	.why-trigger[aria-expanded='true'] {
		color: var(--ink);
	}

	.why-trigger:focus-visible {
		outline: 2px solid var(--ink);
		outline-offset: 2px;
	}

	.why-panel {
		max-width: min(34rem, calc(100vw - 24px));
		margin: auto;
		padding: 14px 16px;
		border: 1px solid var(--rule-strong);
		background: var(--paper);
		color: var(--ink);
		font-family: var(--font-body);
		font-size: 13px;
		line-height: 1.5;
		box-shadow: 0 12px 32px rgb(47 39 28 / 0.14);
	}

	.why-panel::backdrop {
		background: rgb(47 39 28 / 0.08);
	}

	.why-heading {
		font-family: var(--font-label);
		font-size: 10px;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--muted);
		margin: 0 0 2px;
	}

	.why-line {
		margin: 0 0 6px;
	}

	.why-deciding {
		font-weight: 600;
	}

	.why-list {
		margin: 0 0 8px;
		padding-left: 1.1em;
		color: var(--muted);
	}

	.why-close {
		font-family: var(--font-label);
		font-size: 11px;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		border: 1px solid var(--rule-strong);
		background: none;
		padding: 3px 8px;
		cursor: pointer;
	}

	.why-close:focus-visible {
		outline: 2px solid var(--ink);
		outline-offset: 2px;
	}
	@media (max-width: 600px), (pointer: coarse) {
		.why-trigger {
			display: inline-flex;
			align-items: center;
			justify-content: center;
			min-width: 44px;
			min-height: 44px;
			padding: 0;
		}
		.why-close {
			min-width: 44px;
			min-height: 44px;
		}
	}
</style>
