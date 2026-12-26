<script lang="ts">
	   
                                                                       
                                                                       
                                                                        
                                                                    
                                                                      
                                                                      
                                                                     
    
	import { cx } from './cloth';
	import { IC } from './icons';
	import { essentialsOf, KIND_LABELS, type SectionRow, type SourceRow } from './types';

	interface Props {
		source: SourceRow;
		paperName: string;
		sections: SectionRow[];
		clothOf: (sectionId: string | null) => string;
		sectionPath: (sectionId: string | null) => string;
		onClose: () => void;
		onMove: (anchor: HTMLElement) => void;
		onSetTreatment: (treatment: 'always_feature' | 'list_only' | null) => void;
		onSetMuted: (muted: boolean) => void;
		onSetLater: (on: boolean, why?: 'look' | 'fix') => void;
		onRetry: () => void;
		onRemove: () => void;
		onAddTag?: (tag: string) => void;
		onRemoveTag?: (tag: string) => void;
	}

	let {
		source: s, paperName, clothOf, sectionPath, onClose, onMove, onSetTreatment,
		onSetMuted, onSetLater, onRetry, onRemove, onAddTag, onRemoveTag
	}: Props = $props();

	const ck = $derived(clothOf(s.desk));
	const essential = $derived(essentialsOf(s));
	const initial = (name: string) => (name.trim()[0] || '?').toUpperCase();
	const kindText = $derived(s.kinds.map((k) => KIND_LABELS[k] ?? k).join(' · ') || 'Source');

	let tagDraft = $state('');
	const dotStyle = $derived(s.desk ? cx(clothOf(s.desk)) : '');

	function submitTag(e: SubmitEvent) {
		e.preventDefault();
		const v = tagDraft.trim();
		if (!v || !onAddTag) return;
		onAddTag(v);
		tagDraft = '';
	}
</script>

<div class="slip-band" style={cx(ck)}>
	<span class="mark" style={cx(ck)}>{initial(s.name)}</span>
	<div class="sb-t">
		<h2>{s.name}</h2>
		<div class="by">
			{kindText}{#if s.quiet} · nothing new lately{/if}{#if s.muted} · muted{/if}
		</div>
	</div>
	{#if s.url}
		<a class="iconbtn on-cloth" href={s.url} target="_blank" rel="noopener noreferrer" aria-label="Open {s.name} in a new tab" title="Open source">{@html IC.ext}</a>
	{/if}
	<button class="iconbtn on-cloth" aria-label="Close" title="Close (Esc)" onclick={onClose}>{@html IC.x}</button>
</div>

<div class="slip-body">
	{#if s.failing}
		<div class="hbar">
			{@html IC.warn}<span>Couldn’t check this source.</span>
			<button class="btn" onclick={onRetry}>Retry</button>
			{#if !s.later}<button class="btn" onclick={() => onSetLater(true, 'fix')}>Fix later</button>{/if}
		</div>
	{/if}

	<section>
		<div class="shead"><h4>Prints in {paperName}</h4></div>
		<div class="where">
			{#if s.desk}<i class="dd" style={dotStyle}></i>{:else}<i class="dd off"></i>{/if}
			<b>{sectionPath(s.desk)}</b>
			<button class="btn" onclick={(e) => onMove(e.currentTarget)}>{@html IC.move}{s.desk ? 'Move' : 'Choose a section'}</button>
		</div>
		{#if s.later}
			<div class="laterrow">
				<span>{s.later.why === 'fix' ? 'Broken · parked to fix later' : 'Saved for later'}</span>
				<button class="btn quiet" onclick={() => onSetLater(false)}>Back to inbox</button>
			</div>
		{:else}
			<div class="laterrow">
				<span>Not now?</span>
				<button class="btn quiet" onclick={() => onSetLater(true, 'look')}>Look at this later</button>
			</div>
		{/if}
	</section>

	<section>
		<div class="switch">
			<span>{#if essential}<i class="ribbon-big"></i>{/if}<span class="inkline">Essential</span></span>
			<button
				class="sw"
				role="switch"
				aria-checked={essential}
				aria-label="Essential"
				onclick={() => onSetTreatment(essential ? null : 'always_feature')}
			></button>
		</div>
		<div class="note">{essential ? 'On. It can take the feature place in a paper.' : 'Off. A stronger piece can take its room.'}</div>
		<div class="switch">
			<span class="inkline">List only</span>
			<button
				class="sw"
				role="switch"
				aria-checked={s.treatment === 'list_only'}
				aria-label="List only"
				onclick={() => onSetTreatment(s.treatment === 'list_only' ? null : 'list_only')}
			></button>
		</div>
		<div class="note">List-only pieces appear in contents, never as the feature.</div>
		<div class="switch">
			<span class="inkline">Muted</span>
			<button
				class="sw"
				role="switch"
				aria-checked={s.muted}
				aria-label="Muted"
				onclick={() => onSetMuted(!s.muted)}
			></button>
		</div>
		<div class="note">Muted sources stay in your library but don’t print in this paper.</div>
	</section>

	<section>
		<h4>Labels</h4>
		<div class="chips">
			{#each s.tags as t (t)}
				<span class="chip">{t}{#if onRemoveTag}<button aria-label="Remove label {t}" style="display:inline-grid;margin-right:-.125rem" onclick={() => onRemoveTag?.(t)}>{@html IC.x}</button>{/if}</span>
			{/each}
			{#if onAddTag}
				<form class="addlabel" onsubmit={submitTag}>
					<input aria-label="Add a label" placeholder="Add label" bind:value={tagDraft} autocomplete="off" spellcheck="false" />
				</form>
			{/if}
		</div>
	</section>

	<section class="foot">
		<button class="btn quiet danger" title="Remove from {paperName}" aria-label="Remove from {paperName}" onclick={onRemove}>{@html IC.trash}Remove</button>
	</section>
</div>
