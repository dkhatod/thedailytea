<script lang="ts">
	import type { KeptMaterial } from '../api/notes';
	import type { SourceIdentity } from '../api/itemVersions';
	import NotebookSource from './NotebookSource.svelte';
	import NotebookComments from './NotebookComments.svelte';
	import NotebookLinks from './NotebookLinks.svelte';
	import NoteText from '../studies/notebook/NoteText.svelte';
	import type { NoteDraft } from './syncQueue';
	import { asStudyNote } from './adapter';
	import { readAsideIds, writeAsideIds } from './aside';
	import { emptySourceDraft, type SourceDraft } from '../studies/notebook/sourceDraft';

	let { noteKey, notes, referenceKey = null, onReadNote, onBackReference, onEditReference, kept, loading = false, problem = null, onRetry, onClose, onKeepMark, onReleaseMark, onReleaseSource, onChanged, userId = null, onPopOut }: {
		noteKey: string | null;
		notes: NoteDraft[];
		referenceKey?: string | null;
		onReadNote: (key: string) => void;
		onBackReference: () => void;
		onEditReference: (key: string) => void;
		kept: KeptMaterial | null;
		loading?: boolean;
		problem?: string | null;
		onRetry?: () => void;
		onClose: () => void;
		onKeepMark?: (id: string) => Promise<boolean>;
		onReleaseMark?: (id: string) => Promise<boolean>;
		onReleaseSource?: (id: string) => void;
		onChanged?: () => void;
		/** The account this device file belongs to; without it, set aside is local to the session. */
		userId?: string | null;
		/** Opens the saved source in the full reader over the writing. */
		onPopOut?: (identity: SourceIdentity) => void;
	} = $props();
	const sections = ['comments', 'sources', 'links'] as const;
	let tab = $state<typeof sections[number]>('comments');
	const studyNotes = $derived(notes.map(note => asStudyNote(note, null)));
	const reference = $derived(studyNotes.find(note => note.id === referenceKey));
	let tabs = $state<HTMLDivElement>();
	let reading = $state<{ key: string; identity: SourceIdentity } | null>(null);
	let drafts = $state<Record<string, SourceDraft>>({});
	function sourceDraft(versionId: string): SourceDraft {
		if (!drafts[versionId]) drafts[versionId] = emptySourceDraft();
		return drafts[versionId];
	}
	const opened = $derived(reading?.key === noteKey ? reading?.identity : null);
	const versions = $derived([...new Map((kept?.marks ?? []).map((mark) => [mark.itemVersionId, mark])).values()]);

	// Set aside is a device judgment per note: load it on note switch, write it on change.
	let asideIds = $state<string[]>([]);
	$effect(() => {
		const key = noteKey;
		const user = userId;
		if (!key || !user) {
			asideIds = [];
			return;
		}
		asideIds = readAsideIds(user, key, localStorage);
	});
	function persistAside(next: string[]) {
		const key = noteKey;
		const user = userId;
		if (!key || !user) return;
		asideIds = next;
		writeAsideIds(user, key, next, localStorage);
	}
	function asideToggle(id: string) {
		persistAside(asideIds.includes(id) ? asideIds.filter((value) => value !== id) : [...asideIds, id]);
	}
	function asideClear(id: string) {
		if (!asideIds.includes(id)) return;
		persistAside(asideIds.filter((value) => value !== id));
	}

	function read(identity: SourceIdentity) {
		if (noteKey) { reading = { key: noteKey, identity }; tab = 'sources'; }
	}
	function navigateTabs(event: KeyboardEvent) {
		if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
		event.preventDefault();
		tab = event.key === 'Home' ? sections[0] : event.key === 'End' ? sections.at(-1)! : sections[(sections.indexOf(tab) + (event.key === 'ArrowRight' ? 1 : sections.length - 1)) % sections.length];
		reading = null;
		tabs?.querySelector<HTMLButtonElement>(`#margin-${tab}`)?.focus();
	}
</script>

