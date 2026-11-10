<script lang="ts">
	/**
	 * The proof: what the recipe reads on the open page, right now.
	 *
	 * It is the same component for the live desk and for the no-JS preview form,
	 * so the two paths cannot disagree about what a recipe reads.
	 */
	import { hostOfUrl, type FieldStatus, type RecipePreviewItem } from './recipe';

	let {
		items = [],
		total = 0,
		fields = {},
		status = {},
		error = null,
		busy = false,
		stale = false,
		turn = 0,
		asked = false
	}: {
		items?: RecipePreviewItem[];
		total?: number;
		fields?: Record<string, unknown>;
		status?: Record<string, FieldStatus>;
		error?: string | null;
		busy?: boolean;
		stale?: boolean;
		turn?: number;
		asked?: boolean;
	} = $props();

	const keys = $derived(Object.keys(fields));
	const count = $derived(total || items.length);
</script>
<section class="proof" aria-labelledby="proof-heading" aria-live="polite" class:busy>
	<header class="proof-head">
		<p class="kicker" id="proof-heading">The proof</p>
		{#if count && !stale}
			<p class="tally">
				<span>{count}</span>
				{count === 1 ? 'story' : 'stories'} on this page
			</p>
		{/if}
	</header>

	{#if error}
		<p class="trouble" role="alert">{error}</p>
	{/if}

	{#if stale && !busy}
		<div class="quiet">
			<p>The address changed.</p>
			<p>Read the page again to see what this address holds.</p>
		</div>
	{:else}
		{#if keys.length}
			<ul class="verdicts" aria-label="What each field reads">
				{#each keys as key (key)}
					{@const found = status[key]}
					{@const mark = !found || found.total === 0
						? 'unread'
						: found.matched === found.total
							? 'whole'
							: found.matched === 0
								? 'none'
								: 'part'}
					<li class="verdict {mark}">
						<span class="verdict-name">{key.replace('_at', '')}</span>
						<span class="verdict-figure">
							{#if found && found.total}
								{found.matched}<span class="of">/{found.total}</span>
							{:else}
								—
							{/if}
						</span>
					</li>
				{/each}
			</ul>
		{/if}

		{#if items.length}
			{#key turn}
				<ol class="clippings">
					{#each items as item, index (index)}
						<li class="clipping" style={`--i:${index}`}>
							{#if item.image}
								<img
									src={item.image}
									alt=""
									loading="lazy"
									referrerpolicy="no-referrer"
									onerror={(event) => ((event.currentTarget as HTMLImageElement).hidden = true)}
								/>
							{/if}
							<div class="clipping-copy">
								<h3>
									{#if item.url}
										<a href={item.url} target="_blank" rel="noreferrer">
											{item.title || 'No title found'}
										</a>
									{:else}
										{item.title || 'No title found'}
									{/if}
								</h3>
								{#if item.author || item.published_at}
									<p class="byline">
										{[item.author, item.published_at].filter(Boolean).join(', ')}
									</p>
								{/if}
								<p class="excerpt">
									{item.body_text ||
										item.summary ||
										'The title and link were found. The body selector reads nothing.'}
								</p>
								{#if item.url}
									<p class="where">{hostOfUrl(item.url) || item.url}</p>
								{/if}
							</div>
						</li>
					{/each}
				</ol>
			{/key}
			{#if count > items.length}
				<p class="more">
					Showing {items.length} of {count}. The recipe reads {count} at a time, up to its
					limit.
				</p>
			{/if}
		{:else if !error && asked && !busy}
			<div class="quiet">
				<p>No stories matched.</p>
				<p>
					The repeated item selector has to wrap one story. Pick a block under “What this
					page offers”, or try a bigger one.
				</p>
			</div>
		{:else if !asked}
			<div class="quiet">
				<p>Nothing read yet.</p>
				<p>Add the page address and read it once. After that, every edit answers here.</p>
			</div>
		{/if}
	{/if}
</section>

<style>
	.proof {
		--proof-ink: #241a12;
		--proof-soft: #5a493b;
		--proof-rule: #d6c8ad;
		--proof-green: #2c4a3b;
		--proof-red: #9f3f2f;
		--proof-ochre: #8a6b1f;
		display: flex;
		flex-direction: column;
		gap: 14px;
		color: var(--proof-ink);
	}
	.proof.busy {
		cursor: progress;
	}
	.proof-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
		padding-bottom: 7px;
		border-bottom: 1px solid var(--proof-rule);
	}
	.kicker {
		margin: 0;
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--proof-soft);
	}
	.tally {
		margin: 0;
		font: 400 12px/1.2 'Source Serif 4', Georgia, serif;
		color: var(--proof-soft);
	}
	.tally span {
		margin-right: 3px;
		font-size: 17px;
		font-weight: 600;
		font-variant-numeric: tabular-nums;
		color: var(--proof-ink);
	}
	.trouble {
		margin: 0;
		padding: 8px 10px;
		border-left: 2px solid var(--proof-red);
		background: color-mix(in srgb, var(--proof-red) 7%, transparent);
		font: 400 12.5px/1.45 'Inter', system-ui, sans-serif;
		color: var(--proof-red);
	}
	.verdicts {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
		gap: 1px;
	}
	.verdict {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 10px;
		padding: 3px 0;
		border-bottom: 1px dotted color-mix(in srgb, var(--proof-rule) 70%, transparent);
		font: 400 12px/1.3 'Inter', system-ui, sans-serif;
	}
	.verdict-name {
		color: var(--proof-soft);
		letter-spacing: 0.01em;
	}
	.verdict-figure {
		font-variant-numeric: tabular-nums;
		font-weight: 600;
	}
	.verdict.whole .verdict-figure {
		color: var(--proof-green);
	}
	.verdict.part .verdict-figure {
		color: var(--proof-ochre);
	}
	.verdict.none .verdict-figure {
		color: var(--proof-red);
	}
	.verdict.unread .verdict-figure {
		color: var(--proof-soft);
	}
	.of {
		font-weight: 400;
		opacity: 0.65;
	}
	.clippings {
		display: flex;
		flex-direction: column;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.clipping {
		display: flex;
		gap: 10px;
		padding: 11px 0;
		border-top: 1px solid color-mix(in srgb, var(--proof-rule) 60%, transparent);
	}
	.clipping:first-child {
		border-top: none;
	}
	.clipping img {
		flex: 0 0 54px;
		width: 54px;
		height: 54px;
		object-fit: cover;
		border-radius: 2px;
		filter: saturate(0.92);
	}
	.clipping-copy {
		min-width: 0;
	}
	.clipping h3 {
		margin: 0;
		font: 600 15px/1.24 'Source Serif 4', Georgia, serif;
		letter-spacing: -0.006em;
	}
	.clipping h3 a {
		color: inherit;
		text-decoration: none;
	}
	.clipping h3 a:hover {
		text-decoration: underline;
		text-underline-offset: 3px;
	}
	.byline {
		margin: 3px 0 0;
		font: 400 11.5px/1.3 'Source Serif 4', Georgia, serif;
		font-style: italic;
		color: var(--proof-soft);
	}
	.excerpt {
		display: -webkit-box;
		margin: 5px 0 0;
		overflow: hidden;
		font: 400 12.5px/1.45 'Source Serif 4', Georgia, serif;
		color: color-mix(in srgb, var(--proof-ink) 82%, var(--proof-soft));
		-webkit-box-orient: vertical;
		line-clamp: 3;
		-webkit-line-clamp: 3;
	}
	.where {
		margin: 5px 0 0;
		font: 400 10.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.02em;
		color: color-mix(in srgb, var(--proof-soft) 80%, transparent);
		overflow-wrap: anywhere;
	}
	.more,
	.quiet p {
		margin: 0;
		font: 400 12px/1.5 'Inter', system-ui, sans-serif;
		color: var(--proof-soft);
	}
	.quiet p + p {
		margin-top: 4px;
		color: color-mix(in srgb, var(--proof-soft) 78%, transparent);
	}
	@media (prefers-reduced-motion: no-preference) {
		.clipping {
			animation: slip-in 220ms cubic-bezier(0.23, 1, 0.32, 1) both;
			animation-delay: calc(var(--i) * 22ms);
		}
		@keyframes slip-in {
			from {
				opacity: 0;
				transform: translateY(4px);
			}
			to {
				opacity: 1;
				transform: none;
			}
		}
	}
</style>
