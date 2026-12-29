<script lang="ts">
	import { recipeRecordedWord, scopeWords, type ReplayReceiptView } from './replayLab';

	interface Props {
		receipt: ReplayReceiptView;
	}

	let { receipt }: Props = $props();
	const recipeWord = $derived(recipeRecordedWord(receipt));
</script>

<section
	class="replay-card"
	data-replay-level={receipt.level}
	data-receipt-status={receipt.status}
	aria-label={receipt.heading}
>
	<h2 class="card-title">{receipt.heading}</h2>
	<p class="card-status" data-status-word={receipt.status}>
		<strong>{receipt.statusWord}</strong>
	</p>
	<dl class="card-facts">
		<div class="fact">
			<dt>Complete</dt>
			<dd data-complete={receipt.complete}>{receipt.complete ? 'Complete' : 'Incomplete'}</dd>
		</div>
		{#if receipt.identityDigestPrefix}
			<div class="fact">
				<dt>Identity</dt>
				<dd><code class="digest">{receipt.identityDigestPrefix}</code></dd>
			</div>
		{/if}
		<div class="fact">
			<dt>Recipe</dt>
			<dd data-recipe-recorded={receipt.local ? 'unknown' : receipt.recipeRecorded}>{recipeWord}</dd>
		</div>
	</dl>
	{#if receipt.scope}
		<p class="card-scope" data-scope-facts>{scopeWords(receipt.scope)}</p>
	{/if}

	{#if receipt.reasons.length > 0}
		<ul class="card-reasons" aria-label="{receipt.heading} reasons">
			{#each receipt.reasons as reason, index (index)}
				<li class="reason" data-reason-code={reason.code} data-reason-kind={reason.kind}>
					<span class="reason-label">{reason.label}</span>
					{#if reason.params}
						<span class="reason-params">{reason.params}</span>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}

	{#if receipt.checks.length > 0 || receipt.stages.length > 0}
		<details class="receipt-details">
			<summary>Checks and stages</summary>
			{#if receipt.checks.length > 0}
				<p class="subhead">Checks</p>
				<ol class="step-list">
					{#each receipt.checks as check (check.name)}
						<li data-check-name={check.name} data-check-state={check.state}>
							<span>{check.name}</span>
							<span class="step-state">{check.state}</span>
						</li>
					{/each}
				</ol>
			{/if}
			{#if receipt.stages.length > 0}
				<p class="subhead">Stages</p>
				<ol class="step-list">
					{#each receipt.stages as stage (stage.name)}
						<li data-stage-name={stage.name} data-stage-state={stage.state}>
							<span>{stage.name}</span>
							<span class="step-state">{stage.state}</span>
						</li>
					{/each}
				</ol>
			{/if}
		</details>
	{/if}
</section>

<style>
	.replay-card {
		margin: 0;
		padding: 1rem 1.1rem;
		border: 1px solid var(--rule);
		border-radius: 4px;
		background: var(--paper);
		color: var(--ink);
		font-size: 13px;
		line-height: 1.55;
	}
	.card-title {
		margin: 0;
		font-size: 12px;
		font-weight: 700;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.card-status {
		margin: 0.45rem 0 0;
		font-size: 17px;
	}
	.card-facts {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
		gap: 0.35rem 1rem;
		margin: 0.75rem 0 0;
	}
	.fact {
		display: flex;
		flex-direction: column;
		gap: 0.05rem;
	}
	.fact dt {
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.fact dd {
		margin: 0;
		color: var(--ink-soft);
	}
	.digest {
		font-size: 0.92em;
		overflow-wrap: anywhere;
	}
	.card-scope {
		margin: 0.6rem 0 0;
		color: var(--ink-soft);
		font-size: 12px;
	}
	.card-reasons {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin: 0.75rem 0 0;
		padding: 0;
		list-style: none;
	}
	.reason {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0 0.35rem;
		padding: 0.12rem 0.45rem;
		border: 1px solid var(--rule);
		border-radius: 2px;
		font-size: 0.85em;
	}
	.reason-params {
		color: var(--muted);
		font-size: 0.92em;
	}
	.receipt-details {
		margin-top: 0.75rem;
	}
	.receipt-details summary {
		cursor: pointer;
		font-size: 11px;
		letter-spacing: 0.08em;
	}
	.receipt-details summary:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.subhead {
		margin: 0.55rem 0 0.2rem;
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.step-list {
		margin: 0;
		padding: 0;
		list-style: none;
		columns: 2;
		column-gap: 1rem;
		font-size: 11px;
	}
	.step-list li {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.step-state {
		color: var(--muted);
	}
	@media (max-width: 420px) {
		.step-list {
			columns: 1;
		}
	}
	@media print {
		.replay-card {
			break-inside: avoid;
		}
		.receipt-details {
			display: none;
		}
	}
</style>
