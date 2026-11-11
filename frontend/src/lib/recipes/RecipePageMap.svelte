<script lang="ts">
	/**
	 * What this page offers: the blocks that repeat, and the fields inside one of
	 * them, as things to click rather than selectors to invent.
	 *
	 * Every row carries the reason it is offered, so the page explains itself
	 * instead of asserting. Clicking a block or a field edits the recipe.
	 */
	import {
		RECIPE_FIELDS,
		reasonLine,
		type FieldPick,
		type ItemCandidate,
		type RecipeField
	} from './recipe';

	let {
		candidates = [],
		picks = {},
		items = '',
		fields = {},
		reading = false,
		read = false,
		onitems,
		onfield
	}: {
		candidates?: ItemCandidate[];
		picks?: Record<string, FieldPick[]>;
		items?: string;
		fields?: Record<string, RecipeField>;
		reading?: boolean;
		read?: boolean;
		onitems?: (candidate: ItemCandidate) => void;
		onfield?: (key: string, pick: FieldPick) => void;
	} = $props();

	/** Only the fields the recipe asks for get a row, so the panel stays short. */
	const wanted = $derived(
		RECIPE_FIELDS.filter((definition) => definition.required || fields[definition.key])
	);
	const rows = $derived(wanted.filter((definition) => (picks[definition.key] ?? []).length > 0));
</script>

