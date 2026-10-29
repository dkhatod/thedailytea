<script lang="ts">
	import { loadSource, type NotebookSource, type SourceIdentity } from '../api/itemVersions';
	import { createMark, deleteMark, loadMarksResult, noteMark } from '../api/highlights';
	import type { Mark } from '../reader/marks';
	import SourceReader from '../studies/notebook/SourceReader.svelte';
	import type { SourceDraft } from '../studies/notebook/sourceDraft';

	let { identity, sourceDraft, onClose, onDeleted, onPopOut, backLabel = 'Back to sources' }: { identity: SourceIdentity; sourceDraft: (versionId: string) => SourceDraft; onClose: () => void; onDeleted?: () => void; onPopOut?: () => void; backLabel?: string } = $props();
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
				state.saved = state.saved.filter(row => !beforeLoad.includes(row));
				state.removed = state.removed.filter(id => !removedBeforeLoad.includes(id));
				draft = state; source = content; marks = annotations;
			}
			loading = false;
		})();
		return () => { current = false; };
	});

	async function create(mark: Omit<Mark, 'id'>) {
		const target = source;
		const state = draft;
		if (!target || !state) return null;
		const saved = await createMark(target.id, mark);
		if (saved) state.saved = [...state.saved.filter(row => row.id !== saved.id), saved];
		if (source === target) {
			if (saved) marks = [...marks.filter((row) => row.id !== saved.id), saved];
		}
		return saved ? { ...saved, sourceId: target.id } : null;
	}

	async function changeNote(id: string, text: string): Promise<boolean> {
		const target = source;
		const state = draft;
		if (!target || !state) return false;
		const saved = await noteMark(target.id, id, text);
		if (saved) state.saved = [...state.saved.filter(row => row.id !== saved.id), saved];
		if (source === target && saved) marks = marks.map((row) => row.id === id ? saved : row);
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
			onDeleted?.();
		}
		return deleted;
	}
</script>

<div class="saved-source">
	<div class="source-navigation"><button class="quiet" onclick={onClose}>{backLabel}</button></div>
	{#if loading}<p class="source-message" role="status">Loading saved source…</p>
	{:else if loadProblem}<div class="source-message" role="status"><p>{loadProblem}</p><button class="quiet" onclick={() => revision++}>Retry source</button></div>
	{:else if source && draft}
		{#key source.id}
			{@const target = source}
			<div class="source-reader-host">
				<SourceReader source={{ id: target.id, item: target.item }} {draft} marks={visibleMarks.map((mark) => ({ ...mark, sourceId: target.id }))} focusBlock={identity.blockIndex} onCreate={create} onChangeNote={changeNote} onDelete={remove} deleteLabel="Delete annotation" {onClose} onPopOut={onPopOut} />
			</div>
		{/key}
	{/if}
</div>

<style>
	.saved-source { display: flex; flex-direction: column; min-height: 0; height: 100%; }
	.source-navigation { padding: 8px 12px; border-bottom: 1px solid var(--n-line); }
	.source-message { padding: 12px 18px; color: var(--n-muted); font: 12px/1.6 system-ui, sans-serif; }
	.source-reader-host { flex: 1; min-height: 0; overflow: hidden; }
</style>
