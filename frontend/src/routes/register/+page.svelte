<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount } from 'svelte';
	import AuthCard from '#lib/AuthCard.svelte';
	import { buttonClass, inputClass } from '#lib';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
	let busy = $state(false);
	// Detected from the browser, editable. Empty without JavaScript, in which
	// case the instance default applies.
	let timezone = $state('');

	// IANA names the runtime knows. UTC is not always listed. The detected zone is
	// added if missing so the select can show it.
	const known = [...new Set(['UTC', ...Intl.supportedValuesOf('timeZone')])];
	const zones = $derived(!timezone || known.includes(timezone) ? known : [timezone, ...known]);

	onMount(() => {
		timezone = form?.values?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone;
	});

	const label = 'flex flex-col gap-1.5 text-sm font-semibold';
	const hint = 'text-xs font-normal text-neutral-500';
</script>

<svelte:head>
	<title>Register · The Daily Tea</title>
</svelte:head>

<AuthCard title="Register">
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

		<label class={label}>
			Username
			<input
				name="username"
				autocomplete="username"
				autocapitalize="none"
				required
				minlength="3"
				maxlength="24"
				pattern="[A-Za-z0-9_]+"
				aria-invalid={form?.field === 'username'}
				value={form?.values?.username ?? ''}
				class={inputClass}
			/>
			<span class={hint}>3 to 24 letters, digits or underscores.</span>
		</label>

		<label class={label}>
			Password
			<input
				name="password"
				type="password"
				autocomplete="new-password"
				required
				minlength="12"
				maxlength="1024"
				aria-invalid={form?.field === 'password'}
				class={inputClass}
			/>
			<span class={hint}>At least 12 characters. No other rules.</span>
		</label>

		<label class={label}>
			Email (optional)
			<input
				name="email"
				type="email"
				autocomplete="email"
				aria-invalid={form?.field === 'email'}
				value={form?.values?.email ?? ''}
				class={inputClass}
			/>
		</label>

		<label class={label}>
			Timezone
			<select
				name="timezone"
				bind:value={timezone}
				aria-invalid={form?.field === 'timezone'}
				class={inputClass}
			>
				<option value="">Instance default</option>
				{#each zones as zone (zone)}
					<option value={zone}>{zone.replaceAll('_', ' ')}</option>
				{/each}
			</select>
			<span class={hint}>Your papers are scheduled in this timezone.</span>
		</label>

		<button disabled={busy} class={buttonClass}>Create account</button>
	</form>

	{#snippet footer()}
		Already registered?
		<a href="/login" class="font-semibold text-neutral-900 underline">Sign in</a>
	{/snippet}
</AuthCard>
