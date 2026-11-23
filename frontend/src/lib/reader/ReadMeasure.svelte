<script lang="ts">
	/**
	 * The reader's measure, wired (ADR-0096 amendment 1 §2, §12 phase 2).
	 *
	 * It draws nothing: it feeds the two facts the browser owns into the record. A page that
	 * stays on screen for its dwell names its items as seen, and a quiet "Not this one" in the
	 * paper bubbles the id it belongs to. Both are timers and listeners — lifecycle a
	 * `ReaderState` cannot own, because the model is built outside a component in its unit
	 * tests. The rules live in `memory.ts` and `state.svelte.ts`; this file only wires them, so
	 * the reader component stays the view and the measure stays one small seam.
	 */
	import { PageDwell } from './memory';
	import type { ReaderState } from './state.svelte';

	let { reader }: { reader: ReaderState } = $props();

	const dwell = new PageDwell((items) => reader.recordSeen(items));

	// A page earns its items a "seen" after a continuous dwell; a turn restarts the clock, and
	// leaving the paper clears it.
	$effect(() => {
		dwell.watch(reader.itemsOnScreen());
		return () => dwell.clear();
	});

	// The paper's own control states what it acts on: the primitive dispatches the event and the
	// reader writes the dismissal. One listener for the whole stage, so no sheet learns a prop.
	$effect(() => {
		const onNotThisOne = (event: Event) => {
			const itemId = (event as CustomEvent<{ itemId?: string }>).detail?.itemId;
			if (itemId) reader.dismiss(itemId);
		};
		window.addEventListener('notthisone', onNotThisOne);
		return () => window.removeEventListener('notthisone', onNotThisOne);
	});
</script>
