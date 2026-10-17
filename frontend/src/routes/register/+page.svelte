<script lang="ts">
	import AuthScene from '#lib/auth/AuthScene.svelte';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
</script>

<svelte:head>
	<title>Register · The Daily Tea</title>
</svelte:head>

<AuthScene mode="register" form={form ?? undefined} />
