import { onDestroy } from 'svelte';
import { page } from '$app/state';
import { goto } from '$app/navigation';
import { HOLD_MS, LIFT_MS, reducedMotion, type RevealPhase } from '../lib/reveal';
import { sceneFrom, type SceneData } from '../lib/onboarding/work';

/** Keep the onboarding scene alive across the navigation it ends with. */
export function createRevealLifecycle() {
	const scene = $derived(sceneFrom(page.data));
	type Departure = 'none' | 'holding' | 'navigating' | 'lifting' | 'done';
	let departure = $state<Departure>('none');
	let held = $state<SceneData | null>(null);
	const shown = $derived(departure === 'none' ? scene : held);
	const phase = $derived<RevealPhase>(
		departure === 'lifting' ? 'lifting' : (shown?.phase ?? 'idle')
	);
	let departureTimer: ReturnType<typeof setTimeout> | null = null;

	function stopDeparture() {
		clearTimeout(departureTimer ?? undefined);
		departureTimer = null;
	}

	function release() {
		stopDeparture();
		departure = 'done';
		held = null;
	}

	async function depart(target: string) {
		// Freeze the scene before route data changes; don't leave the build URL in history.
		departure = 'navigating';
		try {
			await goto(target, { replaceState: true });
		} catch {
			release();
			return;
		}
		departure = 'lifting';
		departureTimer = setTimeout(
			() => {
				departure = 'done';
				held = null;
			},
			reducedMotion() ? 0 : LIFT_MS
		);
	}

	// No cleanup here: setting departure reruns the effect and would cancel the hold.
	$effect(() => {
		if (departure !== 'none' || scene?.phase !== 'ready' || !scene.target) return;
		const ready = scene;
		held = ready;
		departure = 'holding';
		departureTimer = setTimeout(() => {
			departureTimer = null;
			void depart(ready.target as string);
		}, reducedMotion() ? 0 : HOLD_MS);
	});

	$effect(() => {
		if (departure === 'holding' && !scene) release();
	});

	// Opening a build URL again starts a new episode.
	$effect(() => {
		if (departure === 'done' && scene) {
			departure = 'none';
			held = null;
		}
	});

	onDestroy(stopDeparture);
	return {
		get shown() { return shown; },
		get phase() { return phase; }
	};
}
