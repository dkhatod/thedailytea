<script lang="ts">
	/**
	 * The review station's front page: every edition the bundle command composed, the
	 * pages each holds, and what is wrong with it (DK0375).
	 *
	 * Calm and honest: an edition that composed is a row you click; an edition the
	 * composer refused shows the reason instead of a page count.
	 */
	import { onMount } from 'svelte';
	import type { ReviewIndex } from '../../../../lib/curated/review/bundle';
	import { badness, builtWhen } from '../../../../lib/curated/review/bundle';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	/** Whether the station is interactive: a click on server HTML arrives here first. */
	let hydrated = $state(false);
	onMount(() => {
		hydrated = true;
	});

	/** The index, or null when nothing has been built yet: then the page states the command. */
	const index = $derived((data.index as ReviewIndex | null) ?? null);
	const notes = $derived((data.notes as Record<string, number> | null) ?? {});
	const editions = $derived(index?.editions ?? []);
	const frames = $derived(
		[...new Set(editions.flatMap((edition) => Object.keys(edition.pages)))].sort()
	);
	const totals = $derived({
		pages: editions.reduce(
			(sum: number, edition) =>
				(sum +
					Object.values(edition.pages).reduce(
						(added: number, count) => added + (count ?? 0),
						0
					)),
			0
		),
		findings: editions.reduce((sum: number, edition) => sum + edition.findings, 0),
		private: editions.filter((edition) => edition.private).length,
		refused: editions.filter((edition) => edition.refusal !== null).length
	});
</script>