{#if referenceKey !== null}
	<div class="reference-heading">
		<button class="quiet" aria-label="Back to references" onclick={onBackReference}>← Back</button>
		<h2>Note reference</h2>
		<button class="icon-button margin-close" aria-label="Close reference margin" onclick={onClose}>×</button>
	</div>
	<div class="margin-body" role="region" aria-label="Note reference">
		{#if reference}
			<div class="note-preview">
				<h3 tabindex="-1">{reference.title || 'Untitled note'}</h3>
				<NoteText body={reference.body || 'This note has no writing yet.'} notes={studyNotes} onOpen={onReadNote} />
				<div class="note-preview-actions"><button class="quiet" onclick={() => onEditReference(reference.id)}>Edit this note</button></div>
			</div>
		{:else}<p class="empty-copy" role="status" tabindex="-1">This note is no longer available.</p>{/if}
	</div>
{/if}
<!-- Keep source-reader drafts mounted while another note is being previewed. -->
<div class="margin-current" hidden={referenceKey !== null} inert={referenceKey !== null}>
<div class="margin-tabs" role="tablist" aria-label="Margin sections" bind:this={tabs}>
	{#each sections as name (name)}
		<button id="margin-{name}" role="tab" aria-selected={tab === name} aria-controls="notebook-{name}" tabindex={tab === name ? 0 : -1} onclick={() => { tab = name; reading = null; }} onkeydown={navigateTabs}>{name === 'comments' ? 'Comments' : name === 'sources' ? 'Sources' : 'Links'}</button>
	{/each}
	<button class="icon-button margin-close" aria-label="Close reference margin" onclick={onClose}>×</button>
</div>
<div class={['margin-body', { 'reading-source': Boolean(opened) }]} id="notebook-{tab}" role="tabpanel" aria-labelledby="margin-{tab}" tabindex="0">
	{#if opened}
		<NotebookSource identity={opened} {sourceDraft} onClose={() => reading = null} onDeleted={onChanged} onPopOut={onPopOut ? () => { if (opened && onPopOut) onPopOut(opened); } : undefined} />
	{:else if tab === 'links'}
		<NotebookLinks {noteKey} {notes} {kept} {loading} {problem} onRetryKept={onRetry} onRead={onReadNote} />
	{:else if loading}
		<p class="empty-copy" role="status">Loading kept reading…</p>
	{:else if problem}
		<div role="status"><p class="empty-copy">{problem}</p>{#if onRetry}<button class="quiet" onclick={onRetry}>Retry kept reading</button>{/if}</div>
	{:else if tab === 'sources'}
		{#if kept?.sources.length}
			<section aria-label="Attached articles">
				<p class="link-heading">Attached articles</p>
				{#each kept.sources as source (source.itemId)}
					<div class="source-row">
						<button class="source-link" aria-label="Read latest saved version of {source.itemTitle ?? 'A story'}" onclick={() => read({ kind: 'item', id: source.itemId, title: source.itemTitle ?? 'A story' })}>{source.itemTitle ?? 'A story'}</button>
						<p class="source-version">Latest saved version</p>
						{#if onReleaseSource}<button class="quiet" onclick={() => onReleaseSource?.(source.itemId)}>Let go</button>{/if}
					</div>
				{/each}
			</section>
		{/if}
		{#if versions.length}
			<section aria-label="Kept passage versions">
				<p class="link-heading">Kept passage versions</p>
				{#each versions as mark (mark.itemVersionId)}
					<div class="source-row">
						<button class="source-link" aria-label="Read marked version of {mark.itemTitle ?? 'A story'}" onclick={() => read({ kind: 'version', id: mark.itemVersionId, title: mark.itemTitle ?? 'A story', blockIndex: mark.blockIndex })}>{mark.itemTitle ?? 'A story'}</button>
						<p class="source-version">Marked version</p>
					</div>
				{/each}
			</section>
		{/if}
		{#if !kept?.sources.length && !versions.length}<p class="empty-copy">No sources attached. Keep a passage or article from the reading to bring it here.</p>{/if}
	{:else if kept && (kept.marks.length > 0 || kept.sources.length > 0)}
		<NotebookComments {noteKey} {kept} onRead={read} {onKeepMark} {onReleaseMark} asideIds={asideIds} onAside={asideToggle} onAsidePinned={asideClear} />
	{:else}
		<p class="empty-copy">Nothing kept yet. Keep a passage from the reading and it waits here.</p>
	{/if}
</div>
</div>

<style>
	.margin-current { display: flex; flex: 1; flex-direction: column; min-height: 0; }
	.margin-current[hidden] { display: none; }
	.margin-close { margin-left: auto; }
	@media (hover: none), (pointer: coarse) {
		.reference-heading button, .note-preview-actions button { min-width: 44px; min-height: 44px; }
	}
	.margin-body.reading-source { padding: 0; overflow: hidden; }
	.source-link { padding: 0; border: 0; background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
	.source-link:hover { text-decoration: underline; text-underline-offset: 3px; }
	.source-row { margin-bottom: 18px; }
	.source-link { font: 600 17px/1.4 'Source Serif 4', Georgia, serif; }
	.source-version { margin: 4px 0; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
</style>
