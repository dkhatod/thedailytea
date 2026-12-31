<script lang="ts">
	   
                                                                       
                                                                        
                                                                       
                                                                    
                                                      
   
                                                                        
                                                             
                                                                       
                                                                          
    
	import { onMount } from 'svelte';

	import {
		destinationModel,
		extForWord,
		extListForPrefix,
		extWaitFor,
		initialOf,
		kindLabel,
		looksLikeUrl,
		parseShorthand,
		searchLibrary,
		sectionPath,
		treeOrderedSections,
		type DestinationModel,
		type DestinationSection
	} from './addFlow';
	import { clothKeyFor, cx } from './cloth';
	import { IC } from './icons';
	import { conditionLine, type RuleMatch, type ShelfRule } from './rules';
	import type { AddNewResult, SectionRow, SourceRow } from './types';

	let {
		open,
		paperName,
		sources,
		sections,
		rules,
		currentSectionId,
		onClose,
		onJump,
		onJumpSection,
		onAddExisting,
		onAddNew,
		onAutoFile
	}: {
		open: boolean;
		paperName: string;
		sources: SourceRow[];
		sections: SectionRow[];
		rules: readonly ShelfRule[];
		currentSectionId: string | null;
		onClose: () => void;
		onJump: (sourceId: string) => void;
		onJumpSection?: (sectionId: string) => void;
		onAddExisting: (sourceId: string, deskId: string | null) => void;
		onAddNew: (typed: string, deskId: string | null) => Promise<AddNewResult>;
		onAutoFile: (sourceId: string, match: RuleMatch) => void;
	} = $props();

	let typed = $state('');
	let chosen = $state<SourceRow | null>(null);
	let newStep = $state<{ typed: string; via: string | null } | null>(null);
	let destId = $state<string | null>(null);
	let active = $state(0);
	let busy = $state(false);
	let addError = $state('');
	let inputEl = $state<HTMLInputElement | null>(null);
	let dialogEl = $state<HTMLDivElement | null>(null);

	onMount(() => inputEl?.focus());

	const trimmed = $derived(typed.trim());
	const shorthand = $derived(parseShorthand(typed));
	const extWait = $derived(extWaitFor(typed));
	const extWord = $derived.by((): string | null => {
		const m = typed.trimStart().match(/^@(\w*)$/);
		return m ? (m[1] ?? '').toLowerCase() : null;
	});
	const extList = $derived(extWord === null ? [] : extListForPrefix(extWord));
	const unknownExt = $derived.by((): string | null => {
		if (chosen || newStep) return null;
		const m = typed.trimStart().match(/^@(\w+)\s/);
		if (!m || extForWord(m[1] ?? '')) return null;
		return m[1] ?? '';
	});
	const libMatches = $derived.by((): SourceRow[] => {
		if (chosen || newStep || !trimmed || trimmed.startsWith('@')) return [];
		return searchLibrary(trimmed, sources).slice(0, 6);
	});
	                                                            
	const sectionMatches = $derived.by((): DestinationSection[] => {
		if (chosen || newStep || !trimmed || trimmed.startsWith('@') || !onJumpSection) return [];
		const q = trimmed.toLowerCase();
		return treeOrderedSections(sections)
			.filter((d) => sectionPath(d.section.id, sections).toLowerCase().includes(q))
			.slice(0, 4);
	});
	const optionCount = $derived(extWord !== null ? extList.length : libMatches.length);
	const safeActive = $derived(optionCount ? Math.min(active, optionCount - 1) : 0);

	const modelNow = $derived.by((): DestinationModel | null => {
		if (chosen)
			return destinationModel({ candidate: chosen, sections, rules, currentSectionId });
		if (newStep)
			return destinationModel({ candidate: null, sections, rules, currentSectionId });
		return null;
	});
	const groups = $derived.by(
		(): { top: DestinationSection; kids: DestinationSection[] }[] => {
			const all = modelNow?.allSections ?? treeOrderedSections(sections);
			const out: { top: DestinationSection; kids: DestinationSection[] }[] = [];
			for (const item of all) {
				if (item.depth === 0) out.push({ top: item, kids: [] });
				else {
					const last = out[out.length - 1];
					if (last) last.kids.push(item);
				}
			}
			return out;
		}
	);

	const kindsNote = (s: SourceRow): string =>
		s.kinds.length ? s.kinds.map(kindLabel).join(' · ') : 'Source';

	const choose = (candidate: SourceRow) => {
		const model = destinationModel({ candidate, sections, rules, currentSectionId });
		if (candidate.inPaper) {
			chosen = candidate;
			newStep = null;
			destId = candidate.desk;
			return;
		}
		if (model.auto) {
			                                                                       
			onAutoFile(candidate.id, model.auto);
			onClose();
			return;
		}
		chosen = candidate;
		newStep = null;
		destId = model.preselectSectionId;
	};

	const enterNew = (effectiveTyped: string, via: string | null) => {
		newStep = { typed: effectiveTyped, via };
		chosen = null;
		addError = '';
		destId = destinationModel({
			candidate: null,
			sections,
			rules,
			currentSectionId
		}).preselectSectionId;
	};

	const confirmChosen = () => {
		if (!chosen || chosen.inPaper) return;
		onAddExisting(chosen.id, destId);
		onClose();
	};

	const confirmNew = async () => {
		if (!newStep || busy) return;
		const attempted = newStep;
		busy = true;
		addError = '';
		let result: AddNewResult | undefined;
		try {
			result = await onAddNew(attempted.typed, destId);
		} catch {
			result = { ok: false };
		}
		busy = false;
		if (newStep !== attempted) return;
		if (result?.ok) {
			onClose();
			return;
		}
		addError = result?.message?.trim() || 'Couldn’t add that. Check the link and try again.';
	};

	const editNewLink = () => {
		addError = '';
		newStep = null;
		requestAnimationFrame(() => {
			inputEl?.focus();
			inputEl?.select();
		});
	};

	const activate = () => {
		if (chosen) return confirmChosen();
		if (newStep) return void confirmNew();
		if (extWord !== null) {
			const ext = extList[safeActive];
			if (ext) {
				typed = `@${ext.key} `;
				active = 0;
				inputEl?.focus();
			}
			return;
		}
		if (shorthand) return enterNew(shorthand.url, shorthand.via);
		if (extWait) return;                              
		if (trimmed && looksLikeUrl(trimmed)) return enterNew(trimmed, null);
		const hit = libMatches[safeActive];
		if (hit) return choose(hit);
		if (trimmed) enterNew(trimmed, null);
	};

	const onInputKeydown = (e: KeyboardEvent) => {
		if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
			if (!optionCount) return;
			e.preventDefault();
			const dir = e.key === 'ArrowDown' ? 1 : -1;
			active = (safeActive + dir + optionCount) % optionCount;
		} else if (e.key === 'Enter') {
			e.preventDefault();
			activate();
		}
	};

	                                                                         
	const onLayerKeydown = (e: KeyboardEvent) => {
		if (e.key === 'Escape') {
			e.preventDefault();
			onClose();
			return;
		}
		if (e.key !== 'Tab' || !dialogEl) return;
		const focusable = [
			...dialogEl.querySelectorAll<HTMLElement>(
				'button:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex="0"]'
			)
		].filter((el) => el.offsetParent !== null || el === document.activeElement);
		if (!focusable.length) return;
		const first = focusable[0];
		const last = focusable[focusable.length - 1];
		if (e.shiftKey && document.activeElement === first) {
			e.preventDefault();
			last?.focus();
		} else if (!e.shiftKey && document.activeElement === last) {
			e.preventDefault();
			first?.focus();
		}
	};