<svelte:head>
	<title>Curated edition — review station</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="station" data-hydrated={hydrated}>
	<header class="head">
		<div>
			<h1>The review station</h1>
			<p class="says">
				Every page the composer built, the reasons it put each item there, and the findings
				it recorded. This is where the paper is judged, and where every composer change is
				read.
			</p>
		</div>
		{#if index}
			<dl class="totals">
				<div><dt>Editions</dt><dd>{editions.length}</dd></div>
				<div><dt>Private</dt><dd data-private={totals.private}>{totals.private}</dd></div>
				<div><dt>Pages</dt><dd>{totals.pages}</dd></div>
				<div><dt>Findings</dt><dd>{totals.findings}</dd></div>
				<div><dt>Refused</dt><dd data-refused={totals.refused}>{totals.refused}</dd></div>
			</dl>
		{/if}
	</header>

	{#if !index}
		<section class="empty" data-empty>
			<h2>Nothing has been composed yet</h2>
			<p>
				One command builds every bundle — the seven fixture editions and, when the corpus is
				here, each private day — into <code>{data.source}</code>:
			</p>
			<pre><code>{data.hint}</code></pre>
			<p class="muted">Then reload this page. Nothing it writes is committed.</p>
		</section>
	{:else}
		<p class="stamp" data-built={data.index?.built_at ?? 'unknown'}>
			Built {builtWhen(data.index)}. A bundle older than the code it shows is a picture of
			another tree: rebuild before judging a change.
		</p>
		<p class="source">
			Reading <code>{data.source}</code>. Rebuild these bundles with
			<code>{data.hint}</code> after a composer or style change. The private days carry real
			sources’ text and are never committed.
		</p>

		<table>
			<thead>
				<tr>
					<th scope="col">Edition</th>
					<th scope="col">Date</th>
					{#each frames as frame (frame)}
						<th scope="col" class="number">{frame} pages</th>
					{/each}
					<th scope="col" class="number">Badness</th>
					<th scope="col" class="number" title="every finding in both frames">Findings</th>
					<th scope="col" class="number">Your notes</th>
					<th scope="col">Critic</th>
					<th scope="col">State</th>
				</tr>
			</thead>
			<tbody>
				{#each editions as edition (edition.edition_id)}
					<tr
						data-edition={edition.edition_id}
						data-private={edition.private ? 'true' : 'false'}
						data-refused={edition.refusal !== null}
					>
						<th scope="row">
							<a href={`/dev/curated/review/${edition.edition_id}`}>{edition.label}</a>
							<span class="id">{edition.edition_id}</span>
							{#if edition.private}
								<span
									class="private"
									title="a captured day from a real account: its text is never committed"
									>private</span
								>
							{/if}
						</th>
						<td class="date">{edition.date}</td>
						{#each frames as frame (frame)}
							<td class="number">{edition.pages[frame] ?? '—'}</td>
						{/each}
						<td class="number">{badness(edition.badness)}</td>
						<td class="number" data-findings={edition.findings}>{edition.findings}</td>
						<td class="number" data-notes={notes[edition.edition_id] ?? 0}>
							{notes[edition.edition_id] ?? 0}
						</td>
						<td class="critic" data-critic={edition.critic}>{edition.critic}</td>
						<td class="state">
							{#if edition.refusal}
								<span class="refused" title={edition.refusal}>refused</span>
								<span class="reason">{edition.refusal}</span>
							{:else}
								<span class="ready">composed</span>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

<style>
	.station {
		position: fixed;
		inset: 0;
		z-index: 1000;
		overflow-y: auto;
		padding: 32px clamp(16px, 4vw, 56px) 48px;
		background: #131615;
		color: #d9dbd7;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
		font-size: 13px;
		line-height: 20px;
	}
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 24px;
		margin-bottom: 18px;
	}
	h1 {
		margin: 0 0 6px;
		font-size: 23px;
		line-height: 30px;
		font-weight: 600;
		color: #f4f3f0;
		letter-spacing: -0.01em;
	}
	.says {
		max-width: 62ch;
		margin: 0;
		color: #9aa3a0;
	}
	.totals {
		display: flex;
		gap: 22px;
		margin: 0;
	}
	.totals dt {
		font-size: 10px;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: #79837d;
	}
	.totals dd {
		margin: 0;
		font-size: 19px;
		line-height: 24px;
		color: #f4f3f0;
		font-variant-numeric: tabular-nums;
	}
	.totals dd[data-refused]:not([data-refused='0']) {
		color: #e0a05a;
	}
	.source {
		margin: 0 0 22px;
		color: #79837d;
		font-size: 11px;
		line-height: 17px;
	}
	.empty {
		max-width: 620px;
		margin-top: 32px;
		padding: 22px 24px;
		border: 1px solid #333937;
		border-radius: 4px;
		background: #181c1b;
	}
	.empty h2 {
		margin: 0 0 8px;
		font-size: 15px;
		color: #eef0ec;
	}
	.empty p {
		margin: 0 0 10px;
		color: #9aa3a0;
	}
	.empty pre {
		margin: 0 0 12px;
		padding: 10px 12px;
		border-radius: 3px;
		background: #101312;
		color: #cdd4ce;
		overflow-x: auto;
	}
	.empty pre code {
		font-size: 12px;
	}
	.private {
		display: inline-block;
		margin-left: 6px;
		padding: 0 6px;
		border: 1px solid #4a3b26;
		border-radius: 999px;
		color: #d8a05a;
		font-size: 9px;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		vertical-align: 1px;
	}
	code {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 11px;
		color: #b9c1ba;
	}
	table {
		width: 100%;
		border-collapse: collapse;
	}
	th,
	td {
		padding: 9px 12px 9px 0;
		text-align: left;
		vertical-align: top;
		border-bottom: 1px solid #262b29;
	}
	thead th {
		font-size: 10px;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		font-weight: 600;
		color: #79837d;
		border-bottom-color: #333937;
	}
	.number {
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	tbody tr:hover {
		background: #181c1b;
	}
	tbody th {
		font-weight: 500;
	}
	tbody th a {
		display: block;
		color: #eef0ec;
		text-decoration: none;
		border-bottom: 1px solid transparent;
	}
	tbody th a:hover,
	tbody th a:focus-visible {
		border-bottom-color: #6b7a72;
	}
	.id {
		display: block;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 10px;
		color: #6f7973;
	}
	.date {
		color: #9aa3a0;
	}
	.critic {
		color: #79837d;
	}
	.ready {
		color: #7f9c86;
	}
	.refused {
		color: #e0a05a;
	}
	.reason {
		display: block;
		max-width: 46ch;
		color: #a99a84;
		font-size: 11px;
		line-height: 16px;
	}
	.empty {
		color: #79837d;
		padding-top: 20px;
	}
</style>
