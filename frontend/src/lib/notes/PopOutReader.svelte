<script lang="ts">
	import { loadSource, type NotebookSource, type SourceIdentity } from '../api/itemVersions';
	import { createMark, deleteMark, loadMarksResult, noteMark } from '../api/highlights';
	import type { Mark } from '../reader/marks';
	import ArticleReader from '../reader/ArticleReader.svelte';
	import type { ArticleFont, ArticleTheme } from '../reader/settings';

	/**
	 * The full reader for a saved source, popped out of the reference margin.
	 *
	 * It is the app's own `ArticleReader` in annotation mode: the same comments
	 * as the split reader, at full width. The writing panel stays mounted
	 * beneath, so the pop-out preserves the writing context and returns to it.
	 */
	let {
		identity,
		onClose,
		textSize,
		theme,
		font,
		onTextSize,
		onTheme,
		onFont
	}: {
		identity: SourceIdentity;
		onClose: () => void;
		textSize: number;
		theme: ArticleTheme;
		font: ArticleFont;
		onTextSize: (direction: -1 | 1) => void;
		onTheme: (theme: ArticleTheme) => void;
		onFont: (font: ArticleFont) => void;
	} = $props();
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
				loadProblem = 'This saved source could not be loaded.';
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

	// A marked passage read from the Sources tab keeps its place in the full reader.
	$effect(() => {
		const loaded = source;
		const block = identity.blockIndex;
		if (!loaded || block === undefined) return;
		const timer = setTimeout(() => {
			document.querySelector(`.article-surface [data-block-index="${block}"]`)?.scrollIntoView({ block: 'center' });
		}, 0);
		return () => clearTimeout(timer);
	});

	async function create(mark: Omit<Mark, 'id'>) {
		const target = source;
		if (!target) return null;
		const saved = await createMark(target.id, mark);
		if (source === target && saved) marks = [...marks.filter((row) => row.id !== saved.id), saved];
		return saved ? { ...saved, sourceId: target.id } : null;
	}

	async function changeNote(id: string, text: string): Promise<void> {
		const target = source;
		if (!target) return;
		const saved = await noteMark(target.id, id, text);
		if (source !== target) return;
		if (saved) marks = marks.map((row) => row.id === id ? saved : row);
	}

	async function remove(id: string): Promise<void> {
		const target = source;
		if (!target || !confirm('Delete this annotation? Its highlight, comment and pins in every note will be removed.')) return;
		const deleted = await deleteMark(target.id, id);
		if (source !== target) return;
		if (deleted) marks = marks.filter((row) => row.id !== id);
	}
</script>

<div class="popout-reader">
	{#if loading}
		<div class="popout-message" role="status">
			<button class="quiet" onclick={onClose}>Back to the note</button>
			<p>Loading saved source…</p>
		</div>
	{:else if loadProblem}
		<div class="popout-message" role="status">
			<button class="quiet" onclick={onClose}>Back to the note</button>
			<p>{loadProblem}</p>
			<button class="quiet" onclick={() => revision++}>Retry source</button>
		</div>
	{:else if source}
		<ArticleReader
			item={source.item}
			marks={marks.map((mark) => ({ ...mark, sourceId: source!.id }))}
			{textSize}
			{theme}
			{font}
			timezone="UTC"
			annotationStudy
			backLabel="Back to the note"
			onClose={onClose}
			{onTextSize}
			{onTheme}
			{onFont}
			onCreate={create}
			onNote={changeNote}
			onDelete={remove}
		/>
	{/if}
</div>

<style>
	.popout-reader { position: fixed; inset: 0; z-index: 80; display: flex; flex-direction: column; }
	.popout-message { display: flex; align-items: center; gap: 10px; padding: 14px 18px; color: var(--n-muted); font: 13px/1.5 system-ui, sans-serif; }
	.popout-message p { margin: 0; }
</style>