<section class="map" aria-labelledby="map-heading">
	<header class="map-head">
		<p class="kicker" id="map-heading">What this page offers</p>
		{#if reading}
			<span class="reading">Reading…</span>
		{/if}
	</header>

	{#if !read}
		<p class="quiet">Read the page once and its blocks appear here.</p>
	{:else if !candidates.length}
		<p class="quiet">
			No repeated block stands out on this page. Write the item selector yourself, or read it as
			a rendered page.
		</p>
	{:else}
		<ul class="blocks" aria-label="Repeated blocks on this page">
			{#each candidates as candidate (candidate.selector)}
				{@const chosen = candidate.selector === items}
				<li>
					<button
						type="button"
						class="block"
						class:chosen
						aria-pressed={chosen}
						onclick={() => onitems?.(candidate)}
					>
						<span class="block-sample">{candidate.sample || candidate.selector}</span>
						<span class="block-count">{candidate.count}</span>
						<span class="block-meta">
							<code>{candidate.selector}</code>
							<span>{reasonLine(candidate.reason)}</span>
							{#if candidate.fragile}
								<em class="fragile">a generated class name; it may change</em>
							{/if}
						</span>
					</button>
				</li>
			{/each}
		</ul>
	{/if}

	{#if rows.length}
		<div class="fields">
			<p class="kicker">Inside one story</p>
			{#each rows as definition (definition.key)}
				<div class="field-row" data-key={definition.key}>
					<p class="field-name">{definition.label}</p>
					<div class="chips">
						{#each picks[definition.key] as pick (pick.selector + (pick.attr ?? ''))}
							{@const chosen = fields[definition.key]?.selector === pick.selector}
							<button
								type="button"
								class="chip"
								class:chosen
								aria-pressed={chosen}
								title={pick.sample}
								onclick={() => onfield?.(definition.key, pick)}
							>
								<span class="chip-value">{pick.sample || pick.selector}</span>
								<span class="chip-meta">
									<code>{pick.selector}{pick.attr ? `::${pick.attr}` : ''}</code>
									<span>{pick.matched}/{pick.sampled}</span>
									{#if pick.fragile}<em class="fragile">generated</em>{/if}
								</span>
							</button>
						{/each}
					</div>
				</div>
			{/each}
		</div>
	{/if}
</section>

<style>
	.map {
		--map-ink: #241a12;
		--map-soft: #5a493b;
		--map-rule: #d6c8ad;
		--map-green: #2c4a3b;
		--map-ochre: #8b6a2a;
		display: flex;
		flex-direction: column;
		gap: 12px;
		color: var(--map-ink);
	}
	.map-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 10px;
		padding-bottom: 7px;
		border-bottom: 1px solid var(--map-rule);
	}
	.kicker {
		margin: 0;
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--map-soft);
	}
	.reading {
		font: 400 11.5px/1 'Inter', system-ui, sans-serif;
		color: var(--map-ochre);
	}
	.quiet {
		margin: 0;
		font: 400 12px/1.5 'Inter', system-ui, sans-serif;
		color: var(--map-soft);
	}
	.blocks {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
		gap: 2px;
	}
	.block {
		display: grid;
		width: 100%;
		grid-template-columns: 1fr auto;
		gap: 2px 10px;
		padding: 7px 8px 7px 10px;
		border: none;
		border-left: 2px solid transparent;
		border-radius: 0 2px 2px 0;
		background: transparent;
		text-align: left;
		cursor: pointer;
		font: inherit;
		color: inherit;
		transition:
			background-color 120ms ease,
			border-color 120ms ease;
	}
	.block:hover {
		background: color-mix(in srgb, var(--map-rule) 22%, transparent);
	}
	.block.chosen {
		border-left-color: var(--map-green);
		background: color-mix(in srgb, var(--map-green) 8%, transparent);
	}
	.block:focus-visible {
		outline: 2px solid var(--map-green);
		outline-offset: 1px;
	}
	.block-sample {
		overflow: hidden;
		font: 400 13px/1.3 'Source Serif 4', Georgia, serif;
		white-space: nowrap;
		text-overflow: ellipsis;
	}
	.block-count {
		font: 600 13px/1.3 'Source Serif 4', Georgia, serif;
		font-variant-numeric: tabular-nums;
		color: var(--map-green);
	}
	.block-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 8px;
		grid-column: 1 / -1;
		font: 400 10.5px/1.3 'Inter', system-ui, sans-serif;
		color: var(--map-soft);
	}
	.block-meta code,
	.chip-meta code {
		padding: 1px 4px;
		border-radius: 2px;
		background: color-mix(in srgb, var(--map-ink) 7%, transparent);
		font: 400 10px/1.4 ui-monospace, 'SF Mono', Menlo, monospace;
		color: color-mix(in srgb, var(--map-ink) 72%, var(--map-soft));
	}
	.fragile {
		font: 400 10px/1.3 'Inter', system-ui, sans-serif;
		font-style: italic;
		color: color-mix(in srgb, var(--map-ochre) 85%, var(--map-soft));
	}
	.fields {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding-top: 4px;
	}
	.field-row {
		display: grid;
		grid-template-columns: 5.5rem 1fr;
		gap: 8px;
		align-items: start;
	}
	.field-name {
		margin: 3px 0 0;
		font: 400 11.5px/1.3 'Inter', system-ui, sans-serif;
		color: var(--map-soft);
	}
	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		min-width: 0;
	}
	.chip {
		display: flex;
		flex-direction: column;
		gap: 1px;
		max-width: 100%;
		padding: 4px 8px 5px;
		border: 1px solid color-mix(in srgb, var(--map-rule) 85%, transparent);
		border-radius: 3px;
		background: color-mix(in srgb, var(--map-rule) 12%, transparent);
		text-align: left;
		cursor: pointer;
		font: inherit;
		color: inherit;
		transition:
			border-color 120ms ease,
			background-color 120ms ease;
	}
	.chip:hover {
		border-color: color-mix(in srgb, var(--map-green) 45%, var(--map-rule));
	}
	.chip.chosen {
		border-color: var(--map-green);
		background: color-mix(in srgb, var(--map-green) 11%, transparent);
	}
	.chip:focus-visible {
		outline: 2px solid var(--map-green);
		outline-offset: 1px;
	}
	.chip-value {
		max-width: 16rem;
		overflow: hidden;
		font: 400 12px/1.3 'Source Serif 4', Georgia, serif;
		white-space: nowrap;
		text-overflow: ellipsis;
	}
	.chip-meta {
		display: flex;
		align-items: baseline;
		gap: 6px;
		font: 400 10px/1.3 'Inter', system-ui, sans-serif;
		color: var(--map-soft);
		font-variant-numeric: tabular-nums;
	}
	@media (max-width: 640px) {
		.field-row {
			grid-template-columns: 1fr;
			gap: 2px;
		}
		.chip-value {
			max-width: none;
		}
	}
</style>
