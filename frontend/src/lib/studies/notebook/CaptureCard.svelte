<script lang="ts">
	import { studySources, type StudyMark } from './fixtures';

	let { mark, kept, setAside = false, pinned = false, showComment = true, onKeep, onSetAside, onInspect }: {
		mark: StudyMark;
		kept: boolean;
		setAside?: boolean;
		pinned?: boolean;
		showComment?: boolean;
		onKeep: () => void;
		onSetAside: () => void;
		/** Opens the passage in the split reader. */
		onInspect: () => void;
	} = $props();
	const source = $derived(studySources.find((s) => s.id === mark.sourceId));
</script>

<article class={['capture', { 'pinned-capture': pinned, 'set-aside': setAside }]} data-testid={pinned ? 'kept-capture' : 'capture'}>
	{#if pinned}<p class="capture-origin">{source?.item.title}</p>{/if}
	<button class="capture-quote" onclick={onInspect} title="Open this passage beside your writing">“{mark.quote}”</button>
	{#if showComment && mark.note}<p class="capture-note">{#each mark.note.split('\n\n') as paragraph, i (i)}<span>{paragraph}</span>{/each}</p>{/if}
	<div class="capture-actions">
		<button class={{ kept }} aria-pressed={kept} aria-label={pinned ? 'Remove' : kept ? 'Kept' : 'Keep'} title={pinned ? 'Remove from this note' : kept ? 'Pinned to the top for this note' : 'Keep for this note'} onclick={onKeep}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4h6l-1 5.5 3 3V15H7v-2.5l3-3zM12 15v5" /></svg>
		</button>
		<button class="set-aside-action" aria-pressed={setAside} aria-label={setAside ? 'Bring back' : 'Set aside'} title={setAside ? 'Bring back into the list' : 'Set aside'} onclick={onSetAside}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h16M6 8v11h12V8M9 4h6l1 4H8zM10 12h4" /></svg>
		</button>
	</div>
</article>
