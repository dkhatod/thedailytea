<script lang="ts">
	import { enhance } from '$app/forms';
	import AuthCard from '#lib/AuthCard.svelte';
	import { buttonClass, inputClass } from '#lib';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
	let busy = $state(false);
</script>

<svelte:head>
	<title>Sign in · The Daily Tea</title>
</svelte:head>

<AuthCard title="Sign in">
	<form
		method="POST"
		class="flex flex-col gap-5"
		use:enhance={() => {
			busy = true;
			return async ({ update }) => {
				await update({ reset: false });
				busy = false;
			};
		}}
	>
		{#if form?.message}
			<p role="alert" class="rounded border-2 border-red-600 bg-red-50 p-3 text-sm text-red-800">
				{form.message}
			</p>
		{/if}

		<label class="flex flex-col gap-1.5 text-sm font-semibold">
			Username
			<input
				name="username"
				autocomplete="username"
				autocapitalize="none"
				required
				value={form?.values?.username ?? ''}
				class={inputClass}
			/>
		</label>

		<label class="flex flex-col gap-1.5 text-sm font-semibold">
			Password
			<input
				name="password"
				type="password"
				autocomplete="current-password"
				required
				class={inputClass}
			/>
		</label>

		<button disabled={busy} class={buttonClass}>Sign in</button>
	</form>

	{#snippet footer()}
		New here?
		<a href="/register" class="font-semibold text-neutral-900 underline">Register</a>
	{/snippet}
</AuthCard>
