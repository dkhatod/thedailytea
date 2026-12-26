<script lang="ts">
	/**
	 * One credit line: every stated source credit once, a safe external link when a URL is
	 * stated, otherwise the text alone. Svelte escapes the text; no HTML is trusted.
	 */
	import { safeCreditUrl, uniqueCredits, type Credit } from './credits';

	interface Props {
		credits?: readonly Credit[];
		compact?: boolean;
	}

	let { credits = [], compact = false }: Props = $props();
	const rows = $derived(uniqueCredits(credits));
</script>

{#if rows.length > 0}
	<div class="credit-line" class:credit-line--compact={compact} data-credit-line>
		{#each rows as credit, index (credit.text + '\u0000' + (credit.url ?? ''))}
			{#if index > 0}<span aria-hidden="true"> · </span>{/if}
			{#if safeCreditUrl(credit.url)}
				<a
					class="credit-line__link"
					href={safeCreditUrl(credit.url)}
					target="_blank"
					rel="noopener noreferrer"
				>{credit.text}</a>
			{:else}
				<span class="credit-line__text">{credit.text}</span>
			{/if}
		{/each}
	</div>
{/if}

<style>
	.credit-line {
		margin: 0.75rem 0 0;
		color: var(--muted, inherit);
		font-size: 11px;
		line-height: 1.5;
		letter-spacing: 0.02em;
	}
	.credit-line--compact {
		margin: 0;
		font-size: 10.5px;
	}
	.credit-line__link {
		color: inherit;
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.credit-line__link:focus-visible {
		outline: 2px solid currentColor;
		outline-offset: 2px;
	}
</style>
