<script lang="ts">
	/**
	 * Where one source prints, and how (design §12).
	 *
	 * A block that names the source's alias is a pin: its look is the reader's to
	 * choose, and one menu per block edits it in place. A block that routes by a
	 * tag is shown as a note, because changing its look would change the tag rule
	 * for every source that carries it.
	 *
	 * The forms post plainly (no JavaScript needed) and the page reloads with the
	 * card open, so the message and the new value are both server-rendered.
	 */
	import { LOOK_CHOICES, type Appearance } from '#lib/paper/layout.js';

	let {
		appearances,
		sourceId,
		sourceName,
		action,
		result = null
	}: {
		appearances: Appearance[];
		sourceId: string;
		sourceName: string;
		/** `?settings=<id>&/blockLook`, so the card stays open after the save. */
		action: string;
		result?: { message?: string } | null;
	} = $props();

	const pinned = $derived(appearances.filter((one) => one.because === 'alias'));
	const byTag = $derived(appearances.filter((one) => one.because === 'tag'));

	const label = (look: string) =>
		LOOK_CHOICES.find((choice) => choice.value === look)?.label ?? 'Automatic';
</script>

<section
	class="appears"
	class:none={pinned.length === 0 && byTag.length === 0}
	aria-label="Where this source prints"
>
	<h3>Appears in</h3>

	{#if pinned.length === 0 && byTag.length === 0}
		<p class="quiet empty">Not in a paper yet. <a href="/papers">Add it</a></p>
	{/if}

	{#each pinned as one (one.sectionIndex + ':' + one.blockKey)}
		<form method="POST" {action} class="row">
			<input type="hidden" name="source_id" value={sourceId} />
			<input type="hidden" name="section_index" value={one.sectionIndex} />
			<input type="hidden" name="block_key" value={one.blockKey} />
			<span class="where">{one.section}<span class="quiet"> · {one.blockLabel}</span></span>
			<label>
				<span class="sr">How {one.section} prints {sourceName}</span>
				<select name="look">
					{#each LOOK_CHOICES as choice (choice.value)}
						<option value={choice.value} selected={choice.value === one.look}>{choice.label}</option>
					{/each}
				</select>
			</label>
			<button type="submit">Set</button>
		</form>
	{/each}

	{#each byTag as one (one.sectionIndex + ':' + one.blockKey)}
		<p class="quiet tag">
			Also in {one.section}, because a tag routes it. It prints as {label(one.look)}.
		</p>
	{/each}

	{#if result?.message}
		<p role="status" class="note">{result.message}</p>
	{/if}
</section>

<style>
	.appears {
		/* A band under the card, so it reads as part of the same sheet. */
		padding: 0.7rem 0.9rem 0.8rem;
		background: var(--pp-deep);
		border-top: 1px solid var(--card-line, var(--pp-edge-2));
		font-size: 0.875rem;
	}
	/* Nothing to name: the band collapses to one line instead of a paragraph. */
	.none {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.55rem;
		padding-block: 0.45rem;
	}
	.none h3 {
		margin: 0;
	}
	.empty {
		margin: 0;
	}
	h3 {
		font-size: 0.7rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		opacity: 0.7;
		margin: 0 0 0.4rem;
		font-weight: 700;
	}
	.row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
		padding: 0.25rem 0 0.4rem;
	}
	.where {
		font-weight: 600;
	}
	select {
		border: 1px solid currentColor;
		background: transparent;
		padding: 0.15rem 0.3rem;
		font: inherit;
	}
	button {
		border: 1px solid currentColor;
		background: transparent;
		padding: 0.15rem 0.5rem;
		font: inherit;
		cursor: pointer;
	}
	button:hover {
		background: currentColor;
		color: canvas;
	}
	.quiet {
		opacity: 0.75;
	}
	.tag {
		margin: 0.2rem 0;
	}
	.note {
		margin: 0.4rem 0 0;
	}
	a {
		text-decoration: underline;
	}
	/* Names the control for a screen reader; the row reads as words. */
	.sr {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
</style>
