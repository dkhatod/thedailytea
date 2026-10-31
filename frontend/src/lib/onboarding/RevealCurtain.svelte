<script lang="ts">
	import { onMount } from 'svelte';
	import PreparingScene from './PreparingScene.svelte';
	import type { Reveal } from '../reveal';

	/**
	 * The preparing scene, held in the root layout so it survives the
	 * navigation it ends with. This component is presentational: the phase
	 * comes in as the reveal object, and the departure (hold → navigate →
	 * lift) is armed by `ready` in the reveal module.
	 */
	let { reveal }: { reveal: Reveal } = $props();

	/** The scene honours the user's motion choice; the departure already did. */
	let reduced = $state(false);
	onMount(() => {
		const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
		reduced = mq.matches;
		mq.addEventListener('change', (e) => (reduced = e.matches));
	});
</script>

<PreparingScene phase={reveal.phase} status={reveal.status} {reduced} />
