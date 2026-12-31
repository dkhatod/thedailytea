<script lang="ts">
	   
                                                                         
                                                                      
                                                                     
                                      
   
                                                                   
                                                                       
                                     
    
	import { onMount, untrack } from 'svelte';

	import { initialOf } from './addFlow';
	import ClothPicker from './ClothPicker.svelte';
	import { cx } from './cloth';
	import { IC } from './icons';
	import {
		FIELD_LABELS,
		conditionLine,
		matchCounts,
		newRuleId,
		ruleMatches,
		type ConditionField,
		type ConditionOp,
		type RuleMode,
		type ShelfRule
	} from './rules';
	import { TERMS } from './terms';
	import type { DeviceSection } from './device';
	import type { Room, SectionRow, SourceRow } from './types';

	interface DraftCondition {
		field: ConditionField;
		op: ConditionOp;
		value: string;
	}

	let {
		open,
		section,
		sections,
		sources,
		rules,
		clothKey,
		clothOwn,
		topSectionId,
		onClose,
		onSaveRule,
		onDeleteRule,
		onToggleRule,
		onSetCloth,
		onLiveCloth,
		onSetRoom,
		onSetHidden,
		onMove,
		canMoveUp = false,
		canMoveDown = false,
		isDevice = false,
		isReader = false,
		deviceParentName = '',
		deviceSections = [],
		onCreateDeviceSection,
		onRenameDeviceSection,
		onDeleteDeviceSection
	}: {
		open: boolean;
		section: SectionRow;
		sections: SectionRow[];
		sources: SourceRow[];
		rules: ShelfRule[];
		clothKey: string;
		clothOwn: string | null;
		topSectionId: string;
		onClose: () => void;
		onSaveRule: (rule: ShelfRule) => void;
		onDeleteRule: (id: string) => void;
		onToggleRule: (id: string, enabled: boolean) => void;
		onSetCloth: (key: string) => void;
		onLiveCloth?: (hex: string) => void;
		onSetRoom: (room: Room) => void;
		onSetHidden: (hidden: boolean) => void;
		onMove?: (direction: -1 | 1) => void;
		canMoveUp?: boolean;
		canMoveDown?: boolean;
		                                                                         
		isDevice?: boolean;
		                                                                
		isReader?: boolean;
		deviceParentName?: string;
		deviceSections?: DeviceSection[];
		onCreateDeviceSection?: (name: string) => void;
		onRenameDeviceSection?: (id: string, name: string) => void;
		onDeleteDeviceSection?: (id: string) => void;
	} = $props();

	const ROOM_OPTIONS: { value: Room; label: string; note: string }[] = [
		{ value: 'less', label: 'Less', note: 'Takes up less room in the paper.' },
		{ value: 'usual', label: 'Usual', note: 'Takes up the usual room in the paper.' },
		{ value: 'more', label: 'More', note: 'Takes up more room in the paper.' }
	];
	const FIELD_OPTIONS = Object.entries(FIELD_LABELS) as [ConditionField, string][];

	const blankDraft = (): DraftCondition[] => [{ field: 'name', op: 'contains', value: '' }];

	let editingId = $state<string | null>(null);
	let draftMode = $state<RuleMode>('suggest');
	let draftConds = $state<DraftCondition[]>(blankDraft());
	let liveCloth = $state<string | null>(null);
	let newSubName = $state('');
	let panelEl = $state<HTMLDivElement | null>(null);
	let closeBtn = $state<HTMLButtonElement | null>(null);

	onMount(() => closeBtn?.focus());

	                                                                          
	                                                                                           
	let seenSectionId = $state(untrack(() => section.id));
	$effect(() => {
		if (section.id !== seenSectionId) {
			seenSectionId = section.id;
			editingId = null;
			draftMode = 'suggest';
			draftConds = blankDraft();
			liveCloth = null;
		}
	});

	const sectionRules = $derived(rules.filter((r) => r.sectionId === section.id));
	const topName = $derived(sections.find((s) => s.id === topSectionId)?.name);
	const isSub = $derived(section.parent !== null);
	const roomNote = $derived(
		ROOM_OPTIONS.find((o) => o.value === section.room)?.note ?? ''
	);

	const countsByRule = $derived.by(() => {
		const counts = matchCounts(rules, sources);
		const map = new Map<string, { unfiled: number; placed: number }>();
		rules.forEach((r, idx) => {
			const c = counts[idx];
			if (c) map.set(r.id, c);
		});
		return map;
	});

	const cleanConds = (): DraftCondition[] =>
		draftConds
			.filter((c) => c.value.trim().length > 0)
			.map((c) => ({ field: c.field, op: c.op, value: c.value.trim() }));

	const canSave = $derived(draftConds.some((c) => c.value.trim().length > 0));

	const preview = $derived.by(() => {
		const draft: ShelfRule = {
			id: editingId ?? 'draft',
			sectionId: section.id,
			mode: draftMode,
			conditions: cleanConds(),
			enabled: true
		};
		let total = 0;
		let unsorted = 0;
		for (const s of sources) {
			if (!ruleMatches(draft, s)) continue;
			total++;
			if (s.inPaper && s.desk === null) unsorted++;
		}
		return { total, unsorted };
	});

	const startEdit = (rule: ShelfRule) => {
		editingId = rule.id;
		draftMode = rule.mode;
		draftConds = rule.conditions.length
			? rule.conditions.map((c) => ({ ...c }))
			: blankDraft();
	};

	const resetDraft = () => {
		editingId = null;
		draftMode = 'suggest';
		draftConds = blankDraft();
	};

	const saveRule = () => {
		const conditions = cleanConds();
		if (!conditions.length) return;
		const original = editingId ? rules.find((r) => r.id === editingId) : undefined;
		onSaveRule({
			id: editingId ?? newRuleId(),
			sectionId: section.id,
			mode: draftMode,
			conditions,
			enabled: original ? original.enabled : true
		});
		resetDraft();
	};

	                                                                        
	const onPanelKeydown = (e: KeyboardEvent) => {
		if (e.key === 'Escape') {
			e.preventDefault();
			onClose();
			return;
		}
		if (e.key !== 'Tab' || !panelEl) return;
		const focusable = [
			...panelEl.querySelectorAll<HTMLElement>(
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

{#if open}
	<div class="layer on ps-panel-layer">
		<div class="scrim" aria-hidden="true" onclick={onClose}></div>
		<div
			class="pop sheet ps-panel"
			role="dialog"
			tabindex="-1"
			aria-label="{section.name} settings"
			bind:this={panelEl}
			onkeydown={onPanelKeydown}
		>
			<header class="ps-panelhead">
				<span class="mark" style={cx(liveCloth ?? clothOwn ?? clothKey)}
					>{initialOf(section.name)}</span
				>
				<div class="ps-paneltitles">
					<h2>{section.name}</h2>
					{#if isDevice}<p class="note">On this device — prints in {deviceParentName}.</p>{:else if isReader}<p class="note">A section of your own — it prints here.</p>{:else}<p class="note">Names come from your paper's style.</p>{/if}
				</div>
				<button
					type="button"
					class="iconbtn"
					bind:this={closeBtn}
					aria-label="Close {section.name} settings"
					onclick={onClose}
				>
					                                                                           
					{@html IC.x}
				</button>
			</header>

			<div class="ps-panelbody">
				<section class="ps-psec" aria-label="Smart rules">
					<h3>Smart rules</h3>
					<p class="note">Rules file sources into {section.name} when you add them.</p>

					{#if sectionRules.length}
						<ul class="ps-rules">
							{#each sectionRules as rule (rule.id)}
								{@const counts = countsByRule.get(rule.id) ?? { unfiled: 0, placed: 0 }}
								<li class="ps-rule">
									<div class="ps-rulehead">
										<span class="chip {rule.mode === 'auto' ? 'on' : ''}"
											>{rule.mode === 'auto' ? 'Auto-file' : 'Suggest'}</span
										>
										<span class="ps-rulecond"
											>{rule.conditions.map(conditionLine).join(' AND ')}</span
										>
									</div>
									{#if !rule.enabled}
										<p class="note">Paused.</p>
									{:else if counts.unfiled > 0 || counts.placed > 0}
										{#if counts.unfiled > 0}
											<p class="note">
												{rule.mode === 'auto'
													? `Files ${counts.unfiled} Unsorted now`
													: `Matches ${counts.unfiled} Unsorted`}
											</p>
										{/if}
										{#if counts.placed > 0}
											<p class="note">
												{counts.placed} already placed elsewhere — rules never move those.
											</p>
										{/if}
									{:else}
										<p class="note">No matches yet.</p>
									{/if}
									<div class="ps-ruleacts">
										<button
											type="button"
											class="sw"
											role="switch"
											aria-checked={rule.enabled}
											aria-label="Enable rule: {rule.conditions.map(conditionLine).join(' AND ')}"
											onclick={() => onToggleRule(rule.id, !rule.enabled)}
										></button>
										<button type="button" class="btn quiet" onclick={() => startEdit(rule)}
											>Edit</button
										>
										<button
											type="button"
											class="btn quiet"
											onclick={() => onDeleteRule(rule.id)}>Delete</button
										>
									</div>
								</li>
							{/each}
						</ul>
					{:else}
						<p class="note">No rules yet — one below files matching sources for you.</p>
					{/if}

					<form
						class="ps-editor"
						onsubmit={(e) => {
							e.preventDefault();
							saveRule();
						}}
					>
						<h4 class="ps-editorh">{editingId ? 'Edit rule' : 'New rule'}</h4>
						{#each draftConds as cond, i (i)}
							<div class="ps-condrow">
								<select
									aria-label="Condition {i + 1} field"
									bind:value={draftConds[i].field}
								>
									{#each FIELD_OPTIONS as [field, label] (field)}
										<option value={field}>{label}</option>
									{/each}
								</select>
								<select aria-label="Condition {i + 1} match" bind:value={draftConds[i].op}>
									<option value="is">is</option>
									<option value="contains">contains</option>
								</select>
								<input
									aria-label="Condition {i + 1} value"
									placeholder="value"
									bind:value={draftConds[i].value}
								/>
								<button
									type="button"
									class="iconbtn"
									aria-label="Remove condition {i + 1}"
									disabled={draftConds.length === 1}
									onclick={() => (draftConds = draftConds.filter((_, j) => j !== i))}
								>
									                                                                           
									{@html IC.x}
								</button>
							</div>
						{/each}
						<button
							type="button"
							class="btn quiet ps-addcond"
							onclick={() =>
								(draftConds = [
									...draftConds,
									{ field: 'name', op: 'contains', value: '' }
								])}>+ Add condition</button
						>

						<div class="ps-modes" role="radiogroup" aria-label="Rule mode">
							<label class="ps-modeopt">
								<input type="radio" bind:group={draftMode} value="suggest" />
								<span>
									<b>Suggest</b><br />
									<span class="note"
										>At add-time the destination picker pins {section.name} with its reasons; you
										choose.</span
									>
								</span>
							</label>
							<label class="ps-modeopt">
								<input type="radio" bind:group={draftMode} value="auto" />
								<span>
									<b>Auto-file</b><br />
									<span class="note"
										>Matching new and Unsorted sources are filed into {section.name}
										automatically (undoable).</span
									>
								</span>
							</label>
						</div>

						<p class="note" aria-live="polite">
							Matches {preview.total} of your sources ({preview.unsorted} Unsorted)
						</p>

						<div class="acts ps-editoracts">
							{#if editingId}
								<button type="button" class="btn" onclick={resetDraft}>Cancel edit</button>
							{/if}
							<button type="submit" class="btn primary" disabled={!canSave}>
								{editingId ? 'Save changes' : 'Add rule'}
							</button>
						</div>
					</form>
				</section>

				<section class="ps-psec" aria-label={TERMS.colour}>
					<h3>{TERMS.colour}</h3>
					{#if isSub && topName}
						<p class="note">Colour is set on {topName} — sub-sections wear it too.</p>
					{/if}
					<ClothPicker
						value={clothOwn ?? clothKey}
						onPick={(key) => {
							liveCloth = null;
							onSetCloth(key);
						}}
						onLive={(hex) => {
							liveCloth = hex;
							onLiveCloth?.(hex);
						}}
					/>
				</section>

				<section class="ps-psec" aria-label={TERMS.shelf}>
					<h3>{TERMS.shelf}</h3>
					{#if onMove}
						<div class="ps-fieldrow">
							<span>Order</span>
							<div class="ps-ordergroup">
								<button
									type="button"
									class="btn quiet"
									aria-label="Move {section.name} up"
									disabled={!canMoveUp}
									onclick={() => onMove(-1)}>Move up</button
								>
								<button
									type="button"
									class="btn quiet"
									aria-label="Move {section.name} down"
									disabled={!canMoveDown}
									onclick={() => onMove(1)}>Move down</button
								>
							</div>
						</div>
						<p class="note">Changes the order this section prints in.</p>
					{/if}
					<div class="ps-fieldrow">
						<span>Room</span>
						<div class="seg ps-roomseg" role="radiogroup" aria-label="Room for {section.name}">
							{#each ROOM_OPTIONS as opt (opt.value)}
								<button
									type="button"
									role="radio"
									aria-checked={section.room === opt.value}
									onclick={() => onSetRoom(opt.value)}>{opt.label}</button
								>
							{/each}
						</div>
					</div>
					<p class="note">{roomNote}</p>
					<div class="ps-fieldrow">
						<span>Hidden</span>
						<button
							type="button"
							class="sw"
							role="switch"
							aria-checked={section.hidden}
							aria-label="Hidden"
							onclick={() => onSetHidden(!section.hidden)}
						></button>
					</div>
					<p class="note">Hidden sections don't print.</p>
					{#if isDevice || isReader}
						<div class="ps-fieldrow">
							<span>Name</span>
							<input
								aria-label="Sub-section name"
								value={section.name}
								onchange={(e) => onRenameDeviceSection?.(section.id, e.currentTarget.value)}
							/>
						</div>
						{#if isDevice}<p class="note">Sub-sections live on this device for now; sources in it print in {deviceParentName} until reader-owned sections land.</p>{:else}<p class="note">A reader section: sources filed here print here.</p>{/if}
						<button type="button" class="btn quiet danger" onclick={() => onDeleteDeviceSection?.(section.id)}>Delete sub-section</button>
					{:else if !section.parent && onCreateDeviceSection}
						<div class="ps-fieldrow"><span>Sub-sections</span></div>
						{#each deviceSections as sub (sub.id)}
							<div class="ps-fieldrow">
								<span>{sub.name}</span>
								<span class="note">{sub.real ? 'Reader section' : 'On this device'}</span>
								<button type="button" class="btn quiet danger" aria-label="Delete sub-section {sub.name}" onclick={() => onDeleteDeviceSection?.(sub.id)}>Delete</button>
							</div>
						{/each}
						<form
							class="ps-fieldrow"
							onsubmit={(e) => { e.preventDefault(); const n = newSubName.trim(); if (n) { onCreateDeviceSection(n); newSubName = ''; } }}
						>
							<input aria-label="New sub-section name" placeholder="New sub-section name" maxlength="40" bind:value={newSubName} />
							<button type="submit" class="btn" disabled={!newSubName.trim()}>Add sub-section</button>
						</form>
						<p class="note">New sub-sections are real sections of this paper and print here.</p>
					{/if}
				</section>

				<p class="ps-footnote">Colour and rules are stored on this device for now.</p>
			</div>
		</div>
	</div>
{/if}

<style>
	                                                                       
                                                              
	.ps-panel {
		position: fixed;
		top: 0;
		right: 0;
		height: 100dvh;
		max-height: 100dvh;
		width: min(calc(26 * var(--ps-rem, 16px)), 100%);
		margin: 0;
		border-radius: 0;
		animation: ps-popin var(--t-mid) var(--ease);
	}
	.ps-panelhead {
		display: flex;
		align-items: flex-start;
		gap: calc(0.875 * var(--ps-rem, 16px));
		padding: calc(1.25 * var(--ps-rem, 16px)) calc(1.25 * var(--ps-rem, 16px))
			calc(0.75 * var(--ps-rem, 16px));
		flex: none;
	}
	.ps-paneltitles {
		flex: 1;
		min-width: 0;
	}
	.ps-paneltitles h2 {
		margin: 0;
		font: 700 calc(1.375 * var(--ps-rem, 16px)) / 1.15 var(--display);
	}
	.ps-panelbody {
		overflow: auto;
		padding: 0 calc(1.25 * var(--ps-rem, 16px)) calc(1.5 * var(--ps-rem, 16px));
		display: grid;
		gap: calc(1 * var(--ps-rem, 16px));
		align-content: start;
	}
	.ps-psec {
		border-top: 1px solid var(--line);
		padding-top: calc(1 * var(--ps-rem, 16px));
		display: grid;
		gap: calc(0.625 * var(--ps-rem, 16px));
	}
	.ps-psec > h3 {
		margin: 0;
		font: 600 calc(0.75 * var(--ps-rem, 16px)) / 1 var(--sans);
		letter-spacing: 0.01em;
		text-transform: none;
		color: var(--muted);
	}
	.ps-psec .note {
		margin: 0;
	}
	.ps-rules {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: calc(0.625 * var(--ps-rem, 16px));
	}
	.ps-rule {
		border: 1px solid var(--line);
		border-radius: 10px;
		padding: calc(0.625 * var(--ps-rem, 16px)) calc(0.75 * var(--ps-rem, 16px));
		display: grid;
		gap: calc(0.375 * var(--ps-rem, 16px));
		background: var(--sheet);
	}
	.ps-rulehead {
		display: flex;
		align-items: center;
		gap: calc(0.5 * var(--ps-rem, 16px));
	}
	.ps-rulecond {
		font: 500 calc(0.875 * var(--ps-rem, 16px)) / 1.35 var(--sans);
	}
	.ps-rule .note {
		margin: 0;
	}
	.ps-ruleacts {
		display: flex;
		align-items: center;
		gap: calc(0.25 * var(--ps-rem, 16px));
		justify-content: flex-end;
	}
	.ps-editor {
		border: 1px dashed var(--line);
		border-radius: 10px;
		padding: calc(0.75 * var(--ps-rem, 16px));
		display: grid;
		gap: calc(0.625 * var(--ps-rem, 16px));
	}
	.ps-editorh {
		margin: 0;
		font: 600 calc(0.875 * var(--ps-rem, 16px)) / 1 var(--sans);
	}
	.ps-condrow {
		display: flex;
		gap: calc(0.375 * var(--ps-rem, 16px));
		align-items: center;
		flex-wrap: wrap;
	}
	.ps-condrow select,
	.ps-condrow input {
		min-height: calc(2.25 * var(--ps-rem, 16px));
		border: 1px solid var(--line);
		border-radius: 8px;
		background: var(--sheet);
		padding: 0 calc(0.5 * var(--ps-rem, 16px));
		font: 500 calc(0.875 * var(--ps-rem, 16px)) / 1 var(--sans);
		color: var(--ink);
	}
	.ps-condrow input {
		flex: 1;
		min-width: calc(7 * var(--ps-rem, 16px));
	}
	.ps-condrow select:focus-visible,
	.ps-condrow input:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 1px;
	}
	.ps-condrow .iconbtn[disabled] {
		opacity: 0.4;
		pointer-events: none;
	}
	.ps-addcond {
		justify-self: start;
	}
	.ps-modes {
		display: grid;
		gap: calc(0.375 * var(--ps-rem, 16px));
	}
	.ps-modeopt {
		display: flex;
		gap: calc(0.5 * var(--ps-rem, 16px));
		align-items: flex-start;
		font: 400 calc(0.875 * var(--ps-rem, 16px)) / 1.4 var(--sans);
		cursor: pointer;
	}
	.ps-modeopt input {
		margin-top: calc(0.25 * var(--ps-rem, 16px));
		accent-color: var(--brick);
	}
	.ps-modeopt input:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 2px;
	}
	.ps-editoracts {
		margin-top: calc(0.25 * var(--ps-rem, 16px));
	}
	.ps-fieldrow {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: calc(0.75 * var(--ps-rem, 16px));
		font: 600 calc(0.9375 * var(--ps-rem, 16px)) / 1 var(--sans);
	}
	                                                                           
	.ps-roomseg button[aria-checked='true'] {
		color: var(--ink);
		background: var(--sheet);
		box-shadow: 0 1px 0 var(--line), 0 0 0 1px var(--line);
	}
	.ps-ordergroup {
		display: flex;
		gap: calc(0.375 * var(--ps-rem, 16px));
	}
	.ps-ordergroup .btn[disabled] {
		opacity: 0.45;
	}
	.ps-panel .btn:focus-visible,
	.ps-panel .iconbtn:focus-visible,
	.ps-panel .seg button:focus-visible,
	.ps-panel .sw:focus-visible {
		outline: 2px solid var(--focus);
		outline-offset: 2px;
	}
	.ps-footnote {
		margin: 0;
		font: 400 calc(0.8125 * var(--ps-rem, 16px)) / 1.4 var(--sans);
		color: var(--muted);
	}
	@media (max-width: 720px) {
		.ps-panel {
			width: 100%;
			border-radius: 16px 16px 0 0;
			top: auto;
			bottom: 0;
			height: auto;
			max-height: 92dvh;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.ps-panel {
			animation: none;
		}
	}
</style>
