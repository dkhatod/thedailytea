<script lang="ts">
	/**
	 * What one section came out as, beside the controls that shape it
	 * (ADR-0047; TASK-DK0104).
	 *
	 * A reader who sets an allowance has one question: did the section spend it?
	 * The answer is a sentence from `fill.ts`, in the section's own folio, where
	 * the reader is already working — not a mode above the whole paper. Every
	 * section's answer used to live behind a global "Fullest" switch, which meant
	 * a reader had to read the whole paper to answer a question about one section.
	 *
	 * The action beside it is the shape, not the harvest: `fullest` composes the
	 * allowance with the window and the seen set off, so a section the sources
	 * cannot fill still shows the room it has (and says nothing prints there).
	 */
	import type { Section } from '../paper/layout';
	import { blockCap, fillLine } from './fill';
	import { heldBackLines } from './paywall';
	import type { SectionFill } from './preview';

	interface Props {
		/** What the composer counted for this section, or null before the answer. */
		fill: SectionFill | null;
		section: Section;
		/** True while this section is the one the proof is showing at full size. */
		showing: boolean;
		onsee: () => void;
		/** Returns to what prints. */
	}

	let { fill, section, showing, onsee }: Props = $props();

	/** The stories this section's blocks take at most, from the layout alone. */
	const cap = $derived(blockCap(section.blocks));
	const line = $derived(fill ? fillLine(fill, 'today', cap) : null);
	/** A section that printed every item it held has nothing left to show. */
	const short = $derived(fill !== null && !fill.quiet && fill.placed < fill.available);
	/**
	 * The posts this section's rules reached and the paper refused (ADR-0070).
	 * Beside the fill line, because it is the other half of "how many were
	 * there": a refusal the reader cannot see reads as a broken source.
	 */
	const heldBack = $derived(heldBackLines(fill?.heldBack ?? []));
</script>

{#if line}
	<div class="fill-fact" data-testid="fill-fact" data-short={short} data-showing={showing}>
		<p class="fill-line">{line}</p>
		{#if heldBack.length > 0}
			<div class="held-back" data-testid="held-back">
				{#each heldBack as one (one.key)}
					<p>{one.text}</p>
				{/each}
			</div>
		{/if}
		{#if !showing}
			<button type="button" class="fill-action" onclick={onsee} data-testid="fill-see">
				{short || fill?.quiet ? 'See how full it could be' : 'See it at full size'}
			</button>
		{/if}
	</div>
{/if}

<style>
	/* The fact sits above the groups, where a reader lands when a section opens:
	   the numbers first, then the controls that move them. */
	.fill-fact {
		border: 1px solid var(--pp-edge-2);
		background: var(--pp-paper);
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.4rem 0.75rem;
		margin-bottom: 0.9rem;
		padding: 0.55rem 0.7rem;
	}
	.fill-line {
		color: var(--pp-ink-2);
		font-size: 0.82rem;
		line-height: 1.4;
		margin: 0;
	}
	.held-back {
		flex-basis: 100%;
	}
	.held-back p {
		color: var(--pp-ink-2);
		font-size: 0.82rem;
		line-height: 1.4;
		margin: 0.25rem 0 0;
	}
	.fill-action {
		border: 1px solid var(--pp-edge-2);
		background: transparent;
		color: var(--pp-ink);
		cursor: pointer;
		padding: 0.25rem 0.6rem;
		font-size: 0.78rem;
		white-space: nowrap;
	}
	.fill-action:hover,
	.fill-action:focus-visible {
		border-color: var(--pp-mark);
		color: var(--pp-deep);
	}
</style>
