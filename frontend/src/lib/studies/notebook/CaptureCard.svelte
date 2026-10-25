<script lang="ts">
	import { studySources, type StudyMark } from './fixtures';

	let { mark, kept, pinned = false, showComment = true, onKeep, onInspect, onRead }: {
		mark: StudyMark;
		kept: boolean;
		pinned?: boolean;
		showComment?: boolean;
		onKeep: () => void;
		onInspect: () => void;
		onRead: () => void;
	} = $props();
	const source = $derived(studySources.find((s) => s.id === mark.sourceId));
</script>

<article class={['capture', { 'pinned-capture': pinned }]} data-testid={pinned ? 'kept-capture' : 'capture'}>
	{#if pinned}<p class="capture-origin">{source?.item.title}</p>{/if}
	<button class="capture-quote" onclick={onInspect}>“{mark.quote}”</button>
	{#if showComment && mark.note}<p>{mark.note}</p>{/if}
	<div class="capture-actions">
		<button class={{ kept }} aria-label={pinned ? 'Remove from references' : undefined} onclick={onKeep}>{pinned ? 'Remove' : kept ? 'Kept for reference ✓' : 'Keep for reference'}</button>
		<button aria-label="Read passage in {source?.item.title}" title="Open this passage in the full reader" onclick={onRead}>Read ↗</button>
	</div>
</article>
