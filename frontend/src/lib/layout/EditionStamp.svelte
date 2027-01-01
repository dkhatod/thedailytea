<script lang="ts">
	import { formatClock } from './format';
	import {
		STAMP_ARTIFACT_WORDS,
		type EditionStampHeader,
		type EditionStampView
	} from './editionStamp';

	interface Props {
		stamp?: EditionStampView | null;
		header?: EditionStampHeader | null;
		compact?: boolean;
	}

	let { stamp = null, header = null, compact = false }: Props = $props();

	const composed = $derived(
		header
			? `${formatClock(header.composedAt, header.timezone)}${header.timezone === 'UTC' ? ' UTC' : ''}`
			: ''
	);
</script>

{#if stamp}
	<section
		class="edition-stamp"
		class:is-compact={compact}
		aria-label="Edition check"
		data-stamp-status={stamp.status}
		data-stamp-compact={compact ? 'true' : undefined}
	>
		<div class="stamp-head">
			{#if !compact}
				<h2 class="stamp-title">Edition check</h2>
			{/if}
			{#if header}
				<p class="stamp-edition">
					{#if !compact}{header.paperName} · {/if}No. {header.number} · {header.localDate}
				</p>
			{/if}
		</div>

		<p class="stamp-artifact" data-artifact-status={stamp.status}>
			<span class="stamp-key">Stored pages</span>
			<strong>{STAMP_ARTIFACT_WORDS[stamp.status]}</strong>
		</p>

		<p class="stamp-meta">
			<span class="stamp-key">Render check</span>
			<span data-stamp-complete={stamp.complete}>{stamp.complete ? 'Complete' : 'Incomplete'}</span>
			{#if stamp.identityDigestPrefix}
				<span class="stamp-sep" aria-hidden="true">·</span>
				<span class="stamp-key">Identity</span>
				<code class="stamp-digest">{stamp.identityDigestPrefix}</code>
			{/if}
		</p>

		{#if stamp.local}
			<p class="stamp-recipe" data-recipe-recorded="unknown">
				<span class="stamp-key">Recipe</span>
				<strong>Not checked</strong>
			</p>
		{:else}
			<p class="stamp-recipe" data-recipe-recorded={stamp.recipeRecorded}>
				<span class="stamp-key">Recipe</span>
				<strong>{stamp.recipeRecorded ? 'Recorded' : 'Not recorded'}</strong>
			</p>
		{/if}

		{#if !compact && header}
			<p class="stamp-origin">
				Composed at {composed}{#if header.composerVersion} · {header.composerVersion}{/if}
			</p>
		{/if}

		{#if stamp.reasons.length > 0}
			<ul class="stamp-reasons" aria-label="Edition check reasons">
				{#each stamp.reasons as reason, index (index)}
					<li
						class="stamp-reason"
						data-reason-code={reason.code}
						data-reason-kind={reason.kind}
					>
						<span class="stamp-reason-label">{reason.label}</span>
						{#if reason.params}
							<span class="stamp-reason-params">{reason.params}</span>
						{/if}
					</li>
				{/each}
			</ul>
		{/if}

		{#if !compact && (stamp.checks.length > 0 || stamp.stages.length > 0)}
			<details class="stamp-details">
				<summary>Checks and stages</summary>
				{#if stamp.checks.length > 0}
					<p class="stamp-subhead">Checks</p>
					<ol class="stamp-list stamp-checks">
						{#each stamp.checks as check (check.name)}
							<li data-check-name={check.name} data-check-state={check.state}>
								<span>{check.name}</span>
								<span>{check.state}</span>
							</li>
						{/each}
					</ol>
				{/if}
				{#if stamp.stages.length > 0}
					<p class="stamp-subhead">Stages</p>
					<ol class="stamp-list stamp-stages">
						{#each stamp.stages as stage (stage.name)}
							<li data-stage-name={stage.name} data-stage-state={stage.state}>
								<span>{stage.name}</span>
								<span>{stage.state}</span>
							</li>
						{/each}
					</ol>
				{/if}
			</details>
		{/if}
	</section>
{/if}

<style>
	.edition-stamp {
		margin: 1.25rem 0;
		padding: 0.9rem 0 0.15rem;
		border-top: 1px solid var(--rule-strong);
		color: var(--ink);
		font-size: 13px;
		line-height: 1.55;
	}
	.edition-stamp.is-compact {
		margin: 0.5rem 0 0;
		padding: 0.5rem 0 0;
		font-size: 11px;
		line-height: 1.45;
	}
	.stamp-head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.25rem 0.75rem;
	}
	.stamp-title {
		margin: 0;
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.25em;
		text-transform: uppercase;
	}
	.stamp-edition {
		margin: 0;
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.stamp-artifact,
	.stamp-meta,
	.stamp-recipe,
	.stamp-origin {
		margin: 0.35rem 0 0;
	}
	.stamp-key {
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.stamp-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0 0.4rem;
		color: var(--ink-soft);
	}
	.stamp-sep {
		color: var(--muted);
	}
	.stamp-digest {
		font-size: 0.92em;
		overflow-wrap: anywhere;
	}
	.stamp-origin {
		color: var(--ink-soft);
	}
	.stamp-reasons {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin: 0.6rem 0 0;
		padding: 0;
		list-style: none;
	}
	.stamp-reason {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0 0.35rem;
		padding: 0.12rem 0.45rem;
		border: 1px solid var(--rule);
		border-radius: 2px;
		font-size: 0.85em;
	}
	.stamp-reason-params {
		color: var(--muted);
		font-size: 0.92em;
	}
	.stamp-details {
		margin-top: 0.65rem;
	}
	.stamp-details summary {
		cursor: pointer;
		font-size: 11px;
		letter-spacing: 0.08em;
	}
	.stamp-details summary:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.stamp-subhead {
		margin: 0.55rem 0 0.2rem;
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.stamp-list {
		margin: 0;
		padding: 0;
		list-style: none;
		columns: 2;
		column-gap: 1rem;
		font-size: 11px;
	}
	.stamp-list li {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.stamp-list li span:last-child {
		color: var(--muted);
	}
	@media (max-width: 420px) {
		.stamp-list {
			columns: 1;
		}
	}
	@media print {
		.edition-stamp {
			margin: 0.35rem 0 0;
			break-inside: avoid;
		}
		.stamp-details {
			display: none;
		}
	}
</style>
