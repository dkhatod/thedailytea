<script lang="ts">
	import AuthScene from '#lib/auth/AuthScene.svelte';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
</script>

<svelte:head>
	<title>Sign in · The Daily Tea</title>
</svelte:head>

<AuthScene mode="login" form={form ?? undefined} />
