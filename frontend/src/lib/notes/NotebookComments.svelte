<script lang="ts">
	import { untrack } from 'svelte';
	import type { KeptMark, KeptMaterial } from '../api/notes';
	import type { ReadingContext } from './readingContext';
	import { loadSource, type SourceIdentity } from '../api/itemVersions';
	import { loadMarksResult } from '../api/highlights';
	import { sourceByIdentity, marksByVersion, swr } from './readingCache';
	import type { Mark } from '../reader/marks';
	import type { StudyMark } from '../studies/notebook/fixtures';
	import CaptureCard from '../studies/notebook/CaptureCard.svelte';
	import MarksList from '../studies/notebook/MarksList.svelte';

	let { noteKey, kept, onRead, onKeepMark, onReleaseMark, asideIds, onAside, onAsidePinned, onFind, readingContext = null }: {
		noteKey: string | null;
		kept: KeptMaterial;
		readingContext?: ReadingContext | null;
		onRead: (identity: SourceIdentity) => void;
		onKeepMark?: (id: string) => Promise<boolean>;
		onReleaseMark?: (id: string) => Promise<boolean>;
		/** Set-aside judgments, owned by the margin (device storage). */
		asideIds: string[];
		onAside?: (id: string) => void;
		/** A successful pin clears the judgment for that mark. */
		onAsidePinned?: (id: string) => void;
		/** Finds the other notes that pinned a mark. */
		onFind?: (id: string) => void;
	} = $props();

	type Source = { id: string; title: string; publication: string };
	type Result = { key: string | null; sources: Source[]; marks: StudyMark[]; failures: string[] };
	let result = $state.raw<Result | null>(null);
	let revision = $state(0);
	let mutationProblem = $state('');
	let busy = $state<Record<string, boolean>>({});
	const ready = $derived(result?.key === noteKey ? result : null);
	const byId = $derived(new Map((ready?.marks ?? []).map((mark) => [mark.id, mark])));
	// A pin paints on click; the server reconciles behind it. Cleared when a fresh
	// kept read arrives, so this overlay only ever covers one round trip.
	let optimistic = $state.raw<KeptMark[] | null>(null);
	const marks = $derived(optimistic ?? kept.marks);
	const pinnedIds = $derived(marks.map((mark) => mark.highlightId));
	const pending = $derived(Object.keys(busy).filter((id) => busy[id]));
	const pinned = $derived(marks.filter((mark) => !byId.has(mark.highlightId) || !!byId.get(mark.highlightId)?.note));
	const count = $derived((ready?.marks ?? []).filter((mark) => mark.note && (pinnedIds.includes(mark.id) || ready?.sources.some((source) => source.id === mark.sourceId))).length);
	const incomplete = $derived(!!ready?.failures.length || marks.some((mark) => !byId.has(mark.highlightId)));

	// The server's answer wins over the optimistic one.
	$effect(() => {
		kept;
		optimistic = null;
	});

	$effect(() => {
		const material = kept;
		const key = noteKey;
		const requestRevision = revision;
		const reading = readingContext;
		let current = true;
		// Keep the last reading on screen while this one reconciles. Only a different
		// note clears it; a pin or a refresh must not flash the margin back to a
		// loading state and pull the reader out of the flow.
		if (untrack(() => result?.key) !== key) {
			result = null;
			mutationProblem = '';
			busy = {};
			optimistic = null;
		}
		// An attached latest version and a historical pin can name the same version.
		// One request per version in this load; never borrow another note's cache.
		const loads = new Map<string, Promise<Mark[] | null>>();
		function annotations(id: string) {
			if (!loads.has(id)) loads.set(id, swr(`marks:${id}`, marksByVersion, () => loadMarksResult(id)));
			return loads.get(id)!;
		}
		void (async () => {
			const failures = new Map<string, string>();
			const attached = material.sources.map(async (entry) => {
				const content = await swr(`source:item:${entry.itemId}`, sourceByIdentity, () => loadSource({ kind: 'item', id: entry.itemId, title: entry.itemTitle ?? 'A story' }));
				if (!content) {
					failures.set(`item:${entry.itemId}`, entry.itemTitle ?? 'A story');
					return null;
				}
				const marks = await annotations(content.id);
				if (marks === null) { failures.set(content.id, content.item.title ?? 'A story'); return null; }
				return { source: { id: content.id, title: content.item.title ?? 'A story', publication: content.item.source ?? '' }, marks: marks.map((mark) => ({ ...mark, sourceId: content.id })) };
			});
			const versions = [...new Map(material.marks.map((mark) => [mark.itemVersionId, mark])).values()];
			const pins = versions.map(async (entry) => {
				const marks = await annotations(entry.itemVersionId);
				if (marks === null) { failures.set(entry.itemVersionId, entry.itemTitle ?? 'A story'); return []; }
				return marks.map((mark) => ({ ...mark, sourceId: entry.itemVersionId }));
			});
			const [groups, pinMarks] = await Promise.all([Promise.all(attached), Promise.all(pins)]);
			const sources = groups.flatMap((group) => group ? [group.source] : []);
			let readingMarks: StudyMark[] = [];
			// The article just read may be older than its latest-version attachment.
			if (reading?.versionId && material.sources.some((entry) => entry.itemId === reading.itemId) && !sources.some((source) => source.id === reading.versionId)) {
				const content = await swr(`source:version:${reading.versionId}`, sourceByIdentity, () => loadSource({ kind: 'version', id: reading.versionId, title: 'Reading version' }));
				if (content && content.itemId === reading.itemId) {
					const marks = await annotations(content.id);
					if (marks === null) failures.set(content.id, 'the article you read');
					else {
						sources.push({ id: content.id, title: `${content.item.title ?? 'A story'} (reading version)`, publication: content.item.source ?? '' });
						readingMarks = marks.map((mark) => ({ ...mark, sourceId: content.id }));
					}
				}
			}
			if (!current || requestRevision !== revision) return;
			const marks = [...new Map([...groups.flatMap((group) => group?.marks ?? []), ...pinMarks.flat(), ...readingMarks].map((mark) => [mark.id, mark])).values()];
			result = { key, sources, marks, failures: [...failures.values()] };
		})();
		return () => { current = false; };
	});

	/** The pin row the notebook would draw for a mark, so an optimistic pin reads
	 *  like a server one until the refresh lands. */
	function keptMarkFor(id: string): KeptMark | null {
		const mark = byId.get(id);
		if (!mark) return null;
		const source = ready?.sources.find((entry) => entry.id === mark.sourceId);
		return {
			highlightId: id,
			itemVersionId: mark.sourceId,
			blockIndex: mark.blockIndex,
			quote: mark.quote,
			colour: mark.colour,
			itemTitle: source?.title ?? null,
			itemUrl: null
		};
	}

	async function togglePin(id: string) {
		if (busy[id]) return;
		const key = noteKey;
		const release = pinnedIds.includes(id);
		busy[id] = true;
		mutationProblem = '';
		const previous = optimistic;
		// Paint the new list now; revert only if the server refuses it.
		const built = release ? null : keptMarkFor(id);
		if (release) optimistic = marks.filter((mark) => mark.highlightId !== id);
		else if (built) optimistic = [...marks, built];
		const changed = await (release ? onReleaseMark?.(id) : onKeepMark?.(id));
		if (noteKey !== key) return;
		busy[id] = false;
		if (!changed) {
			optimistic = previous;
			mutationProblem = 'The pin was not changed. Your kept reading is unchanged. Try again.';
		} else if (!release) onAsidePinned?.(id);
	}

	function inspect(mark: StudyMark, title: string) {
		onRead({ kind: 'version', id: mark.sourceId, title, blockIndex: mark.blockIndex });
	}
