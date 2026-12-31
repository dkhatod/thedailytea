<script lang="ts">
	import { tick } from 'svelte';

	import { cx } from './cloth';
	import { orderSectionsForTree } from './sections';
	import { TERMS } from './terms';
	import { IC } from './icons';
	import type { SectionRow } from './types';

	interface Props {
		sections: SectionRow[];
		counts: Map<string, number>;
		clothOf: (sectionId: string) => string;
		selectedId: string;
		openIds: ReadonlySet<string>;
		onSelect: (id: string) => void;
		onToggleOpen: (id: string) => void;
		onDropSection: (sectionId: string) => void;
		onReorderSection?: (sectionId: string, targetIndex: number) => void;
		deviceIds?: ReadonlySet<string>;
	}

	let { sections, counts, clothOf, selectedId, openIds, onSelect, onToggleOpen, onDropSection, onReorderSection, deviceIds }: Props = $props();

	type RowEntry = { kind: 'row'; row: SectionRow };
	type SlotEntry = { kind: 'slot' };
	type Entry = RowEntry | SlotEntry;

	interface PendingDrag {
		id: string;
		name: string;
		parent: string | null;
		pointerId: number;
		startX: number;
		startY: number;
		grip: HTMLElement;
		tree: HTMLElement;
		treeTop: number;
		rowRect: DOMRect;
		rowHeight: number;
		siblingIds: string[];
		fromIndex: number;
		midContent: Map<string, number>;
		grabX: number;
		grabY: number;
	}

	interface DragState {
		id: string;
		name: string;
		parent: string | null;
		keyboard: boolean;
		pointerId: number | null;
		fromIndex: number;
		dropIndex: number;
		siblingIds: string[];
		total: number;
		midContent: Map<string, number>;
		treeTop: number;
		rowHeight: number;
		pointerClientY: number | null;
		ghost: { x: number; y: number; width: number; height: number; offsetX: number; offsetY: number } | null;
	}

	let treeEl = $state<HTMLElement | null>(null);
	let drag = $state<DragState | null>(null);
	let live = $state('');
	let pending: PendingDrag | null = null;
	let autoRaf = 0;

	const initial = (name: string) => (name.trim()[0] || '?').toUpperCase();

	const reorderable = (row: SectionRow) => !!onReorderSection && !deviceIds?.has(row.id);
	const orderableIds = $derived(new Set(sections.filter((row) => !deviceIds?.has(row.id)).map((row) => row.id)));
	const ordered = $derived(orderSectionsForTree(sections.filter((row) => !deviceIds?.has(row.id))));
	const topRows = $derived.by(() => {
		const persisted = ordered.filter((row) => !row.parent || !orderableIds.has(row.parent));
		const deviceTops = sections.filter(
			(row) => deviceIds?.has(row.id) && (!row.parent || !sections.some((one) => one.id === row.parent))
		);
		return [...persisted, ...deviceTops];
	});
	const slotHeight = $derived(drag && drag.rowHeight > 0 ? drag.rowHeight : 44);

	function parentKeyOf(row: SectionRow): string | null {
		return row.parent && orderableIds.has(row.parent) ? row.parent : null;
	}

	function persistedSiblings(parent: string | null): SectionRow[] {
		return ordered.filter((row) => parentKeyOf(row) === parent);
	}

	function kidsOf(parentId: string): SectionRow[] {
		const persisted = ordered.filter((row) => row.parent === parentId);
		const devices = sections.filter((row) => row.parent === parentId && deviceIds?.has(row.id));
		return [...persisted, ...devices];
	}

	function entriesFor(parent: string | null): Entry[] {
		const rows = parent === null ? topRows : kidsOf(parent);
		const d = drag;
		if (!d || d.parent !== parent) return rows.map((row) => ({ kind: 'row', row }));
		const others = rows.filter((row) => row.id !== d.id);
		const anchor = others[d.dropIndex]?.id ?? null;
		const result: Entry[] = [];
		let placed = false;
		for (const row of rows) {
			if (!placed && anchor === row.id) {
				result.push({ kind: 'slot' });
				placed = true;
			}
			result.push({ kind: 'row', row });
		}
		if (!placed) result.push({ kind: 'slot' });
		return result;
	}

	function announce(message: string) {
		live = message;
	}

	function gripFor(id: string): HTMLElement | null {
		if (!treeEl) return null;
		for (const el of treeEl.querySelectorAll<HTMLElement>('[data-grip]')) {
			if (el.dataset.grip === id) return el;
		}
		return null;
	}

	async function restoreFocus(id: string) {
		await tick();
		gripFor(id)?.focus({ preventScroll: true });
	}

	function rowWrapFor(id: string): HTMLElement | null {
		if (!treeEl) return null;
		for (const el of treeEl.querySelectorAll<HTMLElement>('[data-desk]')) {
			if (el.dataset.desk === id) return (el.closest('.shelfrow, .sliprow') as HTMLElement | null) ?? el;
		}
		return null;
	}

	function computeDropIndex(
		midContent: Map<string, number>,
		siblingIds: readonly string[],
		movingId: string,
		clientY: number,
		tree: HTMLElement,
		treeTop: number
	): number {
		const pointerContent = clientY - treeTop + tree.scrollTop;
		const others = siblingIds.filter((id) => id !== movingId);
		for (let i = 0; i < others.length; i += 1) {
			const mid = midContent.get(others[i]!);
			if (mid !== undefined && pointerContent < mid) return i;
		}
		return others.length;
	}

	function updatePointerDropIndex() {
		if (!drag || drag.keyboard || drag.pointerClientY === null || !treeEl) return;
		const next = computeDropIndex(drag.midContent, drag.siblingIds, drag.id, drag.pointerClientY, treeEl, drag.treeTop);
		if (next !== drag.dropIndex) {
			drag.dropIndex = next;
			announce(`${drag.name} at position ${next + 1} of ${drag.total}.`);
		}
	}

	function stopAutoScroll() {
		if (autoRaf) {
			cancelAnimationFrame(autoRaf);
			autoRaf = 0;
		}
	}

	function startAutoScroll() {
		if (autoRaf) return;
		const run = () => {
			autoRaf = 0;
			if (!drag || drag.keyboard || !treeEl) return;
			const rect = treeEl.getBoundingClientRect();
			const y = drag.pointerClientY ?? rect.top;
			const edge = 64;
			let delta = 0;
			if (y < rect.top + edge) delta = -Math.ceil((rect.top + edge - y) / 3);
			else if (y > rect.bottom - edge) delta = Math.ceil((y - (rect.bottom - edge)) / 3);
			if (delta !== 0) {
				const before = treeEl.scrollTop;
				treeEl.scrollTop = before + Math.max(-16, Math.min(16, delta));
				if (treeEl.scrollTop !== before) updatePointerDropIndex();
			}
			if (drag && !drag.keyboard) autoRaf = requestAnimationFrame(run);
		};
		autoRaf = requestAnimationFrame(run);
	}

	function finishDrag() {
		stopAutoScroll();
		const held = pending;
		pending = null;
		drag = null;
		if (held) {
			try {
				held.grip.releasePointerCapture(held.pointerId);
			} catch {
				void 0;
			}
		}
	}

	function commitDrag() {
		if (!drag) return;
		const d = drag;
		if (d.dropIndex === d.fromIndex) {
			finishDrag();
			announce(`${d.name} stayed at position ${d.fromIndex + 1} of ${d.total}.`);
			void restoreFocus(d.id);
			return;
		}
		finishDrag();
		onReorderSection?.(d.id, d.dropIndex);
		announce(`${d.name} moved to position ${d.dropIndex + 1} of ${d.total}.`);
		void restoreFocus(d.id);
	}

	function cancelDrag() {
		if (!drag) {
			pending = null;
			return;
		}
		const d = drag;
		finishDrag();
		announce(`Reorder cancelled. ${d.name} stays at position ${d.fromIndex + 1} of ${d.total}.`);
		void restoreFocus(d.id);
	}

	function onGripPointerDown(e: PointerEvent, row: SectionRow) {
		if (!reorderable(row) || drag || pending) return;
		if (e.pointerType === 'mouse' && e.button !== 0) return;
		if (e.isPrimary === false) return;
		const grip = e.currentTarget as HTMLElement;
		const tree = treeEl;
		if (!tree) return;
		e.stopPropagation();
		grip.focus({ preventScroll: true });
		const wrap = grip.closest('.shelfrow, .sliprow') as HTMLElement | null;
		const rowRect = (wrap ?? grip).getBoundingClientRect();
		const treeRect = tree.getBoundingClientRect();
		const parent = parentKeyOf(row);
		const siblingIds = persistedSiblings(parent).map((one) => one.id);
		const fromIndex = siblingIds.indexOf(row.id);
		if (fromIndex < 0) return;
		const midContent = new Map<string, number>();
		for (const id of siblingIds) {
			const el = rowWrapFor(id);
			if (!el) continue;
			const rect = el.getBoundingClientRect();
			midContent.set(id, rect.top - treeRect.top + tree.scrollTop + rect.height / 2);
		}
		const grabX = e.clientX - rowRect.left;
		const grabY = e.clientY - rowRect.top;
		pending = {
			id: row.id,
			name: row.name,
			parent,
			pointerId: e.pointerId,
			startX: e.clientX,
			startY: e.clientY,
			grip,
			tree,
			treeTop: treeRect.top,
			rowRect,
			rowHeight: rowRect.height,
			siblingIds,
			fromIndex,
			midContent,
			grabX,
			grabY
		};
		try {
			grip.setPointerCapture(e.pointerId);
		} catch {
			void 0;
		}
	}

	function onGripPointerMove(e: PointerEvent) {
		if (pending && e.pointerId === pending.pointerId && !drag) {
			if (Math.hypot(e.clientX - pending.startX, e.clientY - pending.startY) < 6) return;
			e.preventDefault();
			const p = pending;
			const dropIndex = computeDropIndex(p.midContent, p.siblingIds, p.id, e.clientY, p.tree, p.treeTop);
			drag = {
				id: p.id,
				name: p.name,
				parent: p.parent,
				keyboard: false,
				pointerId: p.pointerId,
				fromIndex: p.fromIndex,
				dropIndex,
				siblingIds: p.siblingIds,
				total: p.siblingIds.length,
				midContent: p.midContent,
				treeTop: p.treeTop,
				rowHeight: p.rowHeight,
				pointerClientY: e.clientY,
				ghost: {
					x: e.clientX - p.grabX,
					y: e.clientY - p.grabY,
					width: p.rowRect.width,
					height: p.rowRect.height,
					offsetX: p.grabX,
					offsetY: p.grabY
				}
			};
			announce(`Moving ${p.name}. Drag to reorder, or press Escape to cancel.`);
			startAutoScroll();
			return;
		}
		if (!drag || drag.keyboard || e.pointerId !== drag.pointerId) return;
		e.preventDefault();
		if (drag.ghost) {
			drag.ghost.x = e.clientX - drag.ghost.offsetX;
			drag.ghost.y = e.clientY - drag.ghost.offsetY;
		}
		drag.pointerClientY = e.clientY;
		updatePointerDropIndex();
	}

	function onGripPointerUp(e: PointerEvent) {
		if (pending && e.pointerId === pending.pointerId) {
			if (drag && drag.pointerId === e.pointerId) {
				e.preventDefault();
				commitDrag();
			} else {
				const held = pending;
				pending = null;
				try {
					held.grip.releasePointerCapture(held.pointerId);
				} catch {
					void 0;
				}
			}
			return;
		}
		if (drag && drag.pointerId === e.pointerId) {
			e.preventDefault();
			commitDrag();
		}
	}

	function onGripPointerCancel(e: PointerEvent) {
		if ((pending && pending.pointerId === e.pointerId) || (drag && drag.pointerId === e.pointerId)) cancelDrag();
	}

	function onGripKeydown(e: KeyboardEvent, row: SectionRow, parent: string | null, siblingIds: string[], index: number) {
		if (!reorderable(row)) return;
		if (e.key === 'Enter' || e.key === ' ') {
			e.preventDefault();
			e.stopPropagation();
			if (!drag) {
				const wrap = rowWrapFor(row.id);
				drag = {
					id: row.id,
					name: row.name,
					parent,
					keyboard: true,
					pointerId: null,
					fromIndex: index,
					dropIndex: index,
					siblingIds,
					total: siblingIds.length,
					midContent: new Map(),
					treeTop: 0,
					rowHeight: wrap?.getBoundingClientRect().height ?? 44,
					pointerClientY: null,
					ghost: null
				};
				announce(`Picked up ${row.name}. Press Up or Down arrows to move, Enter to drop, Escape to cancel.`);
			} else if (drag.keyboard && drag.id === row.id) {
				commitDrag();
			}
			return;
		}
		if (!drag || !drag.keyboard || drag.id !== row.id) return;
		if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
			e.preventDefault();
			e.stopPropagation();
			const delta = e.key === 'ArrowUp' ? -1 : 1;
			const next = Math.max(0, Math.min(drag.total - 1, drag.dropIndex + delta));
			if (next === drag.dropIndex) {
				announce(delta < 0 ? `${drag.name} is already first.` : `${drag.name} is already last.`);
				return;
			}
			drag.dropIndex = next;
			announce(`${drag.name} at position ${next + 1} of ${drag.total}.`);
			void tick().then(() => gripFor(row.id)?.scrollIntoView({ block: 'nearest' }));
			return;
		}
		if (e.key === 'Escape') {
			e.preventDefault();
			e.stopPropagation();
			cancelDrag();
			return;
		}
		if (e.key === 'Tab') cancelDrag();
	}

	function onWindowKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape' && drag) {
			e.preventDefault();
			e.stopPropagation();
			cancelDrag();
		}
	}

	let dropId = $state<string | null>(null);
	function dragAttrs(id: string) {
		return {
			ondragover: (e: DragEvent) => {
				if ((e.dataTransfer?.types ?? []).includes('text/plain')) {
					e.preventDefault();
					dropId = id;
				}
			},
			ondragenter: (e: DragEvent) => {
				if ((e.dataTransfer?.types ?? []).includes('text/plain')) {
					e.preventDefault();
					dropId = id;
				}
			},
			ondragleave: () => {
				if (dropId === id) dropId = null;
			},
			ondrop: (e: DragEvent) => {
				e.preventDefault();
				dropId = null;
				onDropSection(id);
			}
		};
	}
