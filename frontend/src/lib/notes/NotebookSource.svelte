<script lang="ts">
	import { loadSource, type NotebookSource, type SourceIdentity } from '../api/itemVersions';
	import { createMark, deleteMark, loadMarksResult, noteMark } from '../api/highlights';
	import type { Mark } from '../reader/marks';
	import { invalidate } from './readingCache';
	import SourceReader from '../studies/notebook/SourceReader.svelte';
	import type { SourceDraft } from '../studies/notebook/sourceDraft';

	let { identity, sourceDraft, onClose, onDeleted, onChanged, onPopOut, backLabel = 'Back to sources' }: { identity: SourceIdentity; sourceDraft: (versionId: string) => SourceDraft; onClose: () => void; onDeleted?: () => void; /** Told after any annotation mutation, so the margin re-reads the marks it lists. */ onChanged?: () => void; onPopOut?: () => void; backLabel?: string } = $props();
	let source = $state.raw<NotebookSource | null>(null);
	let marks = $state.raw<Mark[]>([]);
	let draft = $state.raw<SourceDraft | null>(null);
	let loading = $state(true);
	let loadProblem = $state('');
	let revision = $state(0);
	const visibleMarks = $derived(draft ? [...marks.filter(mark => !draft!.saved.some(saved => saved.id === mark.id)), ...draft.saved].filter(mark => !draft!.removed.includes(mark.id)) : marks);

	$effect(() => {
		const target = identity;
		const requestRevision = revision;
		let current = true;
		source = null;
		draft = null;
		marks = [];
		loading = true;
		loadProblem = '';
		void (async () => {
			const content = await loadSource(target);
			if (!current || requestRevision !== revision) return;
			if (!content) {
				loadProblem = 'This saved source could not be loaded. Your kept passage is unchanged.';
				loading = false;
				return;
			}
			const state = sourceDraft(content.id);
			const beforeLoad = [...state.saved];
			const removedBeforeLoad = [...state.removed];
			const annotations = await loadMarksResult(content.id);
			if (!current) return;
			if (annotations === null) loadProblem = 'Annotations could not be loaded. Retry to read this source with its marks.';
			else {
				// A comment the writer just made has no server row yet, so the reload
				// cannot speak for it: keep it until its own response lands.
				state.saved = state.saved.filter(row => isProvisional(row.id) || !beforeLoad.includes(row));
				state.removed = state.removed.filter(id => !removedBeforeLoad.includes(id));
				draft = state; source = content; marks = annotations;
			}
			loading = false;
		})();
		return () => { current = false; };
	});

	/** A saved annotation changes the marks this version holds, so the session cache
	 *  and the margin's list must not keep the version it was read with. */
	function changed(target: NotebookSource): void {
		invalidate(undefined, [], [target.id]);
		onChanged?.();
	}

	/** A mark the writer just made, on screen before the round trip finishes. The
	 *  response replaces it, so nothing double-draws. A provisional id is a local
	 *  name, never something the server issued. */
	let provisional = 0;
	const isProvisional = (id: string): boolean => id.startsWith('pending-');

	async function create(mark: Omit<Mark, 'id'>) {
		const target = source;
		const state = draft;
		if (!target || !state) return null;
		// The writer's act is instant: show the comment now, reconcile after. The
		// read (marks), the writer's unconfirmed intent (this row) and the ordering
		// between them stay in this one function.
		const pending: Mark = { ...mark, id: `pending-${++provisional}` };
		state.saved = [...state.saved, pending];
		if (source === target) marks = [...marks, pending];
		const saved = await createMark(target.id, mark);
		// The response is the only authority for the stored row: drop both the
		// provisional copy and any stale duplicate of the real one.
		state.saved = [...state.saved.filter(row => row.id !== pending.id && row.id !== saved?.id), ...(saved ? [saved] : [])];
		if (source === target) {
			marks = [...marks.filter((row) => row.id !== pending.id && row.id !== saved?.id), ...(saved ? [saved] : [])];
		}
		if (!saved) {
			onChanged?.();
			return null;
		}
		changed(target);
		return { ...saved, sourceId: target.id };
	}

	async function changeNote(id: string, text: string): Promise<boolean> {
		const target = source;
		const state = draft;
		if (!target || !state) return false;
		const saved = await noteMark(target.id, id, text);
		if (saved) state.saved = [...state.saved.filter(row => row.id !== saved.id), saved];
		if (source === target && saved) marks = marks.map((row) => row.id === id ? saved : row);
		if (saved) changed(target);
		return saved !== null;
	}

	async function remove(id: string): Promise<boolean> {
		const target = source;
		const state = draft;
		if (!target || !state || !confirm('Delete this annotation? Its highlight, comment and pins in every note will be removed.')) return false;
		const deleted = await deleteMark(target.id, id);
		if (deleted) {
			state.saved = state.saved.filter(row => row.id !== id);
			state.removed = [...state.removed.filter(row => row !== id), id];
			if (source === target) marks = marks.filter(row => row.id !== id);
			changed(target);
			onDeleted?.();
		}
		return deleted;
	}
</script>

<div class="saved-source">
	{#if loading || loadProblem}
		<!-- The reader's own back button arrives with the article, so the loading and
		     error states need a way out of their own. -->
		<div class="source-navigation"><button type="button" class="back" aria-label={backLabel} title={backLabel} onclick={onClose}>
			<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9.5 3.5 4.5 8l5 4.5" /></svg>
		</button></div>
	{/if}
	{#if loading}<p class="source-message" role="status">Loading saved source…</p>
	{:else if loadProblem}<div class="source-message" role="status"><p>{loadProblem}</p><button class="quiet" onclick={() => revision++}>Retry source</button></div>
	{:else if source && draft}
		{#key source.id}
			{@const target = source}
			<div class="source-reader-host">
				<SourceReader source={{ id: target.id, item: target.item }} {draft} marks={visibleMarks.map((mark) => ({ ...mark, sourceId: target.id }))} focusBlock={identity.blockIndex} onCreate={create} onChangeNote={changeNote} onDelete={remove} deleteLabel="Delete annotation" {onClose} {backLabel} onPopOut={onPopOut} />
			</div>
		{/key}
	{/if}
</div>

<style>
	.saved-source { display: flex; flex-direction: column; min-height: 0; height: 100%; }
	.source-navigation { padding: 8px 12px 0; }
	.back { display: grid; place-items: center; min-width: 28px; min-height: 28px; padding: 0; border: 0; border-radius: 6px; background: transparent; color: var(--n-muted); cursor: pointer; }
	.back:hover { background: var(--n-soft); }
	.back svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
	.source-message { padding: 12px 18px; color: var(--n-muted); font: 12px/1.6 system-ui, sans-serif; }
	.source-reader-host { flex: 1; min-height: 0; overflow: hidden; }
	@media (hover: none), (pointer: coarse) { .back { min-width: 44px; min-height: 44px; } }
</style>