</script>

{#if !ready}
	<span class="caption" role="status">Loading comments…</span>
	<div class="comments-skeleton" aria-hidden="true">
		<div class="n-skel" style="height:64px"></div>
		<div class="n-skel" style="height:64px"></div>
		<div class="n-skel" style="height:64px; width:82%"></div>
	</div>
{:else}
	<p class="comments-count" role="status">{count} {incomplete ? 'loaded ' : ''}{count === 1 ? 'comment' : 'comments'}</p>
	{#if mutationProblem}<p class="empty-copy" role="status">{mutationProblem}</p>{/if}
	{#if ready.failures.length}
		<div class="comment-problems">
			{#each ready.failures as title, i (i)}<p class="empty-copy" role="status">Comments from {title} could not be loaded. Other reading is unchanged.</p>{/each}
			<button class="quiet" onclick={() => revision++}>Retry comments</button>
		</div>
	{/if}
{/if}
{#if pinned.length}
	<section class="kept-material" aria-label="Kept from the reading">
		<p class="pinned-heading">Pinned for this note</p>
		{#each pinned as entry (entry.highlightId)}
			{@const mark = byId.get(entry.highlightId) ?? { id: entry.highlightId, sourceId: entry.itemVersionId, blockIndex: entry.blockIndex, startOffset: 0, endOffset: entry.quote.length, quote: entry.quote, colour: entry.colour, note: null }}
			<CaptureCard {mark} sourceTitle={entry.itemTitle ?? 'A story'} inspectLabel="Read passage from {entry.itemTitle ?? 'A story'}" kept pinned busy={busy[mark.id] === true} onKeep={() => togglePin(mark.id)} onFind={onFind ? () => onFind(mark.id) : undefined} onInspect={() => inspect(mark, entry.itemTitle ?? 'A story')} />
			{#if ready && !byId.has(entry.highlightId)}<p class="empty-copy" role="status">Annotation details are unavailable. Your kept passage is unchanged.</p>{/if}
		{/each}
	</section>
{/if}
{#if ready?.sources.length}
	<MarksList sources={ready.sources} marks={ready.marks} kept={pinnedIds} setAside={asideIds} {pending} onKeep={togglePin} onSetAside={onAside} {onFind} onInspect={(mark) => inspect(mark, ready?.sources.find((source) => source.id === mark.sourceId)?.title ?? 'A story')} onOpenArticle={(id) => onRead({ kind: 'version', id, title: ready?.sources.find((source) => source.id === id)?.title ?? 'A story' })} />
{:else if ready && !kept.sources.length}
	<p class="empty-copy">Add a source to browse its comments. Pinned material stays here.</p>
{/if}

<style>
	.comment-problems { margin-bottom: 20px; }
	.comments-skeleton { display:flex; flex-direction:column; gap:10px; padding:2px 16px 16px; }
	.n-skel { border-radius:8px; background:var(--n-soft) linear-gradient(90deg, transparent 20%, color-mix(in srgb, var(--n-line) 60%, transparent) 50%, transparent 80%); background-size:200% 100%; animation:n-skel-sweep 1.2s linear infinite; }
	@keyframes n-skel-sweep { to { background-position:-200% 0; } }
</style>
