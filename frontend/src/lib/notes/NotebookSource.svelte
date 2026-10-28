<script lang="ts">
	import { loadSource, type NotebookSource, type SourceIdentity } from '../api/itemVersions';
	import { createMark, deleteMark, loadMarksResult, noteMark } from '../api/highlights';
	import type { Mark } from '../reader/marks';
	import SourceReader from '../studies/notebook/SourceReader.svelte';

	let { identity, onClose, onDeleted, onPopOut }: { identity: SourceIdentity; onClose: () => void; onDeleted?: () => void; onPopOut?: () => void } = $props();
	let source = $state.raw<NotebookSource | null>(null);
	let marks = $state.raw<Mark[]>([]);
	let loading = $state(true);
	let loadProblem = $state('');
	let revision = $state(0);

	$effect(() => {
		const target = identity;
		const requestRevision = revision;
		let current = true;
		source = null;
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
			const annotations = await loadMarksResult(content.id);
			if (!current) return;
			if (annotations === null) loadProblem = 'Annotations could not be loaded. Retry to read this source with its marks.';
			else { source = content; marks = annotations; }
			loading = false;
		})();
		return () => { current = false; };
	});

	async function create(mark: Omit<Mark, 'id'>) {
		const target = source;
		if (!target) return null;
		const saved = await createMark(target.id, mark);
		if (source === target) {
			if (saved) marks = [...marks.filter((row) => row.id !== saved.id), saved];
		}
		return saved ? { ...saved, sourceId: target.id } : null;
	}

	async function changeNote(id: string, text: string): Promise<boolean> {
		const target = source;
		if (!target) return false;
		const saved = await noteMark(target.id, id, text);
		if (source !== target) return false;
		if (saved) marks = marks.map((row) => row.id === id ? saved : row);
		return saved !== null;
	}

	async function remove(id: string): Promise<boolean> {
		const target = source;
		if (!target || !confirm('Delete this annotation? Its highlight, comment and pins in every note will be removed.')) return false;
		const deleted = await deleteMark(target.id, id);
		if (source !== target) return false;
		if (deleted) { marks = marks.filter((row) => row.id !== id); onDeleted?.(); }
		return deleted;
	}
</script>

<div class="saved-source">
	<div class="source-navigation"><button class="quiet" onclick={onClose}>Back to sources</button></div>
	{#if loading}<p class="source-message" role="status">Loading saved source…</p>
	{:else if loadProblem}<div class="source-message" role="status"><p>{loadProblem}</p><button class="quiet" onclick={() => revision++}>Retry source</button></div>
	{:else if source}
		<div class="source-reader-host">
			<SourceReader source={{ id: source.id, item: source.item }} marks={marks.map((mark) => ({ ...mark, sourceId: source!.id }))} focusBlock={identity.blockIndex} onCreate={create} onChangeNote={changeNote} onDelete={remove} deleteLabel="Delete annotation" {onClose} onPopOut={onPopOut} />
		</div>
	{/if}
</div>

<style>
	.saved-source { display: flex; flex-direction: column; min-height: 0; height: 100%; }
	.source-navigation { padding: 8px 12px; border-bottom: 1px solid var(--n-line); }
	.source-message { padding: 12px 18px; color: var(--n-muted); font: 12px/1.6 system-ui, sans-serif; }
	.source-reader-host { flex: 1; min-height: 0; overflow: hidden; }
</style>
