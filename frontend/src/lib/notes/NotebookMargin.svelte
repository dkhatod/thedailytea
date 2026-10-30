<script lang="ts">
	import type { KeptMaterial } from '../api/notes';
	import type { SourceIdentity } from '../api/itemVersions';
	import type { ReadingContext } from './readingContext';
	import { tick, untrack } from 'svelte';
	import NotebookSource from './NotebookSource.svelte';
	import SourceDiscovery from './SourceDiscovery.svelte';
	import NotebookComments from './NotebookComments.svelte';
	import NotebookLinks from './NotebookLinks.svelte';
	import NoteText from '../studies/notebook/NoteText.svelte';
	import type { NoteDraft } from './syncQueue';
	import { asStudyNote } from './adapter';
	import { readAsideIds, writeAsideIds } from './aside';
	import { clearAside, setAside } from '../api/notes';
	import { intentFor, withPending, type MemberIntent } from './pendingSet';
	import { IntentQueue } from './intentQueue.svelte';
	import { emptySourceDraft, type SourceDraft } from '../studies/notebook/sourceDraft';

	let { noteKey, notes, referenceKey = null, onReadNote, onBackReference, onEditReference, kept, loading = false, problem = null, onRetry, onClose, onKeepMark, onReleaseMark, onReleaseSource, onKeepSource, onChanged, userId = null, onPopOut, onFind, readingContext = null }: {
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
		onKeepSource?: (id: string) => Promise<boolean>;
		onChanged?: () => void;
		/** The account this device file belongs to; without it, set aside is local to the session. */
		userId?: string | null;
		/** Opens the saved source in the full reader over the writing. */
		onPopOut?: (identity: SourceIdentity) => void;
		/** Finds the other notes that pinned a mark. */
		onFind?: (id: string) => void;
		readingContext?: ReadingContext | null;
	} = $props();
	const sections = ['comments', 'sources', 'links'] as const;
	let tab = $state<typeof sections[number]>('comments');
	const studyNotes = $derived(notes.map(note => asStudyNote(note, null)));
	const reference = $derived(studyNotes.find(note => note.id === referenceKey));
	let tabs = $state<HTMLDivElement>();
	let reading = $state<{ key: string; identity: SourceIdentity; preview?: boolean } | null>(null);
	// One attached article expands inline at a time; the rest stay listed.
	let expandedItem = $state<string | null>(null);
	let discoveryKey = $state<string | null>(null);
	let discovery = $state<SourceDiscovery>();
	let discoveryReturn: HTMLElement | null = null;
	let sourceNavigation = $state<HTMLDivElement>();
	let marginRoot = $state<HTMLDivElement>();
	const discovering = $derived(discoveryKey !== null && discoveryKey === noteKey);
	const canAttach = $derived(Boolean(noteKey && userId && notes.some(note => note.key === noteKey && note.id) && onKeepSource));
	$effect(() => {
		const current = noteKey;
		if (discoveryKey !== null && discoveryKey !== current) { discoveryKey = null; reading = null; }
		// Untrack: only reset on note change, not when the reader toggles a row.
		if (untrack(() => expandedItem) !== null) expandedItem = null;
	});

	export async function openDiscovery(invoker?: HTMLElement) {
		if (!noteKey) return;
		const alreadyOpen = discovering;
		discoveryReturn = invoker ?? null;
		discoveryKey = noteKey;
		reading = null;
		tab = 'sources';
		if (alreadyOpen) await discovery?.focusSearch();
	}
	async function closeDiscovery() {
		discoveryKey = null;
		reading = null;
		await tick();
		if (discoveryReturn?.isConnected && !discoveryReturn.closest('[inert]')) discoveryReturn.focus();
		else tabs?.querySelector<HTMLButtonElement>('#margin-sources')?.focus();
	}
	export function handleEscape(event: KeyboardEvent): boolean {
		if (event.key !== 'Escape' || event.isComposing || event.keyCode === 229 || !discovering || !marginRoot?.contains(document.activeElement)) return false;
		if (previewing) void backFromSource();
		else void closeDiscovery();
		return true;
	}
	function sourceKeydown(event: KeyboardEvent) {
		if (event.defaultPrevented || !previewing || !sourceNavigation?.contains(document.activeElement) || event.isComposing || event.keyCode === 229 || event.key !== 'Escape') return;
		event.preventDefault();
		event.stopImmediatePropagation();
		void backFromSource();
	}
	async function backFromSource() {
		const preview = reading?.preview;
		reading = null;
		if (preview) await discovery?.restoreFocus();
	}
	function preview(identity: SourceIdentity) {
		if (noteKey) reading = { key: noteKey, identity, preview: true };
	}
	let drafts = $state<Record<string, SourceDraft>>({});
	function sourceDraft(versionId: string): SourceDraft {
		if (!drafts[versionId]) drafts[versionId] = emptySourceDraft();
		return drafts[versionId];
	}
	const opened = $derived(reading?.key === noteKey ? reading?.identity : null);
	const previewing = $derived(Boolean(opened && reading?.preview && discovering));
	const versions = $derived([...new Map((kept?.marks ?? []).map((mark) => [mark.itemVersionId, mark])).values()]);

	// Set aside is a per-note judgment. A saved note keeps it in the database beside
	// its pins, so it follows the reader across devices; a device-only note has no
	// server row to hold it, so it stays local.
	const activeId = $derived(notes.find((note) => note.key === noteKey)?.id ?? null);
	let deviceAside = $state<string[]>([]);
	// Set-aside has the same shape as a pin: paint the reader's judgment, then let the
	// server's list settle it. A read that has not caught up must not undo it.
	const asideQueue = new IntentQueue();

	$effect(() => {
		const key = noteKey;
		const user = userId;
		asideQueue.reset();
		if (!key || !user) {
			deviceAside = [];
			return;
		}
		deviceAside = readAsideIds(user, key, localStorage);
	});

	const asideServer = $derived(activeId ? (kept?.aside ?? []) : deviceAside);
	const asideIds = $derived(withPending(asideServer, asideQueue.intents));
	$effect(() => asideQueue.settle(asideServer));

	function asideToggle(id: string): void {
		asideQueue.ask(id, intentFor(asideIds.includes(id)), sendAside);
	}
	function asideClear(id: string): void {
		if (asideIds.includes(id)) asideToggle(id);
	}
	/** A device-only note has no server row, so its stored list is the answer. */
	async function sendAside(id: string, intent: MemberIntent): Promise<boolean> {
		if (!activeId) {
			persistDeviceAside(asideIds);
			return true;
		}
		const ok = intent === 'add' ? await setAside(activeId, id) : await clearAside(activeId, id);
		if (ok) onChanged?.();
		return ok;
	}
	/** The stored list already holds the intent, so `settle` clears it on the next read. */
	function persistDeviceAside(next: string[]) {
		const key = noteKey;
		const user = userId;
		if (!key || !user) return;
		deviceAside = next;
		writeAsideIds(user, key, next, localStorage);
	}

	function read(identity: SourceIdentity) {
		if (noteKey) { reading = { key: noteKey, identity }; tab = 'sources'; }
	}
	function navigateTabs(event: KeyboardEvent) {
		if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
		event.preventDefault();
		tab = event.key === 'Home' ? sections[0] : event.key === 'End' ? sections.at(-1)! : sections[(sections.indexOf(tab) + (event.key === 'ArrowRight' ? 1 : sections.length - 1)) % sections.length];
		reading = null;
		discoveryKey = null;
		tabs?.querySelector<HTMLButtonElement>(`#margin-${tab}`)?.focus();
	}
