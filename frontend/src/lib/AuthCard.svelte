<script lang="ts">
	import type { Snippet } from 'svelte';

	let {
		title,
		children,
		footer
	}: { title: string; children: Snippet; footer: Snippet } = $props();
</script>

<main class="flex min-h-screen items-center justify-center bg-stone-100 px-4 py-10 font-serif">
	<div class="w-full max-w-md border-2 border-neutral-800 bg-white p-8 shadow-md">
		<p class="text-center text-xs tracking-[0.3em] text-neutral-500 uppercase">The Daily Tea</p>
		<h1
			class="mt-2 mb-6 border-b-4 border-double border-neutral-800 pb-4 text-center text-4xl font-bold tracking-tight"
		>
			{title}
		</h1>

		{@render children()}

		<div class="mt-8 border-t border-neutral-300 pt-4 text-center text-sm text-neutral-600">
			{@render footer()}
		</div>
	</div>
</main>
