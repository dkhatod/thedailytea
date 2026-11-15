<script lang="ts">
	/**
	 * The reference beside the engine: the approved mockup, `edition.html`, in a frame,
	 * opened on the same edition and the same page (DK0375).
	 *
	 * The mockup reads `?edition=<key>&page=<n>` itself (a few lines at the end of its
	 * script), so the station hands it a URL and nothing else. A private day has no
	 * reference — the mockup holds the seven fixture editions only — and the panel says so
	 * rather than showing someone else's day.
	 */
	import { referenceKey, type ReviewBundle } from './bundle';

	interface Props {
		bundle: ReviewBundle;
		pageN: number;
		open: boolean;
		ontoggle: () => void;
	}

	let { bundle, pageN, open, ontoggle }: Props = $props();

	const BASE = '/dev/curated/review/reference/docs/mockups/curated-edition/edition.html';
	const key = $derived(referenceKey(bundle.edition_id));
	const source = $derived(
		key === null ? '' : `${BASE}?edition=${encodeURIComponent(key)}&page=${pageN}`
	);
</script>

{#if open}
	<section class="reference" aria-label="The reference mockup">
		<header>
			<h2>The reference</h2>
			{#if key === null}
				<p class="warn">
					{bundle.label} is a private day: the mockup holds only the fixture editions, so
					there is nothing to compare it with.
				</p>
			{:else}
				<p>
					<code>docs/mockups/curated-edition/edition.html</code> — the layout procedure the
					owner approved in direction, served untouched, opened at
					<code>{key}</code> page {pageN}.
				</p>
			{/if}
			<button type="button" class="close" onclick={ontoggle}>Hide the reference</button>
		</header>
		{#if key !== null}
			<iframe
				src={source}
				title="The reference mockup, edition.html"
				data-edition={key}
				data-page={pageN}
			></iframe>
		{/if}
	</section>
{/if}

<style>
	.reference {
		width: 46%;
		min-width: 420px;
		flex: none;
		display: flex;
		flex-direction: column;
		background: #151817;
		border-left: 1px solid #2c302e;
	}
	header {
		padding: 14px 18px 12px;
		border-bottom: 1px solid #2c302e;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
		color: #9aa3a0;
		font-size: 11px;
		line-height: 17px;
	}
	h2 {
		margin: 0 0 4px;
		font-size: 11px;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		color: #e8e6e1;
	}
	p {
		margin: 0 0 8px;
	}
	code {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		color: #c9cfc9;
	}
	.warn {
		color: #d8a05a;
	}
	.close {
		padding: 4px 10px;
		border: 1px solid #39403c;
		border-radius: 3px;
		background: #222725;
		color: #d9dbd7;
		font: inherit;
		cursor: pointer;
	}
	.close:hover,
	.close:focus-visible {
		border-color: #5b6b63;
		color: #fff;
	}
	iframe {
		flex: 1;
		width: 100%;
		border: 0;
		background: #f2eee4;
	}

	/* A narrow screen cannot put the mockup beside the page: it goes under it, and
	   keeps enough height to read the comparison rather than squeeze it. */
	@media (max-width: 1000px) {
		.reference {
			width: 100%;
			min-width: 0;
		}
		iframe {
			flex: none;
			height: 62vh;
		}
	}
</style>
