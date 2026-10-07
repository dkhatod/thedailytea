<script lang="ts">
	// Placeholder landing page. The real edition view arrives in sub-project 4
	// (§9, §14). Kept minimal on purpose: it proves the build, the print
	// stylesheet hook and the server-rendered shell work end to end.
</script>

<svelte:head>
	<title>The Daily Tea</title>
	<meta
		name="description"
		content="A finite, distraction-free newspaper composed on the schedule you set."
	/>
</svelte:head>

<main>
	<h1>The Daily Tea</h1>
	<p>A finite newspaper, composed on the schedule you set.</p>
	<p class="status">No editions yet.</p>
</main>

<style>
	main {
		max-width: 40rem;
		margin: 4rem auto;
		padding: 0 1.5rem;
		font-family: ui-serif, Georgia, serif;
	}

	/* A newspaper leads with the masthead, not a heading sized for emphasis. */
	h1 {
		font-size: clamp(2rem, 6vw, 3.5rem);
		letter-spacing: -0.02em;
		margin: 0 0 0.5rem;
	}

	.status {
		color: #666;
	}
</style>
