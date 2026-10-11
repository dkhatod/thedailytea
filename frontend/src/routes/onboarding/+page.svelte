<script lang="ts">
	import AuthCard from '#lib/AuthCard.svelte';
</script>

<svelte:head>
	<title>Welcome · The Daily Tea</title>
</svelte:head>

<AuthCard title="Welcome">
	<p class="text-center text-neutral-600">Your account is ready. Onboarding is coming soon.</p>

	{#snippet footer()}
		Placeholder page
	{/snippet}
</AuthCard>
