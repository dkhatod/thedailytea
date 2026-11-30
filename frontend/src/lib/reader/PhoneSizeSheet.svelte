<script lang="ts">
	/**
	 * The phone's text-size sheet (`docs/mockups/curated-edition/phone-reader-chrome.html` §4a).
	 *
	 * Three steps, 16 / 17 / 20 px of body text. Each step is a composition of the paper at
	 * that size, so each states its own page count — and a step this paper does not hold says
	 * so before the reader chooses it, rather than turning the paper at a size nobody composed.
	 *
	 * One job: present the steps and hand back the one the reader picked. It measures nothing,
	 * loads nothing, and decides nothing.
	 */
	import { PHONE_STEP_BODY_PX, type PhoneStep } from './settings';

	interface Props {
		/** The step the paper is drawn at. */
		current: PhoneStep;
		/** The step being composed, if any, so the sheet can say what is happening. */
		pending?: PhoneStep | null;
		/** How many pages each step prints, when this paper holds it. */
		pages?: Partial<Record<PhoneStep, number>>;
		/** What the last choice could not do, in one sentence. */
		notice?: string | null;
		onPick: (step: PhoneStep) => void;
		onClose: () => void;
	}

	let { current, pending = null, pages = {}, notice = null, onPick, onClose }: Props = $props();

	/** The step's body size is the token's; the line the type sets is stated beside it. */
	const STEPS: { id: PhoneStep; label: string; line: string }[] = [
		{ id: 's', label: 'Small', line: `Body ${PHONE_STEP_BODY_PX.s} px · line 25 px` },
		{ id: 'm', label: 'Default', line: `Body ${PHONE_STEP_BODY_PX.m} px · line 27 px` },
		{ id: 'l', label: 'Large', line: `Body ${PHONE_STEP_BODY_PX.l} px · line 31 px` }
	];

	const pageWord = (n: number) => `${n} ${n === 1 ? 'page' : 'pages'}`;
</script>

<div class="ov" role="presentation">
	<button class="scrim" type="button" aria-label="Close text size" onclick={onClose}></button>
	<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="size-title">
		<div class="sh">
			<b id="size-title">Text size</b>
			<button type="button" class="close" onclick={onClose}>Close</button>
		</div>
		<p class="sub">The paper composes again at the size you read at. Same words, same minutes.</p>
		<div class="seg">
			{#each STEPS as step (step.id)}
				{@const count = pages[step.id]}
				<button
					type="button"
					aria-pressed={current === step.id}
					disabled={pending !== null}
					onclick={() => onPick(step.id)}
				>
					<span class="label">{step.label}</span>
					<small>{step.line}</small>
					<span class="pages">
						{#if pending === step.id}
							Composing…
						{:else if count !== undefined}
							{pageWord(count)}
						{:else if current === step.id}
							Current size
						{:else}
							Not composed yet
						{/if}
					</span>
				</button>
			{/each}
		</div>
		<p class="note">
			You stay in the paragraph you were reading: the step lands on the page that holds it, not on the same page number.
		</p>
		{#if notice}
			<p class="notice" role="status">{notice}</p>
		{/if}
	</div>
</div>

<style>
	.ov {
		position: fixed;
		inset: auto 0 0 0;
		z-index: 60;
		display: flex;
		align-items: flex-end;
	}
	.scrim {
		position: fixed;
		inset: 0;
		background: rgb(18 22 14 / 0.76);
		border: 0;
		padding: 0;
	}
	.sheet {
		position: relative;
		width: 100%;
		background: var(--paper, #f2eee4);
		color: var(--ink, #1b221f);
		box-shadow: 0 -18px 50px -20px rgb(0 0 0 / 0.8);
		padding: 16px 18px calc(18px + env(safe-area-inset-bottom));
		display: flex;
		flex-direction: column;
		gap: 12px;
		animation: up 200ms cubic-bezier(0.23, 1, 0.32, 1);
	}
	@keyframes up {
		from {
			transform: translateY(16px);
			opacity: 0;
		}
		to {
			transform: none;
			opacity: 1;
		}
	}
	.sh {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
	}
	.sh b {
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 20px;
		line-height: 1.1;
		font-weight: 600;
	}
	.close {
		min-height: 44px;
		background: none;
		border: 0;
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 12.5px;
		font-weight: 600;
		color: rgb(27 34 31 / 0.66);
		cursor: pointer;
	}
	.sub,
	.note {
		margin: 0;
		font-family: 'curated-newsreader-400-opsz16', Georgia, serif;
		font-size: 13px;
		line-height: 1.4;
		color: rgb(27 34 31 / 0.68);
	}
	.note {
		font-size: 12.5px;
		line-height: 1.45;
		color: rgb(27 34 31 / 0.62);
	}
	.seg {
		display: flex;
		flex-direction: column;
		border-top: 1px solid rgb(27 34 31 / 0.14);
	}
	.seg button {
		display: grid;
		grid-template-columns: 1fr auto;
		gap: 2px 10px;
		align-items: baseline;
		min-height: 48px;
		padding: 11px 2px;
		background: none;
		border: 0;
		border-bottom: 1px solid rgb(27 34 31 / 0.14);
		text-align: left;
		color: inherit;
		cursor: pointer;
	}
	.seg button:disabled {
		cursor: progress;
	}
	.label {
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 15px;
		font-weight: 600;
		line-height: 1.2;
	}
	small {
		grid-column: 1;
		font-family: 'curated-newsreader-400-opsz16', Georgia, serif;
		font-size: 12.5px;
		line-height: 1.3;
		color: rgb(27 34 31 / 0.66);
	}
	.pages {
		grid-row: 1 / span 2;
		grid-column: 2;
		align-self: center;
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 13.5px;
		line-height: 1.2;
		color: #876223;
		font-variant-numeric: lining-nums;
		text-align: right;
	}
	.seg button[aria-pressed='true'] {
		background: var(--stock, #31423a);
		color: var(--chalk, #efe9db);
		padding-left: 10px;
		padding-right: 10px;
	}
	.seg button[aria-pressed='true'] small,
	.seg button[aria-pressed='true'] .pages {
		color: var(--chalk, #efe9db);
	}
	.notice {
		margin: 0;
		font-family: 'curated-newsreader-400-opsz16', Georgia, serif;
		font-size: 13px;
		line-height: 1.4;
		color: #8a3a2c;
	}
	.close:focus-visible,
	.seg button:focus-visible {
		outline: 2px solid #876223;
		outline-offset: 2px;
	}
	@media (prefers-reduced-motion: reduce) {
		.sheet {
			animation: none;
		}
	}
</style>
