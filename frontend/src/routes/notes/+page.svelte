<script lang="ts">
	/**
	 * The notebook (ADR-0025): the product surface, on the real API.
	 *
	 * Notes come from `/api/notes`, and a note's kept material comes from
	 * `/api/notes/{id}/kept`. Saves are optimistic — the store queues them — so this
	 * page only debounces typing and asks for a flush.
	 */
	import { onMount } from 'svelte';
	import { loadKept, unkeepMark, unkeepSource } from '../../lib/api/notes';
	import type { KeptMaterial } from '../../lib/api/notes';
	import NotebookPanel from '../../lib/notes/NotebookPanel.svelte';
	import { NotebookStore } from '../../lib/notes/store.svelte';

	const store = new NotebookStore();
	let activeKey = $state<string | null>(null);
	let kept = $state<KeptMaterial | null>(null);
	let timer: ReturnType<typeof setTimeout> | undefined;

	onMount(() => {
		void store.load();
	});

	// Open the newest note once there is one, and keep the selection valid after a
	// delete moves the list.
	$effect(() => {
		const keys = store.notes.map((note) => note.key);
		if (keys.length === 0) {
			if (activeKey !== null) activeKey = null;
			return;
		}
		if (activeKey === null || !keys.includes(activeKey)) activeKey = keys[0];
	});

	// Reading kept material needs a server id, so a draft shows nothing yet.
	$effect(() => {
		const key = activeKey;
		const note = store.notes.find((row) => row.key === key);
		const id = note?.id ?? null;
		if (id === null) {
			kept = null;
			return;
		}
		void loadKept(id).then((material) => {
			if (activeKey === key) kept = material;
		});
	});

	$effect(() => () => clearTimeout(timer));

	function select(key: string): void {
		activeKey = key;
	}

	function create(): void {
		const draft = store.create();
		activeKey = draft.key;
	}

	function remove(key: string): void {
		store.remove(key);
	}

	function change(key: string, patch: { title?: string; body?: string }): void {
		store.edit(key, patch);
		// One save per pause in typing; the queue merges whatever arrives together.
		clearTimeout(timer);
		timer = setTimeout(() => void store.save(), 400);
	}

	async function releaseMark(highlightId: string): Promise<void> {
		const note = store.notes.find((row) => row.key === activeKey);
		if (!note?.id) return;
		await unkeepMark(note.id, highlightId);
		kept = await loadKept(note.id);
	}

	async function releaseSource(itemId: string): Promise<void> {
		const note = store.notes.find((row) => row.key === activeKey);
		if (!note?.id) return;
		await unkeepSource(note.id, itemId);
		kept = await loadKept(note.id);
	}
</script>

<svelte:head>
	<title>Notebook · The Daily Tea</title>
</svelte:head>

<NotebookPanel
	notes={store.notes}
	activeKey={activeKey}
	kept={kept}
	loading={store.loading}
	unreachable={store.unreachable}
	onSelect={select}
	onCreate={create}
	onDelete={remove}
	onChange={change}
	onReleaseMark={releaseMark}
	onReleaseSource={releaseSource}
/>
