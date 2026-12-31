<script lang="ts">
	import { page } from '$app/state';

	const missing = $derived(page.status === 404);
	const title = $derived(missing ? 'Page not found' : 'Something went wrong');
	const message = $derived(
		page.error?.message && page.error.message !== 'Not Found'
			? page.error.message
			: missing
				? 'That page is not on the shelf.'
				: 'The page could not be loaded. Try again.'
	);
</script>

<svelte:head>
	<title>{title} · The Daily Tea</title>
	<meta name="description" content={title} />
</svelte:head>

<main class="error-desk">
	<p class="code">{page.status}</p>
	<h1>{title}</h1>
	<p class="note">{message}</p>
	<a class="back" href="/home">Back to your newsstand</a>
</main>

<style>
	.error-desk {
		display: grid;
		gap: 0.75rem;
		justify-items: center;
		max-width: 34rem;
		margin: 0 auto;
		padding: 2rem 1.5rem 4rem;
		text-align: center;
		color: var(--ink, #2a1a10);
	}
	.code {
		margin: 0;
		font: 600 0.75rem/1 system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--muted, #6b5e52);
	}
	h1 {
		margin: 0;
		font: 700 clamp(1.75rem, 4vw, 2.5rem) / 1.15 'TDT Playfair', Georgia, serif;
	}
	.note {
		margin: 0;
		font: 400 1rem/1.5 'TDT Source Serif 4', Georgia, serif;
	}
	.back {
		margin-top: 0.5rem;
		padding: 0.5rem 1rem;
		border: 1px solid currentColor;
		border-radius: 999px;
		color: inherit;
		font: 600 0.8125rem/1 system-ui, sans-serif;
		letter-spacing: 0.04em;
		text-decoration: none;
	}
	.back:hover,
	.back:focus-visible {
		background: color-mix(in srgb, currentColor 8%, transparent);
	}
	.back:focus-visible {
		outline: 2px solid currentColor;
		outline-offset: 2px;
	}
</style>
