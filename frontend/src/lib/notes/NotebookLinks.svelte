<script lang="ts">
	import { untrack } from 'svelte';
	import type { KeptMaterial } from '../api/notes';
	import type { NoteDraft } from './syncQueue';
	import { asStudyNote } from './adapter';
	import { backlinks } from '../studies/notebook/noteLinks';
	import { relatedNotes, type ReadingCandidate } from './relatedNotes';

	let { noteKey, notes, kept, loading = false, problem = null, onRetryKept, onRead }: {
		noteKey: string | null;
		notes: NoteDraft[];
		kept: KeptMaterial | null;
		loading?: boolean;
		problem?: string | null;
		onRetryKept?: () => void;
		onRead: (key: string) => void;
	} = $props();
	const linked = $derived(backlinks(notes.map(note => asStudyNote(note, null)), noteKey ?? ''));
	// Primitive membership is stable during typing/saves; bodies and titles are not fetch keys.
	const membership = $derived(JSON.stringify(notes.flatMap(note => note.id && note.key !== noteKey ? [{ key: note.key, id: note.id }] : [])));
	const identity = $derived(JSON.stringify([noteKey, membership, kept?.sources.map(source => source.itemId), kept?.marks.map(mark => mark.itemVersionId)]));
	let retry = $state(0);
	let result = $state<{ identity: string; keys: string[]; incomplete: boolean; pending: boolean }>({ identity: '', keys: [], incomplete: false, pending: false });
	const related = $derived(result.identity === identity ? notes.filter(note => result.keys.includes(note.key)) : []);

	$effect(() => {
		const candidates = JSON.parse(membership) as ReadingCandidate[];
		const current = kept;
		const owner = noteKey;
		const context = identity;
		const unavailable = loading || problem;
		void retry;
		const controller = new AbortController();
		const keys = untrack(() => result.identity === context ? result.keys : []);
		result = { identity: context, keys, incomplete: false, pending: Boolean(current && !unavailable) };
		if (owner && current && !unavailable) untrack(() => {
			void relatedNotes(current, candidates, controller.signal).then(outcome => {
				if (outcome && !controller.signal.aborted) result = { identity: context, ...outcome, pending: false };
			});
		});
		return () => controller.abort();
	});
</script>

<div class="links-pane">
	<section aria-label="Linked from other notes">
		<p class="link-heading">Linked from other notes</p>
		{#each linked as note (note.id)}
			<button class="link-row" aria-label="Read {note.title || 'Untitled note'} in the margin" onclick={() => onRead(note.id)}>{note.title || 'Untitled note'}<span aria-hidden="true">↗</span></button>
		{:else}<p class="empty-copy">Nothing links here yet. Type [[ in the editor to connect notes.</p>{/each}
	</section>
	<section aria-label="Built from the same reading">
		<p class="link-heading">Built from the same reading</p>
		<p class="link-note">Notes that share saved articles or passages.</p>
		{#each related as note (note.key)}
			<button class="link-row" aria-label="Read {note.title || 'Untitled note'} in the margin" onclick={() => onRead(note.key)}>{note.title || 'Untitled note'}<span aria-hidden="true">↗</span></button>
		{/each}
		{#if loading || (result.identity === identity && result.pending)}
			<p class="empty-copy" role="status">Checking reading relationships…</p>
		{:else if problem}
			<p class="empty-copy" role="status">{problem}</p>
			{#if onRetryKept}<button class="quiet" onclick={onRetryKept}>Retry kept reading</button>{/if}
		{:else if result.identity === identity && result.incomplete}
			<p class="empty-copy" role="status">Some reading relationships could not be checked.</p>
			<button class="quiet" onclick={() => retry++}>Retry reading relationships</button>
		{:else if !kept}<p class="empty-copy">Open a note with saved reading to find related notes.</p>
		{:else if !related.length}<p class="empty-copy">No other note uses these sources yet.</p>{/if}
	</section>
</div>

<style>
	section + section { margin-top: 26px; }
	.link-row { overflow-wrap: anywhere; }
	@media (hover: none), (pointer: coarse) {
		.link-row, .quiet { min-height: 44px; }
	}
</style>
