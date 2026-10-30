<script lang="ts">
	/**
	 * The notebook (ADR-0025): the product surface, on the real API.
	 *
	 * Notes come from `/api/notes`, and a note's kept material comes from
	 * `/api/notes/{id}/kept`. Saves are optimistic — the store queues them — so this
	 * page only debounces typing and asks for a flush.
	 */
	import { onMount, untrack } from 'svelte';
	import { beforeNavigate } from '$app/navigation';
	import { readReadingContext, type ReadingContext } from '../../lib/notes/readingContext';
	import { loadKept, keepMark, unkeepMark, keepSource, unkeepSource } from '../../lib/api/notes';
	import type { KeptMaterial } from '../../lib/api/notes';
	import { loadSource } from '../../lib/api/itemVersions';
	import { keptByNote, once, sourceByIdentity } from '../../lib/notes/readingCache';
	import NotebookPanel from '../../lib/notes/NotebookSurface.svelte';
	// The study's own stylesheet: the notebook's design lives there, and a second
	// copy of it would drift the moment either changed.
	import '../../lib/studies/notebook/study.css';
	import type { PageProps } from './$types';
	import { NotebookStore } from '../../lib/notes/store.svelte';
	import { NotebookPreferences } from '../../lib/notes/preferencesStore.svelte';
	import { retargetLinks } from '../../lib/studies/notebook/noteLinks';
	import { sameTitle } from '../../lib/studies/notebook/model';

	let { data }: PageProps = $props();
	let readingContext = $state<ReadingContext | null>(null);
	onMount(() => { try { readingContext = readReadingContext(sessionStorage); } catch { /* Storage is optional. */ } });

	const store = new NotebookStore();
	const preferences = new NotebookPreferences(untrack(() => data.preferences));
	// The server already read the reader's notes, so the first paint is the real
	// notebook. `data.problem` says the API did not answer; the page can say so
	// without pretending the notebook is empty.
	// `untrack`: the first paint takes the server's list once. Later reads are the
	// queue's business, so a navigation must not quietly replace a draft.
	store.adopt(
		untrack(() =>
			data.notes.map((row) => ({
				id: row.id,
				title: row.title,
				body: row.body,
				properties: row.properties ?? [],
				createdAt: row.created_at ?? undefined,
				updatedAt: row.updated_at ?? undefined
			}))
		),
		untrack(() => data.problem !== null)
	);

	let activeKey = $state<string | null>(null);
	let kept = $state<KeptMaterial | null>(null);
	// Which note `kept` describes. A mutation invalidates the cache, so a refresh can
	// start with nothing cached; this lets it tell "no data at all" (show a skeleton)
	// from "revalidating after a pin" (keep the last reading on screen).
	let keptFor = $state<string | null>(null);
	let keptLoading = $state(false);
	let keptProblem = $state<string | null>(null);
	let keptRevision = $state(0);
	const selectedServerId = $derived(store.notes.find((row) => row.key === activeKey)?.id ?? null);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let navigationNotice = $state('');
	let titleDirty = false;
	beforeNavigate((navigation) => {
		if (store.unsaved === 0 && !titleDirty) return;
		// For unload, cancel invokes the browser's confirmation. Async saving is
		// not reliable during unload; keep the current document when cancelled.
		if (navigation.willUnload) { navigation.cancel(); return; }
		navigation.cancel();
		if (titleDirty) {
			navigationNotice = 'Finish or cancel the title before leaving.';
			return;
		}
		clearTimeout(timer);
		navigationNotice = 'Saving before leaving…';
		void store.save().then(() => {
			navigationNotice = store.unsaved === 0
				? 'Saved. You can leave now.'
				: 'Could not save before leaving. Keep writing or try again.';
		});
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

	// The kept material is a cloud round trip (100–250 ms). It is a session-cached,
	// stale-while-revalidate read: the last-known material renders instantly and the
	// server reconciles behind it, so switching notes feels local, not a reload.
	$effect(() => {
		const key = activeKey;
		const id = selectedServerId;
		const revision = keptRevision;
		let current = true;
		const apply = (value: KeptMaterial | null, state: 'loading' | 'stale' | 'fresh'): void => {
			if (!current || activeKey !== key || selectedServerId !== id || revision !== keptRevision) return;
			if (state === 'loading') {
				// A pin, attach, or release dropped the cache entry. Keep the material already
				// on screen and revalidate behind it: flashing a skeleton over content the
				// reader is looking at pulls them out of the flow, and remounting the margin
				// would also throw away an in-flight optimistic pin.
				const retained = untrack(() => (keptFor === id ? kept : null));
				kept = retained;
				keptFor = retained ? id : null;
				keptLoading = retained === null;
				keptProblem = null;
			}
			else if (state === 'stale') { kept = value; keptFor = value ? id : null; keptLoading = false; keptProblem = null; }
			else {
				keptLoading = false;
				if (value !== null) { kept = value; keptFor = id; keptProblem = null; }
				else {
					const cached = id !== null ? keptByNote.get(id) : undefined;
					kept = cached ?? null;
					keptFor = cached ? id : null;
					keptProblem = cached ? null : 'Kept reading could not be loaded. Your writing is unchanged.';
				}
			}
		};
		if (id === null) {
			kept = null;
			keptFor = null;
			keptLoading = false;
			keptProblem = null;
			return () => { current = false; };
		}
		const hit = keptByNote.get(id);
		apply(hit ?? null, hit === undefined ? 'loading' : 'stale');
		void once(`kept:${id}`, keptByNote, () => loadKept(id), revision).then((fresh) => {
			apply(fresh, 'fresh');
			warmSources(fresh);
		});
		return () => { current = false; };
	});

	/** Warm each attached source before the margin asks, so its comments appear with
	 *  the kept material rather than a beat later. Shares the margin's cache keys. */
	function warmSources(material: KeptMaterial | null): void {
		for (const source of material?.sources ?? []) {
			void once(`source:item:${source.itemId}`, sourceByIdentity, () =>
				loadSource({ kind: 'item', id: source.itemId, title: source.itemTitle ?? 'A story' })
			);
		}
	}

	/** Warm a note the reader is about to open, so switching reads as instant. */
	function prefetchKept(id: string | null): void {
		if (!id) return;
		void once(`kept:${id}`, keptByNote, () => loadKept(id)).then(warmSources);
	}

	function refreshKept(): void { keptRevision++; }

	$effect(() => () => clearTimeout(timer));

	function select(key: string): void {
		activeKey = key;
	}

	function create(title?: string): void {
		const draft = store.create(title);
		activeKey = draft.key;
	}

	function remove(key: string): void {
		store.remove(key);
	}

	function change(key: string, patch: { title?: string; body?: string; properties?: Record<string, unknown>[] }): void {
		navigationNotice = '';
		// Read the old title before the edit: the draft is mutated in place.
		const oldTitle = patch.title === undefined ? '' : (store.notes.find((note) => note.key === key)?.title ?? '');
		store.edit(key, patch);
		if (patch.title !== undefined && oldTitle !== patch.title) retargetReferences(oldTitle, patch.title);
		// One save per pause in typing; the queue merges whatever arrives together.
		clearTimeout(timer);
		timer = setTimeout(() => void store.save(), 400);
	}

	/** A rename keeps its inbound links, like Obsidian. Skip when the old title named
	 *  more than one note — rewriting then would hijack another note's links. */
	function retargetReferences(oldTitle: string, newTitle: string): void {
		if (!oldTitle.trim()) return;
		if (store.notes.filter((note) => sameTitle(note.title, oldTitle)).length !== 1) return;
		for (const note of store.notes) {
			const body = retargetLinks(note.body, oldTitle, newTitle);
			if (body !== note.body) store.edit(note.key, { body });
		}
	}

	async function changePin(highlightId: string, release: boolean): Promise<boolean> {
		const key = activeKey;
		const id = selectedServerId;
		if (!id) return false;
		const changed = await (release ? unkeepMark(id, highlightId) : keepMark(id, highlightId));
		if (activeKey !== key || selectedServerId !== id) return false;
		if (changed) refreshKept();
		return changed;
	}

	async function attachSource(itemId: string): Promise<boolean> {
		const key = activeKey;
		const id = selectedServerId;
		const user = preferences.userId;
		if (!key || !id || !user) return false;
		const attached = await keepSource(id, itemId);
		if (activeKey !== key || selectedServerId !== id || preferences.userId !== user || !store.notes.some(note => note.key === key && note.id === id)) return false;
		if (attached) refreshKept();
		return attached;
	}

	async function releaseSource(itemId: string): Promise<void> {
		const key = activeKey;
		const id = selectedServerId;
		if (!id) return;
		const released = await unkeepSource(id, itemId);
		if (activeKey !== key || selectedServerId !== id) return;
		if (released) refreshKept();
		else keptProblem = 'The source was not released. Your kept reading is unchanged.';
	}
</script>

{#if data.problem}
	<p class="problem" role="status">{data.problem} Your notes are still on the server.</p>
{/if}
{#if navigationNotice}<p class="problem" role="status">{navigationNotice}</p>{/if}

<svelte:head>
	<title>Notebook · The Daily Tea</title>
</svelte:head>

<NotebookPanel
	{preferences}
	notes={store.notes}
	activeKey={activeKey}
	kept={kept}
	{keptLoading}
	{keptProblem}
	onRetryKept={refreshKept}
	onKeptChange={refreshKept}
	loading={store.loading}
	unreachable={store.unreachable}
	onSelect={select}
	onCreate={create}
	onDelete={remove}
	onChange={change}
	onTitleDirtyChange={(dirty) => { titleDirty = dirty; if (!dirty && navigationNotice.startsWith('Finish or cancel')) navigationNotice = ''; }}
	onKeepMark={(id) => changePin(id, false)}
	onReleaseMark={(id) => changePin(id, true)}
	onReleaseSource={releaseSource}
	onKeepSource={attachSource}
	onPrefetchNote={prefetchKept}
	{readingContext}
	backHref={readingContext ? `${readingContext.path}${readingContext.versionId ? '?resumeReading=1' : ''}` : '/home'}
/>

<style>
	.problem {
		margin: 0;
		padding: 0.75rem clamp(1rem, 4vw, 3rem);
		background: var(--paper-2);
		color: var(--accent);
		font: 0.8125rem/1.4 var(--font-label);
	}
</style>
