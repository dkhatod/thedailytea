<script lang="ts">
	import { tick } from 'svelte';
	import { type Mark } from '../../reader/marks';
	import type { StudyNote } from './model';
	import { studySources, type StudyMark } from './fixtures';
	import { parkedIds } from './annotations';
	import { backlinks as notesLinkingTo } from './noteLinks';
	import SourceReader from './SourceReader.svelte';
	import NoteText from './NoteText.svelte';
	import MarksList from './MarksList.svelte';
	import CaptureCard from './CaptureCard.svelte';

	interface Props {
		notes: StudyNote[];
		marks: StudyMark[];
		activeId: string;
		referenceId: string | null;
		awaitingSource: boolean;
		inspectingSource: boolean;
		commentSources: { id: string; title: string; publication: string }[];
		countsText: string;
		intensity: 'quiet' | 'balanced' | 'visible';
		marginTab: 'marks' | 'sources' | 'links';
		splitSourceId: string;
		marginWidth: number;
		dragKeep: string | null;
		onOpenSources: () => void;
		onClose: () => void;
		onBackReference: () => void;
		onOpenLinked: (id: string, event: MouseEvent | undefined, asReference: boolean) => void;
		onKeep: (id: string) => void;
		onEditReference: (id: string) => void;
		onCreate: (mark: Omit<Mark, 'id'>, sourceId: string) => Promise<StudyMark>;
		onChangeNote: (id: string, note: string) => Promise<boolean | void>;
		onDelete: (id: string) => Promise<boolean | void>;
		onPopOut: (sourceId: string) => void;
		onAttachSource: (patch: Partial<StudyNote>) => void;
		onAddSource: () => void;
		onSetAside: (id: string) => void;
		onInspect: (mark: StudyMark) => void;
		onOpenInMargin: (sourceId: string, blockIndex?: number) => void;
		onOpenReference: (id: string) => void;
		onReorderKept: (overId: string) => void;
	}

	let {
		notes, marks, activeId, referenceId, awaitingSource, inspectingSource, commentSources, countsText, intensity,
		marginTab = $bindable(), splitSourceId = $bindable(), marginWidth = $bindable(), dragKeep = $bindable(), onOpenSources, onClose, onBackReference, onOpenLinked, onKeep,
		onEditReference, onCreate, onChangeNote, onDelete, onPopOut, onAttachSource, onAddSource, onSetAside,
		onInspect, onOpenInMargin, onOpenReference, onReorderKept
	}: Props = $props();

	const active = $derived(notes.find((n) => n.id === activeId)!);
	const attached = $derived(studySources.filter((s) => active.sources.includes(s.item.title!)).map((s) => ({ id: s.id, title: s.item.title!, publication: s.item.source })));
	const splitSource = $derived(studySources.find((s) => s.id === splitSourceId) ?? studySources[0]);
	const referenceNote = $derived(notes.find((n) => n.id === referenceId));
	const splitMarks = $derived(marks.filter((m) => m.sourceId === splitSourceId));
	const related = $derived(notes.filter((n) => n.saved && n.id !== activeId && active.sources.some((s) => n.sources.includes(s))));
	const backlinks = $derived(notesLinkingTo(notes, activeId).filter((note) => note.saved));
	const pinnedItems = $derived(active.kept.filter((id) => {
		const mark = marks.find((mark) => mark.id === id);
		return !mark || !!mark.note;
	}));
	const parkedMarkIds = $derived(parkedIds(active));

	function marginKeys(event: KeyboardEvent) {
		const tabs = ['marks', 'sources', 'links'] as const;
		const index = tabs.indexOf(marginTab);
		const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1
			: event.key === 'ArrowRight' ? (index + 1) % tabs.length
				: event.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length : -1;
		if (next < 0) return;
		event.preventDefault();
		if (tabs[next] === 'sources') onOpenSources();
		else marginTab = tabs[next];
		void tick().then(() => document.querySelector<HTMLButtonElement>('.margin-tabs [aria-selected="true"]')?.focus());
	}
</script>