</script>

<svelte:window onkeydown={onWindowKeydown} />

<nav class="tree" aria-label={TERMS.shelves} bind:this={treeEl}>
	<div class="tree-h">{TERMS.shelves}</div>
	{#if onReorderSection}
		<p class="tree-hint" id="reorder-hint">
			Drag the grip to reorder a section, or focus it and press Enter to pick up, Up and Down to move, Enter to drop, Escape to cancel.
		</p>
	{/if}
	<div class="shelf">
		{#each entriesFor(null) as entry (entry.kind === 'row' ? entry.row.id : 'slot-root')}
			{#if entry.kind === 'slot'}
				<div class="drop-slot" data-drop-placeholder style:height={`${slotHeight}px`} aria-hidden="true">
					<span>{drag?.name ?? ''}</span>
				</div>
			{:else}
				{@const d = entry.row}
				{@const dParent = reorderable(d) ? parentKeyOf(d) : null}
				{@const dSibs = reorderable(d) ? persistedSiblings(dParent).map((one) => one.id) : []}
				{@const dIndex = dSibs.indexOf(d.id)}
				{@const kids = kidsOf(d.id)}
				{@const open = openIds.has(d.id)}
				<div class="shelfitem">
					<div
						class="shelfrow"
						class:dragging={drag !== null && drag.id === d.id}
						class:kb-armed={drag?.keyboard && drag.id === d.id}
					>
						{#if reorderable(d)}
							<button
								type="button"
								class="sec-grip"
								data-grip={d.id}
								aria-label="Reorder {d.name}"
								aria-describedby="reorder-hint"
								aria-pressed={drag?.keyboard && drag.id === d.id ? 'true' : undefined}
								title="Drag to reorder, or press Enter and use arrow keys"
								onpointerdown={(e) => onGripPointerDown(e, d)}
								onpointermove={onGripPointerMove}
								onpointerup={onGripPointerUp}
								onpointercancel={onGripPointerCancel}
								onlostpointercapture={onGripPointerCancel}
								onkeydown={(e) => onGripKeydown(e, d, dParent, dSibs, dIndex)}
							>
								<svg viewBox="0 0 10 16" aria-hidden="true"
									><g fill="currentColor"
										><circle cx="2.5" cy="3" r="1.3" /><circle cx="7.5" cy="3" r="1.3" /><circle
											cx="2.5"
											cy="8"
											r="1.3"
										/><circle cx="7.5" cy="8" r="1.3" /><circle cx="2.5" cy="13" r="1.3" /><circle
											cx="7.5"
											cy="13"
											r="1.3"
										/></g
									></svg
								>
							</button>
						{:else}
							<span class="sec-grip-spacer" aria-hidden="true"></span>
						{/if}
						<button
							class="desk book"
							style={cx(clothOf(d.id))}
							data-desk={d.id}
							class:drop={dropId === d.id}
							class:ps-dim={d.hidden}
							aria-current={selectedId === d.id ? 'true' : undefined}
							title={d.name}
							onclick={() => onSelect(d.id)}
							{...dragAttrs(d.id)}
						>
							<span class="ini mark-s">{initial(d.name)}</span>
							<span class="dn">{d.name}</span>
							<span class="dc">{counts.get(d.id) ?? 0}</span>
							{#if kids.length}
								<!-- svelte-ignore a11y_click_events_have_key_events -->
								<span
									class="chev"
									data-open={open}
									role="button"
									tabindex="-1"
									aria-label={`${open ? 'Collapse' : 'Expand'} ${d.name}`}
									onclick={(e) => {
										e.stopPropagation();
										onToggleOpen(d.id);
									}}>{@html IC.chev}</span
								>
							{:else}
								<span class="chev ph"></span>
							{/if}
						</button>
					</div>
					{#if kids.length && open}
						<div class="slips">
							{#each entriesFor(d.id) as kentry (kentry.kind === 'row' ? kentry.row.id : `slot-${d.id}`)}
								{#if kentry.kind === 'slot'}
									<div
										class="drop-slot lv1"
										data-drop-placeholder
										style:height={`${slotHeight}px`}
										aria-hidden="true"
									>
										<span>{drag?.name ?? ''}</span>
									</div>
								{:else}
									{@const k = kentry.row}
									{@const kParent = reorderable(k) ? parentKeyOf(k) : null}
									{@const kSibs = reorderable(k) ? persistedSiblings(kParent).map((one) => one.id) : []}
									{@const kIndex = kSibs.indexOf(k.id)}
									<div
										class="sliprow"
										class:dragging={drag !== null && drag.id === k.id}
										class:kb-armed={drag?.keyboard && drag.id === k.id}
									>
										{#if reorderable(k)}
											<button
												type="button"
												class="sec-grip lv1"
												data-grip={k.id}
												aria-label="Reorder {k.name}"
												aria-describedby="reorder-hint"
												aria-pressed={drag?.keyboard && drag.id === k.id ? 'true' : undefined}
												title="Drag to reorder, or press Enter and use arrow keys"
												onpointerdown={(e) => onGripPointerDown(e, k)}
												onpointermove={onGripPointerMove}
												onpointerup={onGripPointerUp}
												onpointercancel={onGripPointerCancel}
												onlostpointercapture={onGripPointerCancel}
												onkeydown={(e) => onGripKeydown(e, k, kParent, kSibs, kIndex)}
											>
												<svg viewBox="0 0 10 16" aria-hidden="true"
													><g fill="currentColor"
														><circle cx="2.5" cy="3" r="1.3" /><circle cx="7.5" cy="3" r="1.3" /><circle
															cx="2.5"
															cy="8"
															r="1.3"
														/><circle cx="7.5" cy="8" r="1.3" /><circle cx="2.5" cy="13" r="1.3" /><circle
															cx="7.5"
															cy="13"
															r="1.3"
														/></g
													></svg
												>
											</button>
										{:else}
											<span class="sec-grip-spacer" aria-hidden="true"></span>
										{/if}
										<button
											class="desk lv1"
											style={cx(clothOf(k.id))}
											data-desk={k.id}
											class:drop={dropId === k.id}
											class:ps-dim={k.hidden}
											class:ps-device={deviceIds?.has(k.id)}
											aria-current={selectedId === k.id ? 'true' : undefined}
											title={deviceIds?.has(k.id) ? `${k.name} (on this device)` : k.name}
											onclick={() => onSelect(k.id)}
											{...dragAttrs(k.id)}
										>
											<span class="dn">{k.name}</span>
											<span class="dc">{counts.get(k.id) ?? 0}</span>
										</button>
									</div>
								{/if}
							{/each}
						</div>
					{/if}
				</div>
			{/if}
		{/each}
	</div>
	<p class="sr" role="status" aria-live="polite" aria-atomic="true">{live}</p>
</nav>

{#if drag && !drag.keyboard && drag.ghost}
	<div
		class="drag-ghost"
		style={cx(clothOf(drag.id))}
		style:transform={`translate3d(${drag.ghost.x}px, ${drag.ghost.y}px, 0)`}
		style:width={`${drag.ghost.width}px`}
		style:height={`${drag.ghost.height}px`}
		aria-hidden="true"
	>
		<span class="ghost-name">{drag.name}</span>
	</div>
{/if}

<style>
	.ps-dim { opacity: 0.55; }
	.ps-device { opacity: 0.8; }
	.ps-device .dn::after { content: ' · device'; font-size: 0.6875rem; opacity: 0.75; }
</style>
