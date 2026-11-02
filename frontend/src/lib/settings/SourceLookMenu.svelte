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

<section class="appears" aria-label="Where this source prints">
	<h3>Where it prints</h3>

	{#if pinned.length === 0 && byTag.length === 0}
		<p class="quiet">
			No block names {sourceName} yet. Add it to a section under
			<a href="/papers">Paper settings</a>, and its look can be chosen here.
		</p>
	{/if}

	{#each pinned as one (one.sectionIndex + ':' + one.blockKey)}
		<form method="POST" {action} class="row">
			<input type="hidden" name="source_id" value={sourceId} />
			<input type="hidden" name="section_index" value={one.sectionIndex} />
			<input type="hidden" name="block_key" value={one.blockKey} />
			<span class="where">{one.section}<span class="quiet">, {one.blockLabel.toLowerCase()}</span></span>
			<label>
				<span class="sr">How {one.section} prints {sourceName}</span>
				<select name="look">
					{#each LOOK_CHOICES as choice (choice.value)}
						<option value={choice.value} selected={choice.value === one.look}>{choice.label}</option>
					{/each}
				</select>
			</label>
			<button type="submit">Keep this look</button>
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
	/*
	 * Where one source prints, in the paper's own furniture (ADR-0043 §Design;
	 * TASK-DK0104). It sits under the source card as the same leaf: no band, no
	 * card of its own — a rule, a small-caps title, and rows a reader can read
	 * down.
	 */
	.appears {
		padding: 0.9rem 1.4rem 1.1rem;
		border-top: 1px solid var(--pp-edge-2);
		background: var(--pp-paper);
		font-family: var(--font-body);
	}
	h3 {
		margin: 0 0 0.4rem;
		font-family: var(--font-ui);
		font-size: 0.62rem;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--pp-ink-3);
	}
	.quiet {
		margin: 0;
		font-size: 0.85rem;
		font-style: italic;
		line-height: 1.45;
		color: var(--pp-ink-3);
	}
	.quiet a {
		color: var(--pp-coffee);
		text-underline-offset: 3px;
	}
	.row {
		display: flex;
		align-items: baseline;
		flex-wrap: wrap;
		gap: 0.4rem 0.75rem;
		padding: 0.45rem 0;
		border-bottom: 1px solid var(--pp-edge-2);
	}
	.row:last-of-type { border-bottom: 0; }
	.where {
		font-size: 0.95rem;
	}
	.row label { margin-left: auto; }
	select {
		min-height: 30px;
		padding: 0.1rem 0;
		border: 0;
		border-bottom: 1px solid var(--pp-edge-2);
		border-radius: 0;
		background: none;
		color: var(--pp-ink);
		font-family: var(--font-body);
		font-size: 0.9rem;
	}
	select:focus-visible {
		outline: 2px solid var(--pp-coffee);
		outline-offset: 2px;
	}
	button[type='submit'] {
		min-height: 30px;
		padding: 0.2rem 0;
		border: 0;
		border-bottom: 1px solid var(--pp-edge-2);
		background: none;
		color: var(--pp-coffee);
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-style: italic;
		cursor: pointer;
	}
	button[type='submit']:hover { border-bottom-color: var(--pp-coffee); }
	button[type='submit']:focus-visible {
		outline: 2px solid var(--pp-coffee);
		outline-offset: 2px;
	}
	.tag { padding-top: 0.4rem; }
	.note {
		margin: 0.5rem 0 0;
		font-size: 0.85rem;
		font-style: italic;
		color: var(--pp-ink-2);
	}
	.sr {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
	@media (max-width: 460px) {
		.appears { padding-inline: 1rem; }
		.row label { margin-left: 0; }
	}
</style>
