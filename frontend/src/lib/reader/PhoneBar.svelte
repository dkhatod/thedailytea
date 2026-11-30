<script lang="ts">
	/**
	 * The phone's own chrome: one 48 px bar (`docs/mockups/curated-edition/phone-reader-chrome.html`).
	 *
	 * Left answers *where am I* — the paper's name, which opens the contents sheet. Centre answers
	 * *how far in* — `page 5 of 19`, centred in the usable width and tabular so the count does not
	 * shift as it changes. Right answers *how big* — Aa, in a 44 × 44 target.
	 *
	 * This is the phone's whole fixed chrome. The wide frames keep `ReaderBar`: a strip of page chips,
	 * a mode switch and a zoom ladder are a desktop's tools, and on a phone they cost 58 px and still
	 * never say how long the paper is. One component, one job: render the bar, and hand back the two
	 * presses it offers.
	 *
	 * The count is the plan's own page count, so it is the number of pages the paper really prints.
	 * `hidden` is the scroll state: the page's top air clears the bar by 12 px at rest, so hiding it
	 * moves no word.
	 */
	interface Props {
		paperName: string;
		/** The page the reader is on, 1-based. */
		pageNo: number;
		/** How many pages this composition prints, so the count is never a guess. */
		pageCount: number;
		/** Scrolled away: the bar leaves, and the page keeps its air. */
		hidden?: boolean;
		/** Present when the edition has a contents page to open. */
		onContents?: (() => void) | null;
		onSize: () => void;
	}

	let { paperName, pageNo, pageCount, hidden = false, onContents = null, onSize }: Props = $props();
</script>

<header class="phone-bar" data-hidden={hidden ? '1' : '0'} aria-label="Reader controls">
	{#if onContents}
		<button type="button" class="name" aria-label="Contents" onclick={onContents}>
			<svg viewBox="0 0 16 12" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6">
				<path d="M0 1h16M0 6h16M0 11h16" />
			</svg>
			<span>{paperName}</span>
		</button>
	{:else}
		<span class="name name--still">{paperName}</span>
	{/if}

	<output class="count" aria-label="Page {pageNo} of {pageCount}">{pageNo} of {pageCount}</output>

	<button type="button" class="aa" aria-label="Text size" title="Text size" onclick={onSize}>Aa</button>
</header>

<style>
	.phone-bar {
		position: relative;
		height: 48px;
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 0 12px;
		background: var(--chrome, #1a1e1b);
		color: #dbd6c9;
		border-bottom: 1px solid rgb(255 255 255 / 0.08);
		transition: transform 200ms cubic-bezier(0.23, 1, 0.32, 1);
		will-change: transform;
	}
	.phone-bar[data-hidden='1'] {
		transform: translateY(-105%);
	}
	.name {
		display: flex;
		align-items: center;
		gap: 8px;
		min-height: 44px;
		padding: 0 2px;
		background: none;
		border: 0;
		border-radius: 2px;
		color: #f2ede0;
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 14.5px;
		font-weight: 600;
		line-height: 1;
		white-space: nowrap;
		cursor: pointer;
	}
	.name svg {
		width: 15px;
		height: 11px;
		flex: none;
		opacity: 0.8;
	}
	.name:hover {
		color: #fff;
	}
	.name--still {
		cursor: default;
	}
	/* Centred in the usable width, not pushed by the name's length: the count is the paper's
	   position and it must sit where the eye finds it on every page. */
	.count {
		position: absolute;
		left: 52px;
		right: 52px;
		text-align: center;
		font-family: 'curated-newsreader-400-opsz16', Georgia, serif;
		font-size: 12.5px;
		line-height: 1;
		color: #aaa596;
		font-variant-numeric: tabular-nums lining-nums;
		white-space: nowrap;
		pointer-events: none;
	}
	.aa {
		margin-left: auto;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 44px;
		height: 44px;
		padding: 0;
		background: none;
		border: 1px solid #3d443c;
		border-radius: 2px;
		color: #dbd6c9;
		font-family: 'curated-fraunces-600-opsz44', Georgia, serif;
		font-size: 14px;
		font-weight: 600;
		line-height: 1;
		cursor: pointer;
	}
	.aa:hover {
		color: #fff;
		border-color: #8d8a7d;
	}
	.name:focus-visible,
	.aa:focus-visible {
		outline: 2px solid #e0b26a;
		outline-offset: 2px;
	}
	@media (prefers-reduced-motion: reduce) {
		.phone-bar {
			transition: none;
		}
	}
</style>