</script>

{#snippet destList()}
	<div class="dest">
		<div class="dest-h">Put it in</div>
		<div class="destlist" role="listbox" aria-label="Choose a section">
			<button
				type="button"
				role="option"
				class="dopt uns"
				aria-selected={destId === null}
				onclick={() => (destId = null)}
			>
				<i class="dd off" aria-hidden="true"></i><span>{newStep ? 'Usual section' : 'Unsorted'}</span><small>{newStep ? 'chosen when checked' : 'decide later'}</small>
			</button>
			{#each groups as g (g.top.section.id)}
				<div class="dgrp">
					<button
						type="button"
						role="option"
						class="dopt top"
						aria-selected={destId === g.top.section.id}
						onclick={() => (destId = g.top.section.id)}
					>
						<i class="dd" style={cx(clothKeyFor(g.top.section.name))} aria-hidden="true"></i>
						<span>{g.top.section.name}</span>
						{#if g.top.section.hidden}<small>Hidden</small>{/if}
					</button>
					{#each g.kids as kid (kid.section.id)}
						<button
							type="button"
							role="option"
							class="dopt l1 kid"
							aria-selected={destId === kid.section.id}
							onclick={() => (destId = kid.section.id)}
						>
							<i class="dd" style={cx(clothKeyFor(kid.section.name))} aria-hidden="true"></i>
							<span>{kid.section.name}</span>
							{#if kid.section.hidden}<small>Hidden</small>{/if}
						</button>
					{/each}
				</div>
			{/each}
		</div>
	</div>
{/snippet}

{#if open}
	<div class="layer on">
		<div class="scrim" aria-hidden="true" onclick={onClose}></div>
		<div
			class="pop cmd ps-dialog"
			role="dialog"
			tabindex="-1"
			aria-label="Add source to {paperName}"
			bind:this={dialogEl}
			onkeydown={onLayerKeydown}
		>
			<div class="cmd-in">
				                                                                           
				{@html IC.search}
				<input
					bind:this={inputEl}
					bind:value={typed}
					aria-label="Paste a link, or type to find"
					placeholder="Paste a link, or type to find"
					autocomplete="off"
					spellcheck="false"
					oninput={() => {
						chosen = null;
						newStep = null;
						addError = '';
						active = 0;
					}}
					onkeydown={onInputKeydown}
				/>
				<button type="button" class="iconbtn" aria-label="Close" onclick={onClose}>
					                                                                           
					{@html IC.x}
				</button>
			</div>

			<div class="cmd-body" aria-live="polite">
				{#if chosen}
					<div class="res">
						<div class="res-head">
							<span class="mark" style={cx(clothKeyFor(chosen.name))}>{initialOf(chosen.name)}</span>
							<div>
								<h3>{chosen.name}</h3>
								{#if chosen.inPaper}
									<div class="note">
										Already following in {paperName} — {sectionPath(chosen.desk, sections)}
									</div>
								{:else}
									<div class="note">{kindsNote(chosen)}</div>
								{/if}
							</div>
						</div>

						{#if chosen.inPaper}
							<div class="acts">
								<button type="button" class="btn" onclick={onClose}>Close</button>
								<button
									type="button"
									class="btn primary"
									onclick={() => {
										const id = chosen?.id ?? '';
										onClose();
										if (id) onJump(id);
									}}>Show</button
								>
							</div>
						{:else}
							{#if modelNow && modelNow.suggestions.length}
								<div class="ps-sugg">
									<div class="dest-h">Suggested for this source</div>
									<div class="destlist ps-sugglist">
										{#each modelNow.suggestions as sugg (sugg.section.id)}
											<button
												type="button"
												class="dopt ps-suggbtn"
												aria-pressed={destId === sugg.section.id}
												onclick={() => (destId = sugg.section.id)}
											>
												<i
													class="dd"
													style={cx(clothKeyFor(sugg.section.name))}
													aria-hidden="true"
												></i>
												<span class="ps-suggname">{sugg.section.name}</span>
												{#each sugg.match.params.conditions as cond, ci (ci)}
													<span class="chip">{conditionLine(cond)}</span>
												{/each}
											</button>
										{/each}
									</div>
								</div>
							{/if}

							{@render destList()}

							<div class="changes" aria-label="What will change">
								<div class="add">
									<b>{paperName}</b> follows <b>{chosen.name}</b>.
									{#if destId}
										It goes to <b>{sectionPath(destId, sections)}</b>.
									{:else}
										It waits in <b>Unsorted</b> until you choose a section.
									{/if}
								</div>
								<div class="keep">Printed editions don't change.</div>
							</div>
							<div class="acts">
								<button type="button" class="btn" onclick={onClose}>Cancel</button>
								<button type="button" class="btn primary" onclick={confirmChosen}
									>Follow in {paperName}</button
								>
							</div>
						{/if}
					</div>
				{:else if newStep}
					<div class="res">
						<div>
							<div class="note">New source: <b>{newStep.typed}</b></div>
							{#if newStep.via}
								<div><span class="via">{newStep.via}</span></div>
							{/if}
							<div class="note">We'll check this link when you follow it.</div>
							{#if addError}
								<p class="ps-error" role="alert">{addError}</p>
							{/if}
						</div>

						{@render destList()}

						<div class="changes" aria-label="What will change">
							<div class="add">
								<b>{paperName}</b> follows this new source.
								{#if destId}
									It goes to <b>{sectionPath(destId, sections)}</b> once the link checks out.
								{:else}
									The paper files it under its usual section, chosen from its kind and tags when the link checks out; you can move it later.
								{/if}
							</div>
							<div class="keep">Printed editions don't change.</div>
						</div>
						<div class="acts">
							<button type="button" class="btn" onclick={onClose}>Cancel</button>
							<button type="button" class="btn" onclick={editNewLink}>Change link</button>
							<button
								type="button"
								class="btn primary"
								aria-disabled={busy}
								onclick={() => void confirmNew()}
								>{busy ? 'Checking…' : `Follow in ${paperName}`}</button
							>
						</div>
					</div>
				{:else if shorthand}
					<div class="cmd-hint">
						<div><span class="via">{shorthand.via}</span></div>
						<div>
							Press Enter to follow <b>{shorthand.url}</b> — we'll check it when you follow it.
						</div>
					</div>
				{:else if extWait}
					<div class="cmd-hint">
						<div>
							<b>{extWait.label}.</b> Now type the name, like
							<b>@{extWait.key} {extWait.example}</b>.
						</div>
					</div>
				{:else if extWord !== null && extList.length}
					<div class="found" role="listbox" aria-label="Shortcuts">
						{#each extList as ext, i (ext.key)}
							<button
								type="button"
								role="option"
								aria-selected={i === safeActive}
								onclick={() => {
									typed = `@${ext.key} `;
									active = 0;
									inputEl?.focus();
								}}
							>
								<span class="mark-s extm">@</span>
								<span>
									<b>@{ext.key}</b> <span class="note">{ext.hint}</span><br />
									<span class="note"
										>Type <b>@{ext.key} {ext.example}</b> for {ext.url(ext.example)}</span
									>
								</span>
							</button>
						{/each}
					</div>
				{:else if unknownExt}
					<div class="cmd-hint">
						<div>
							<b>No shortcut “@{unknownExt}”.</b> Try @substack, @youtube, @medium, @reddit or
							@bluesky.
						</div>
					</div>
				{:else}
					<div class="cmd-hint">
						<div>
							<b>Paste a link</b> to follow it in {paperName}. We check a new link before adding
							it and file it under its usual section; you can choose another or move it later.
						</div>
						<div>
							Type <kbd>@</kbd> for shortcuts, like <b>@substack velvetnoise</b>. Or type a name
							to find a source you already know, or jump to a section.
						</div>
					</div>
					{#if libMatches.length}
						<div class="found" role="listbox" aria-label="Sources you already know">
							{#each libMatches as s, i (s.id)}
								<button
									type="button"
									role="option"
									aria-selected={i === safeActive}
									onclick={() => choose(s)}
								>
									<span class="mark-s" style={cx(clothKeyFor(s.name))}>{initialOf(s.name)}</span>
									<span>
										<b>{s.name}</b><br />
										<span class="note"
											>{kindsNote(s)} · {s.inPaper
												? `In ${paperName}`
												: `Not in ${paperName} yet`}</span
										>
									</span>
								</button>
							{/each}
						</div>
					{/if}
					{#if sectionMatches.length}
						<div class="found" role="listbox" aria-label="Sections">
							{#each sectionMatches as d (d.section.id)}
								<button
									type="button"
									role="option"
									aria-selected={false}
									onclick={() => onJumpSection?.(d.section.id)}
								>
									<span class="mark-s" style={cx(clothKeyFor(d.section.name))}>{initialOf(d.section.name)}</span>
									<span><b>{d.section.name}</b><br /><span class="note">{d.depth ? 'Sub-section' : 'Section'}</span></span>
								</button>
							{/each}
						</div>
					{/if}
				{/if}
			</div>
		</div>
	</div>
{/if}

<style>
	.ps-error {
		margin: 0;
		padding: calc(0.5 * var(--ps-rem, 16px)) calc(0.75 * var(--ps-rem, 16px));
		border: 1px solid color-mix(in srgb, var(--brick) 45%, var(--line));
		border-radius: 8px;
		background: color-mix(in srgb, var(--brick) 10%, var(--sheet));
		color: var(--ink);
		font: 500 calc(0.875 * var(--ps-rem, 16px)) / 1.4 var(--sans);
	}
	.ps-sugg {
		display: grid;
		gap: calc(0.5 * var(--ps-rem, 16px));
	}
	.ps-sugglist {
		max-height: none;
	}
	.ps-suggbtn {
		flex-wrap: wrap;
	}
	.ps-suggname {
		flex: 1;
	}
	.ps-dialog .btn:focus-visible,
	.ps-dialog .dopt:focus-visible,
	.ps-dialog .iconbtn:focus-visible,
	.ps-dialog .found button:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 2px;
	}
</style>
