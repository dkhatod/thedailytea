<script lang="ts">
	import type { Snippet } from 'svelte';
	import { panelMotion } from './settingsMotion';
	let { json, hydrated, formPanel, jsonPanel }: { json: boolean; hydrated: boolean; formPanel: Snippet; jsonPanel: Snippet } = $props();
	function panels(node: HTMLDivElement) {
		const motion = panelMotion(node);
		$effect(() => { if (hydrated) motion.show(json ? 1 : 0); });
		return () => motion.destroy();
	}
</script>

<div class="panels" {@attach panels}>
	<div>{@render formPanel()}</div>
	<div>{@render jsonPanel()}</div>
</div>

<style>
	.panels { position: relative; }
</style>
