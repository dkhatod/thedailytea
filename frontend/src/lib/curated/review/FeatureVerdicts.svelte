<script lang="ts">
	/**
	 * The owner's verdict on each feature the editor chose (TASK-DK0373, plan §8.0).
	 *
	 * He reads an edition and answers, one tap per feature, whether he would have featured it:
	 * `right-to-feature` or `would-not-have`. Tapping the answer he already gave takes it back.
	 * The station is the only place this is asked, because the question is about the editor's
	 * choice, not about the paper a reader holds.
	 *
	 * The component draws and reports; the edition page owns the save (one owner for async
	 * state, frontend/AGENTS.md), so both the side panel and the inspector write the same file.
	 * Buttons are native, so Tab and Enter/Space work, and the pressed answer is stated in
	 * words beside the title as well as by `aria-pressed`.
	 */
	import type { FeatureVerdict, Verdict } from './verdicts';

	export interface VerdictFeature {
		item_id: string;
		title: string;
		lead?: boolean;
		mode?: string;
	}

	interface Props {
		features: VerdictFeature[];
		verdicts: Record<string, FeatureVerdict>;
		onsave: (itemId: string, verdict: Verdict | null) => void;
		heading: string;
		empty: string;
		busy?: Record<string, boolean>;
	}

	let { features, verdicts, onsave, heading, empty, busy = {} }: Props = $props();

	const ANSWERS: Array<{ verdict: Verdict; words: string; short: string }> = [
		{ verdict: 'right-to-feature', words: 'Right to feature', short: 'right to feature' },
		{ verdict: 'would-not-have', words: 'Would not have', short: 'would not have' }
	];

	/** The answer he taps again is the one he takes back: a verdict is not a thread. */
	function tap(itemId: string, verdict: Verdict) {
		onsave(itemId, verdicts[itemId]?.verdict === verdict ? null : verdict);
	}

	function when(iso: string): string {
		const at = new Date(iso);
		return Number.isNaN(at.valueOf())
			? ''
			: at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
	}
</script>

<section class="verdicts" aria-label={heading} data-verdicts>
	<h2>{heading}</h2>
	{#if features.length === 0}
		<p class="muted">{empty}</p>
	{:else}
		<ul>
			{#each features as feature (feature.item_id)}
				{@const answer = verdicts[feature.item_id] ?? null}
				<li data-feature={feature.item_id} data-verdict={answer?.verdict ?? 'none'}>
					<p class="what">
						<span class="title">{feature.title}</span>
						{#if feature.lead}<span class="lead">lead</span>{/if}
						{#if feature.mode}<span class="mode">{feature.mode}</span>{/if}
					</p>
					<div class="answers" role="group" aria-label={`Was ${feature.title} right to feature?`}>
						{#each ANSWERS as answer_ (answer_.verdict)}
							<button
								type="button"
								aria-pressed={answer?.verdict === answer_.verdict}
								disabled={busy[feature.item_id] ?? false}
								data-answer={answer_.verdict}
								title={answer?.verdict === answer_.verdict
									? `Tap again to take back “${answer_.short}”`
									: `Say “${answer_.short}”`}
								onclick={() => tap(feature.item_id, answer_.verdict)}
							>
								{answer_.words}
							</button>
						{/each}
					</div>
					{#if answer}
						<p class="said">
							{answer.verdict === 'right-to-feature' ? 'right to feature' : 'would not have'}
							<span class="when">· {when(answer.at)}</span>
							<span class="undo">· tap again to take it back</span>
						</p>
					{:else}
						<p class="said muted">no answer yet</p>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}
</section>

<style>
	/* The station's chrome: small type, one line per feature, the answer stated twice - by the
	   pressed button and in words - so a glance and a screen reader both read it. */
	.verdicts {
		display: flex;
		flex-direction: column;
		gap: 10px;
		padding: 14px 16px;
		background: var(--surface, #fbfaf7);
		border: 1px solid var(--rule, #e6e2da);
		border-radius: 10px;
	}
	h2 {
		margin: 0;
		font-size: 12px;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ink-muted, #6b6459);
	}
	ul {
		display: flex;
		flex-direction: column;
		gap: 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	li {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding-top: 10px;
		border-top: 1px solid var(--rule, #eee9e0);
	}
	li:first-child {
		padding-top: 0;
		border-top: none;
	}
	.what {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 8px;
		margin: 0;
		font-size: 14px;
		line-height: 1.3;
		color: var(--ink, #1d1a16);
	}
	.lead,
	.mode {
		font-size: 11px;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ink-muted, #6b6459);
	}
	.answers {
		display: flex;
		gap: 8px;
	}
	button {
		font: inherit;
		font-size: 13px;
		padding: 6px 12px;
		min-height: 32px;
		border: 1px solid var(--rule-strong, #cdc6ba);
		border-radius: 999px;
		background: var(--paper, #fff);
		color: var(--ink, #1d1a16);
		cursor: pointer;
		transition: background-color 120ms ease, border-color 120ms ease;
	}
	button:hover:not(:disabled) {
		background: var(--wash, #f3efe7);
	}
	button[aria-pressed='true'] {
		background: var(--ink, #1d1a16);
		border-color: var(--ink, #1d1a16);
		color: var(--paper, #fff);
	}
	button:disabled {
		opacity: 0.6;
		cursor: progress;
	}
	button:focus-visible {
		outline: 2px solid var(--accent, #6d3b1f);
		outline-offset: 2px;
	}
	.said {
		margin: 0;
		font-size: 12px;
		color: var(--ink, #1d1a16);
	}
	.muted {
		color: var(--ink-muted, #6b6459);
	}
	.when,
	.undo {
		color: var(--ink-muted, #6b6459);
	}
	@media (prefers-reduced-motion: reduce) {
		button {
			transition: none;
		}
	}
</style>
