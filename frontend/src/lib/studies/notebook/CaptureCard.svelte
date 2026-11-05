<script lang="ts">
	import type { StudyMark } from './fixtures';

	let { mark, kept, setAside = false, pinned = false, showComment = true, sourceTitle = '', inspectLabel, busy = false, onKeep, onSetAside, onFind, onInspect }: {
		mark: StudyMark;
		kept: boolean;
		setAside?: boolean;
		pinned?: boolean;
		showComment?: boolean;
		sourceTitle?: string;
		inspectLabel?: string;
		busy?: boolean;
		onKeep: () => void;
		onSetAside?: () => void;
		/** Opens the passage in the split reader. */
		onInspect: () => void;
		/** Finds the other notes that pinned this mark. Omitted where it is not useful. */
		onFind?: () => void;
	} = $props();
</script>

<article class={['capture', { 'pinned-capture': pinned, 'set-aside': setAside }]} data-testid={pinned ? 'kept-capture' : 'capture'}>
	{#if pinned}<p class="capture-origin">{sourceTitle}</p>{/if}
	<button class="capture-quote" aria-label={inspectLabel ?? `Read the passage “${mark.quote}”`} title="Read the passage" onclick={onInspect}>“{mark.quote}”</button>
	{#if showComment && mark.note}<p class="capture-note">{#each mark.note.split('\n\n') as paragraph, i (i)}<span>{paragraph}</span>{/each}</p>{/if}
	<div class="capture-actions">
		<button class={{ kept }} aria-busy={busy} aria-pressed={kept} aria-label={kept ? 'Unpin' : 'Pin for this note'} title={kept ? 'Unpin' : 'Pin for this note'} onclick={onKeep}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4h6l-1 5.5 3 3V15H7v-2.5l3-3zM12 15v5" /></svg>
		</button>
		{#if onSetAside}<button class="set-aside-action" aria-pressed={setAside} aria-label={setAside ? 'Bring back' : 'Set aside'} title={setAside ? 'Bring back into the list' : 'Set aside'} onclick={onSetAside}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h16M6 8v11h12V8M9 4h6l1 4H8zM10 12h4" /></svg>
		</button>{/if}
		{#if onFind}<button class="find-action" aria-label="Find notes keeping this comment" title="Find notes keeping this comment" onclick={onFind}>
			<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6" /><path d="m20 20-3.5-3.5" /></svg>
		</button>{/if}
	</div>
</article>

<style>
	.capture-quote { margin: 0; padding: 0; border: 0; width: 100%; text-align: left; background: transparent; color: inherit; font: 13px/1.55 system-ui, sans-serif; cursor: pointer; }
	.capture-quote:hover { color: var(--n-accent); }
	.capture-quote:focus-visible { outline: 2px solid var(--n-accent); outline-offset: 2px; border-radius: 4px; }
	@media (hover: none), (pointer: coarse) {
		.capture-actions { position: static; justify-content: flex-end; margin-top: 8px; }
		.capture-actions button { min-width: 44px; min-height: 44px; }
		.capture-quote { min-height: 44px; }
	}
</style>
