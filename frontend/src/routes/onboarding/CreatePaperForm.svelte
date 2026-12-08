<script lang="ts">
	import { buttonClass, linkClass } from '#lib';
	import type { Source } from '../../lib/paper/types';
	import SourcePicker from './SourcePicker.svelte';

	let { sources, message, selected }: { sources: Source[]; message?: string; selected?: string[] } = $props();
</script>

<section class="mt-8" aria-labelledby="create-title">
	<h2 id="create-title" class="sr-only">Build your first edition</h2>
	{#if message}<p class="mb-3 text-sm text-(--pp-red)" role="alert">{message}</p>{/if}
	<form method="POST" action="?/createPaper" class="flex flex-col items-center gap-4">
		<div class="w-full"><SourcePicker {sources} {selected} /></div>
		<button class={buttonClass}>Create my paper</button>
		<a class={`${linkClass} text-sm`} href="/sources">Skip to full settings</a>
	</form>
</section>