<aside class="margin-pane" role="region" aria-label="Reference margin">
	<div tabindex="0" class="margin-divider" role="slider" aria-label="Margin width" aria-orientation="horizontal" aria-valuemin="300" aria-valuemax="560" aria-valuenow={marginWidth} onkeydown={(event) => { if (['ArrowLeft', 'ArrowRight'].includes(event.key)) { event.preventDefault(); marginWidth = Math.max(300, Math.min(560, marginWidth + (event.key === 'ArrowLeft' ? 20 : -20))); } }} onpointerdown={(event) => event.currentTarget.setPointerCapture(event.pointerId)} onpointermove={(event) => { if (event.currentTarget.hasPointerCapture(event.pointerId)) marginWidth = Math.max(300, Math.min(560, window.innerWidth - event.clientX)); }} onpointerup={(event) => { if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }}></div>
	{#if referenceNote}
		<div class="reference-heading"><button class="quiet" aria-label="Back" onclick={onBackReference}>← Back</button><h2>Note reference</h2><button class="icon-button margin-close" aria-label="Close margin" onclick={onClose}>×</button></div>
	{:else}
		<div class="margin-tabs" role="tablist" aria-label="Margin content">
			<button id="margin-tab-marks" role="tab" aria-controls="margin-panel" aria-selected={marginTab === 'marks'} tabindex={marginTab === 'marks' ? 0 : -1} onkeydown={marginKeys} onclick={() => (marginTab = 'marks')}>Comments</button>
			<button id="margin-tab-sources" role="tab" aria-controls="margin-panel" aria-selected={marginTab === 'sources'} tabindex={marginTab === 'sources' ? 0 : -1} onkeydown={marginKeys} onclick={onOpenSources}>Sources</button>
			<button id="margin-tab-links" role="tab" aria-controls="margin-panel" aria-selected={marginTab === 'links'} tabindex={marginTab === 'links' ? 0 : -1} onkeydown={marginKeys} onclick={() => (marginTab = 'links')}>Links</button>
			<button class="icon-button margin-close" aria-label="Close margin" onclick={onClose}>×</button>
		</div>
	{/if}

	<div class="margin-body" id="margin-panel" role={referenceNote ? undefined : 'tabpanel'} aria-labelledby={referenceNote ? undefined : `margin-tab-${marginTab}`}>
		{#if referenceNote}
			<div class="note-preview">
				<h3 tabindex="-1">{referenceNote.title}</h3>
				<NoteText body={referenceNote.body || 'This note has no writing yet.'} {notes} onOpen={(id, event) => onOpenLinked(id, event, true)} />
				<div class="note-preview-actions"><button class="quiet" disabled={awaitingSource} onclick={() => onKeep(referenceNote.id)}>{active.kept.includes(referenceNote.id) ? 'Unpin' : 'Pin for this note'}</button><button class="quiet" onclick={() => onEditReference(referenceNote.id)}>Edit this note</button></div>
			</div>
		{:else if marginTab === 'sources'}
			{#if attached.length || awaitingSource || inspectingSource}
				{#if inspectingSource && !awaitingSource && !attached.some((source) => source.id === splitSourceId)}<p class="source-context">Not attached to this note. <button onclick={() => onAttachSource({ sources: [...active.sources, splitSource.item.title!] })}>Add source</button></p>{/if}
			{#if attached.length > 1}
				<div class="source-picker" role="group" aria-label="Sources beside your writing">
					{#each attached as entry (entry.id)}
						<button aria-pressed={splitSourceId === entry.id} onclick={() => (splitSourceId = entry.id)}>{entry.title}</button>
					{/each}
				</div>
			{/if}
			{#key splitSourceId}
			<SourceReader
				source={splitSource}
				marks={splitMarks}
				{intensity}
				onCreate={(mark) => onCreate(mark, splitSourceId)}
				onChangeNote={onChangeNote}
				onDelete={onDelete}
				onPopOut={() => onPopOut(splitSourceId)}
				onClose={() => (marginTab = 'marks')}
			/>
			{/key}
			{:else}<p class="empty-copy">Add a source to read it beside your writing.</p><button class="quiet" onclick={onAddSource}>Add source</button>{/if}
		{:else if marginTab === 'links'}
			<section class="links-pane">
				<p class="link-heading"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7 0l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l1-1" /></svg>Linked from other notes</p>
				{#each backlinks as note (note.id)}<button class="link-row" onclick={(event) => onOpenLinked(note.id, event, true)}>{note.title}<span>↗</span></button>{:else}<p class="empty-copy">Nothing links here yet. Type [[ in the editor to connect notes.</p>{/each}
				<p class="link-heading"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16v12H4zM4 10h16" /></svg>Built from the same reading</p>
				<p class="link-note">Notes that share these sources.</p>
				{#each related as note (note.id)}<button class="link-row" onclick={(event) => onOpenLinked(note.id, event, true)}>{note.title}<span>↗</span></button>{:else}<p class="empty-copy">No other note uses these sources yet.</p>{/each}
			</section>
		{:else}
			<p class="comments-count" role="status">{countsText}</p>
			{#if pinnedItems.length}
				<section class="kept-material" role="list" aria-label="Pinned for this note">
					<p class="pinned-heading">Pinned for this note</p>
					{#each pinnedItems as id (id)}
						{@const mark = marks.find((m) => m.id === id)}
						{@const note = notes.find((n) => n.id === id)}
						{@const keptSource = studySources.find((s) => s.id === id)}
						<div class="kept-row" role="listitem" draggable="true"
							ondragstart={(event) => { dragKeep = id; event.dataTransfer?.setData('text/plain', id); }}
							ondragover={(event) => { event.preventDefault(); onReorderKept(id); }}
							ondragend={() => (dragKeep = null)}
						>
							{#if mark}<CaptureCard {mark} sourceTitle={studySources.find((source) => source.id === mark.sourceId)?.item.title ?? ''} kept pinned onKeep={() => onKeep(id)} onSetAside={() => onSetAside(id)} onInspect={() => onInspect(mark)} />
							{:else}<div class="kept-other"><button onclick={() => note ? onOpenReference(id) : keptSource && onOpenInMargin(keptSource.id)}>{note?.title || keptSource?.item.title || 'Unavailable reference'}</button><button aria-label="Unpin" onclick={() => onKeep(id)}>×</button></div>{/if}
						</div>
					{/each}
				</section>
			{/if}
			{#if commentSources.length}
				<MarksList
					sources={commentSources}
					{marks}
					kept={active.kept}
					setAside={parkedMarkIds}
					onOpenArticle={(sourceId, blockIndex) => onOpenInMargin(sourceId, blockIndex)}
					onInspect={onInspect}
					onKeep={onKeep}
					onSetAside={onSetAside}
				/>
			{:else if awaitingSource}
				<p class="empty-copy">Open the article you are reading, or add a source in Properties, to see its comments here.</p>
			{:else}
				<p class="empty-copy">Add a source to see its comments. Pinned material stays here.</p>
			{/if}
		{/if}
	</div>
</aside>