</script>

<svelte:window onkeydown={sourceKeydown} />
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
<div class="margin-current" bind:this={marginRoot} hidden={referenceKey !== null} inert={referenceKey !== null}>
<div class="margin-tabs" role="tablist" aria-label="Margin sections" bind:this={tabs}>
	{#each sections as name (name)}
		<button id="margin-{name}" role="tab" aria-selected={tab === name} aria-controls="notebook-{name}" tabindex={tab === name ? 0 : -1} onclick={() => { tab = name; reading = null; discoveryKey = null; }} onkeydown={navigateTabs}>{name === 'comments' ? 'Comments' : name === 'sources' ? 'Sources' : 'Links'}</button>
	{/each}
	<button class="icon-button margin-close" aria-label="Close reference margin" onclick={onClose}>×</button>
</div>
<div class={['margin-body', { 'reading-source': Boolean(opened) || discovering }]} id="notebook-{tab}" role="tabpanel" aria-labelledby="margin-{tab}" tabindex="0">
	{#if discovering}
		<div class="discovery-host" hidden={previewing} inert={previewing}>
			{#key discoveryKey}<SourceDiscovery bind:this={discovery} {kept} keptLoading={loading} keptProblem={problem} onRetryKept={onRetry} {canAttach} onAttach={onKeepSource} onPreview={preview} onClose={closeDiscovery} />{/key}
		</div>
	{/if}
	{#if opened}
		<div class="source-navigation-host" bind:this={sourceNavigation}><NotebookSource identity={opened} {sourceDraft} onClose={backFromSource} backLabel={previewing ? 'Back to results' : 'Back to sources'} onDeleted={onChanged} onPopOut={onPopOut ? () => { if (opened && onPopOut) onPopOut(opened); } : undefined} /></div>
	{:else if discovering}
		<!-- The discovery stays mounted during kept reload and source preview. -->
	{:else if tab === 'links'}
		<NotebookLinks {noteKey} {notes} {kept} {loading} {problem} onRetryKept={onRetry} onRead={onReadNote} />
	{:else if tab === 'sources'}
		{#if noteKey}<button class="quiet add-source" onclick={(event) => openDiscovery(event.currentTarget)}>Add source</button>{/if}
		{#if loading}<div class="kept-skeleton" aria-hidden="true"><span class="sk-line" style="width:62%"></span><span class="sk-line" style="width:88%"></span><span class="sk-line" style="width:45%"></span></div>{/if}
		{#if problem}<div role="status"><p class="empty-copy">{problem}</p>{#if onRetry}<button class="quiet" onclick={onRetry}>Retry kept reading</button>{/if}</div>{/if}
		{#if kept?.sources.length}
			<section aria-label="Attached articles">
				<p class="link-heading">Attached articles</p>
				{#each kept.sources as source (source.itemId)}
					{@const title = source.itemTitle ?? 'A story'}
					{@const identity: SourceIdentity = { kind: 'item', id: source.itemId, title }}
					{@const open = expandedItem === source.itemId}
					<div class="source-card">
						<div class="source-head">
							<button type="button" class="source-toggle" aria-label={`Read latest saved version of ${title}`} aria-expanded={open} aria-controls={`source-inline-${source.itemId}`} onclick={() => (expandedItem = open ? null : source.itemId)}>
								<svg class="chevron" class:open viewBox="0 0 16 16" aria-hidden="true"><path d="M6 4l4 4-4 4" /></svg>
								<span class="source-title">{title}</span>
							</button>
							{#if onReleaseSource}
								<button type="button" class="quiet detach" title="Detach this article from the note" aria-label="Detach {title}" onclick={() => { if (open) expandedItem = null; void onReleaseSource?.(source.itemId); }}>Detach</button>
							{/if}
						</div>
						<p class="source-version">Latest saved version</p>
						{#if open}
							<div id={`source-inline-${source.itemId}`} class="source-inline-host">
								<NotebookSource identity={identity} {sourceDraft} onClose={() => (expandedItem = null)} backLabel="Back to sources" onDeleted={onChanged} onPopOut={onPopOut ? () => onPopOut(identity) : undefined} />
							</div>
						{/if}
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
		{#if !loading && !problem && !kept?.sources.length && !versions.length}<p class="empty-copy">No sources attached. Keep a passage or article from the reading to bring it here.</p>{/if}
	{:else if loading}
		<div class="kept-skeleton" aria-hidden="true"><span class="sk-line" style="width:62%"></span><span class="sk-line" style="width:88%"></span><span class="sk-line" style="width:45%"></span></div>
	{:else if problem}
		<div role="status"><p class="empty-copy">{problem}</p>{#if onRetry}<button class="quiet" onclick={onRetry}>Retry kept reading</button>{/if}</div>
	{:else if kept && (kept.marks.length > 0 || kept.sources.length > 0)}
		<NotebookComments {noteKey} {kept} {readingContext} onRead={read} {onKeepMark} {onReleaseMark} asideIds={asideIds} onAside={asideToggle} onAsidePinned={asideClear} {onFind} />
	{:else}
		<p class="empty-copy">Nothing kept yet. Keep a passage from the reading and it waits here.</p>
	{/if}
</div>
</div>

<style>
	.margin-current { display: flex; flex: 1; flex-direction: column; min-height: 0; }

	/* First-load placeholder: a few shimmering lines, shown only while the kept
	   material has no cached value yet. A cache hit renders real content instantly,
	   so this is rare and never covers a re-visit. */
	.kept-skeleton { display: flex; flex-direction: column; gap: 10px; padding: 6px 0 14px; }
	.sk-line { display: block; height: 11px; border-radius: 4px; background: var(--n-line); }
	@media (prefers-reduced-motion: no-preference) {
		.sk-line { background: linear-gradient(90deg, var(--n-line) 20%, var(--n-note) 50%, var(--n-line) 80%); background-size: 200% 100%; animation: sk-shimmer 1.1s ease-in-out infinite; }
	}
	@keyframes sk-shimmer { from { background-position: 130% 0; } to { background-position: -30% 0; } }
	.discovery-host { height: 100%; overflow: auto; }
	.source-navigation-host { height: 100%; min-height: 0; }
	.discovery-host[hidden] { display: none; }
	.add-source { margin-bottom: 18px; }
	@media (hover: none), (pointer: coarse) { .add-source { min-height: 44px; } }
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

	/* Attached articles are a list that expands in place: the source text and
	   its comments open below the row, so the list never disappears. */
	.source-card { border: 1px solid var(--n-line); border-radius: 8px; margin-bottom: 14px; overflow: hidden; background: var(--n-bg); }
	.source-head { display: flex; align-items: center; gap: 8px; padding: 10px 12px 0; }
	.source-toggle { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; padding: 6px 0; border: 0; background: transparent; cursor: pointer; text-align: left; color: inherit; }
	.source-toggle .source-title { font: 600 16px/1.4 'Source Serif 4', Georgia, serif; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.source-toggle:hover .source-title { color: var(--n-accent); }
	.chevron { flex: none; width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; color: var(--n-muted); transition: transform 120ms ease; }
	.chevron.open { transform: rotate(90deg); }
	.detach { flex: none; }
	.source-card .source-version { margin: 0 12px 12px 34px; }
	.source-inline-host { height: min(56vh, 460px); min-height: 240px; border-top: 1px solid var(--n-line); background: var(--n-note); }
	@media (hover: none), (pointer: coarse) {
		.source-toggle { min-height: 44px; }
		.detach { min-width: 44px; min-height: 44px; }
	}
	@media (prefers-reduced-motion: reduce) { .chevron { transition: none; } }
</style>
