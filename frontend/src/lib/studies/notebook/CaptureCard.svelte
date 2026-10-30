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
	<p class="capture-quote">“{mark.quote}”</p>
	<button class="capture-reveal" aria-label={inspectLabel} onclick={onInspect}>Show passage</button>
	{#if showComment && mark.note}<p class="capture-note">{#each mark.note.split('\n\n') as paragraph, i (i)}<span>{paragraph}</span>{/each}</p>{/if}
	<div class="capture-actions">
		<button class={{ kept }} disabled={busy} aria-busy={busy} aria-pressed={kept} aria-label={kept ? 'Unpin' : 'Pin for this note'} title={kept ? 'Unpin' : 'Pin for this note'} onclick={onKeep}>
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
	.capture-quote { margin: 0; }
	.capture-reveal { padding: 2px 0; border: 0; background: transparent; color: var(--n-accent); font: 11px/1.5 system-ui, sans-serif; text-decoration: underline; text-underline-offset: 3px; }
	@media (hover: none), (pointer: coarse) {
		.capture-actions { position: static; justify-content: flex-end; margin-top: 8px; }
		.capture-actions button { min-width: 44px; min-height: 44px; }
		.capture-quote { padding-right: 0; }
	}
</style>
