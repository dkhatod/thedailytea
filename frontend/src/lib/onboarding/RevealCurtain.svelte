<script lang="ts">
	import { onMount } from 'svelte';
	import PreparingScene from './PreparingScene.svelte';
	import type { RevealPhase } from '../reveal';
	import type { Work } from './work';

	/**
	 * The preparing scene, held in the root layout so it survives the
	 * navigation it ends with. Presentational: the phase and the work come from
	 * the route's data, the departure timers live in the layout.
	 */
	let {
		phase,
		work,
		target = null
	}: { phase: RevealPhase; work: Work; target?: string | null } = $props();

	/** The scene honours the user's motion choice; the departure already did. */
	let reduced = $state(false);
	onMount(() => {
		const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
		reduced = mq.matches;
		const onChange = (e: MediaQueryListEvent) => (reduced = e.matches);
		mq.addEventListener('change', onChange);
		return () => mq.removeEventListener('change', onChange);
	});
</script>

<PreparingScene {phase} {work} {target} {reduced} />
