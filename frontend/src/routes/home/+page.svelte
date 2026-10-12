<script lang="ts">
	import { enhance } from '$app/forms';
	import AuthCard from '#lib/AuthCard.svelte';
	import { buttonClass } from '#lib';

	let busy = $state(false);
</script>

<svelte:head>
	<title>Signed in · The Daily Tea</title>
</svelte:head>

<AuthCard title="Login successful">
	<p class="mb-6 text-center text-neutral-600">You are signed in. Editions are coming soon.</p>

	<form
		method="POST"
		action="?/logout"
		use:enhance={() => {
			busy = true;
			return async ({ update }) => {
				await update();
				busy = false;
			};
		}}
	>
		<button disabled={busy} class={buttonClass}>Log out</button>
	</form>

	{#snippet footer()}
		Placeholder page
	{/snippet}
</AuthCard>
