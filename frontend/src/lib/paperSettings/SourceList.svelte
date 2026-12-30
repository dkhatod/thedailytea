<script lang="ts">
	   
                                                                       
                                                                         
                                                                       
                                                                      
                                                                       
   
                                                                        
                                                                      
                                                                
    
	import { cx } from './cloth';
	import { IC } from './icons';
	import { essentialsOf, KIND_LABELS, type SourceRow } from './types';
	const kindLabel = (s: SourceRow) => {
		const k = s.kinds[0];
		if (!k) return 'Source';
		const base = KIND_LABELS[k] ?? k.replace(/^\w/, (c) => c.toUpperCase());
		return s.kinds.length > 1 ? `${base} · +${s.kinds.length - 1}` : base;
	};
	const kindIcon = (s: SourceRow) => IC[s.kinds[0]] ?? IC.article;

	interface Props {
		rows: SourceRow[];
		rowH: number;
		deskSel: string;
		showPath: boolean;
		isInbox: boolean;
		filtered: boolean;
		query: string;
		inPaperCount: number;
		deskName: string;
		selIds: string[];
		focusId: string | null;
		kbdFocus: boolean;
		slipId: string | null;
		arriveIds: string[];
		clothOf: (sectionId: string | null) => string;
		sectionPath: (sectionId: string | null) => string;
		laterWhy: (s: SourceRow) => string;
		onFocus: (id: string) => void;
		onOpenSlip: (id: string) => void;
		onToggleSlip: (id: string) => void;
		onToggleSel: (id: string) => void;
		onRangeSel: (id: string) => void;
		onSelectAll: () => void;
		onClearSel: () => void;
		onMenu: (id: string, anchor: HTMLElement) => void;
		onMoveRequest: (ids: string[], anchor: HTMLElement) => void;
		onToggleEssential: (id: string) => void;
		onDragStart: (ids: string[]) => void;
		onAdd: () => void;
		onClearFilters: () => void;
		onListScroll: (scrollTop: number, scrollHeight: number, clientHeight: number) => void;
	}

	let {
		rows, rowH, deskSel, showPath, isInbox, filtered, query, inPaperCount, deskName,
		selIds, focusId, kbdFocus, slipId, arriveIds, clothOf, sectionPath, laterWhy,
		onFocus, onOpenSlip, onToggleSlip, onToggleSel, onRangeSel, onSelectAll, onClearSel,
		onMenu, onMoveRequest, onToggleEssential, onDragStart, onAdd, onClearFilters, onListScroll
	}: Props = $props();

	const sel = $derived(new Set(selIds));
	const initial = (name: string) => (name.trim()[0] || '?').toUpperCase();

	let finePointer = $state(false);
	$effect(() => { finePointer = window.matchMedia('(pointer: fine)').matches; });

	let listEl = $state<HTMLDivElement | null>(null);
	let clientH = $state(0);
	let scrollTop = $state(0);
	let ticking = false;

	const from = $derived(Math.max(0, Math.floor(scrollTop / rowH) - 8));
	const to = $derived(Math.min(rows.length, Math.ceil((scrollTop + Math.max(clientH, 1)) / rowH) + 8));
	const visible = $derived(rows.slice(from, to));

	function onScroll() {
		if (ticking || !listEl) return;
		ticking = true;
		requestAnimationFrame(() => {
			ticking = false;
			if (!listEl) return;
			scrollTop = listEl.scrollTop;
			onListScroll(listEl.scrollTop, listEl.scrollHeight, listEl.clientHeight);
		});
	}
	$effect(() => { scrollTop = listEl?.scrollTop ?? 0; });

	const whyHere = (s: SourceRow) =>
		s.failing ? 'Couldn’t check this source' : s.quiet ? 'Nothing new lately' : '';
	const rowWhy = (s: SourceRow) =>
		deskSel === 'attention' ? whyHere(s) : deskSel === 'later' ? laterWhy(s) : '';

	function scrollToIndex(n: number) {
		if (!listEl) return;
		const top = n * rowH;
		if (top < listEl.scrollTop) listEl.scrollTop = top;
		else if (top + rowH > listEl.scrollTop + listEl.clientHeight) listEl.scrollTop = top + rowH - listEl.clientHeight;
		scrollTop = listEl.scrollTop;
	}

	                                                  
	let lpTimer: ReturnType<typeof setTimeout> | null = null;
	let lpFired = false;
	function onPointerDown(e: PointerEvent) {
		if (e.pointerType === 'mouse') return;
		lpFired = false;
		const r = (e.target as HTMLElement).closest<HTMLElement>('.row');
		if (!r?.dataset.id) return;
		const id = r.dataset.id;
		lpTimer = setTimeout(() => {
			lpFired = true;
			onToggleSel(id);
			navigator.vibrate?.(8);
		}, 450);
	}
	function clearLp(e: PointerEvent) {
		if (e.type === 'pointermove' && Math.abs(e.movementY) < 2) return;
		if (lpTimer) { clearTimeout(lpTimer); lpTimer = null; }
	}

	function onClick(e: MouseEvent) {
		if (lpFired) { lpFired = false; return; }
		const r = (e.target as HTMLElement).closest<HTMLElement>('.row');
		if (!r?.dataset.id) return;
		const id = r.dataset.id;
		onFocus(id);
		if ((e.target as HTMLElement).closest('a.ext')) return;
		const act = (e.target as HTMLElement).closest<HTMLElement>('[data-act]')?.dataset.act;
		if (e.shiftKey) { onRangeSel(id); return; }
		if (act === 'pick' || e.metaKey || e.ctrlKey) { onToggleSel(id); return; }
		if (act === 'menu') { onMenu(id, e.target as HTMLElement); return; }
		if (sel.size) { onToggleSel(id); return; }
		if (slipId === id) onToggleSlip(id); else onOpenSlip(id);
	}

	function onListKey(e: KeyboardEvent) {
		const v = rows;
		if (!v.length) return;
		const activeId = focusId && v.some((l) => l.id === focusId) ? focusId : v[0].id;
		let i = v.findIndex((l) => l.id === activeId);
		const go = (n2: number) => {
			n2 = Math.max(0, Math.min(v.length - 1, n2));
			onFocus(v[n2].id);
			scrollToIndex(n2);
		};
		if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
			e.preventDefault();
			const n2 = e.key === 'ArrowDown' ? i + 1 : i < 0 ? 0 : i - 1;
			if (e.shiftKey && v[i]) onRangeSel(v[Math.max(0, Math.min(v.length - 1, n2))].id);
			go(n2);
		} else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'a') {
			e.preventDefault(); onSelectAll();
		} else if (e.key === 'Home') { e.preventDefault(); go(0); }
		else if (e.key === 'End') { e.preventDefault(); go(v.length - 1); }
		else if (e.key === 'PageDown') { e.preventDefault(); go(i + Math.floor((listEl?.clientHeight ?? 0) / rowH)); }
		else if (e.key === 'PageUp') { e.preventDefault(); go(i - Math.floor((listEl?.clientHeight ?? 0) / rowH)); }
		else if (!activeId) return;
		else if (e.key === 'ContextMenu' || (e.shiftKey && e.key === 'F10')) {
			e.preventDefault();
			if (activeId !== focusId) onFocus(activeId);
			const row = listEl?.querySelector(`#row-${CSS.escape(activeId)}`) as HTMLElement | null;
			if (row) onMenu(activeId, row);
		} else if (e.key === 'Enter') { e.preventDefault(); onToggleSlip(activeId); }
		else if (e.key === 'x' || e.key === ' ') { e.preventDefault(); onToggleSel(activeId); }
		else if (e.key === 'm') {
			e.preventDefault();
			const anchor = (listEl?.querySelector(`#row-${CSS.escape(activeId)}`) as HTMLElement | null) ?? listEl;
			if (anchor) onMoveRequest(sel.size ? [...sel] : [activeId], anchor);
		} else if (e.key === 'e') { e.preventDefault(); onToggleEssential(activeId); }
		else if (e.key === 'Escape' && sel.size) { onClearSel(); }
	}

	function handleDragStart(e: DragEvent) {
		const r = (e.target as HTMLElement).closest<HTMLElement>('.row');
		if (!r?.dataset.id || !e.dataTransfer) return;
		const id = r.dataset.id;
		const ids = sel.has(id) ? [...sel] : [id];
		e.dataTransfer.setData('text/plain', ids.join(','));
		e.dataTransfer.effectAllowed = 'move';
		document.body.classList.add('dragging');
		onDragStart(ids);
		const g = document.createElement('div');
		g.className = 'dragchip';
		const first = rows.find((x) => x.id === ids[0]);
		g.textContent = ids.length > 1 ? `${ids.length} sources` : (first?.name ?? '');
		document.body.appendChild(g);
		e.dataTransfer.setDragImage(g, 16, 18);
		setTimeout(() => g.remove(), 0);
		r.classList.add('lifted');
	}
	function onDragEnd() {
		document.body.classList.remove('dragging');
		document.querySelectorAll('.row.lifted').forEach((x) => x.classList.remove('lifted'));
		document.querySelectorAll('.desk.drop').forEach((x) => x.classList.remove('drop'));
	}

	const EMPTY_ART =
		'<svg class="art" viewBox="0 0 160 100" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="34" y="40" width="92" height="46" rx="4" fill="var(--sheet2)"/><path d="M34 54h92M72 40V26l8 5 8-5v14"/><path d="M52 70h30" opacity=".5"/><path d="M110 22c4-6 10-6 14 0" opacity=".5"/><circle cx="116" cy="30" r="1.5" fill="currentColor"/></svg>';
	const noneCopy: Record<string, [string, string]> = {
		attention: ['Everything is checking fine', 'Sources that fail to check will wait here.'],
		unsorted: ['Every source has a section', 'New links with no section wait here until you place them.'],
		later: ['Nothing is waiting for later', 'Park a broken source or a maybe here. It stays out of the way.']
	};
</script>

{#if rows.length === 0}
	<div class="empty" role="status">
		{@html EMPTY_ART}
		{#if filtered}
			<h3>Nothing matches</h3>
			<div>{query ? `No source has “${query}”.` : 'No source fits those filters.'}</div>
			<button class="btn" onclick={onClearFilters}>Clear filters</button>
		{:else if inPaperCount === 0}
			<h3>Nothing followed yet</h3>
			<div>Paste a link to follow the first one.</div>
			<button class="btn primary" onclick={onAdd}>Add source</button>
		{:else if noneCopy[deskSel]}
			<h3>{noneCopy[deskSel][0]}</h3>
			<div>{noneCopy[deskSel][1]}</div>
		{:else}
			<h3>Nothing on {deskName} yet</h3>
			<div>Drag a source here, or add a link and choose this section.</div>
			<button class="btn primary" onclick={onAdd}>Add source</button>
		{/if}
	</div>
{:else}
	<div
		bind:this={listEl}
		bind:clientHeight={clientH}
		id="list"
		class="list"
		role="listbox"
		aria-multiselectable="true"
		aria-label="Sources"
		aria-activedescendant={focusId && visible.some((r) => r.id === focusId) ? `row-${focusId}` : undefined}
		tabindex="0"
		data-sel={selIds.length ? 'on' : 'off'}
		style={rows.length <= 4 && !filtered && deskSel === 'all' ? `flex:0 0 auto;height:${rows.length * rowH + 4}px` : undefined}
		onscroll={onScroll}
		onkeydown={onListKey}
		onclick={onClick}
		onpointerdown={onPointerDown}
		onpointerup={clearLp}
		onpointermove={clearLp}
		onpointercancel={clearLp}
		ondragstart={handleDragStart}
		ondragend={onDragEnd}
		onfocus={() => { if (!focusId && rows[0]) onFocus(rows[0].id); }}
	>
		<div class="spacer" style="height:{rows.length * rowH + 96}px">
			{#each visible as s, vi (s.id)}
				{@const i = from + vi}
				{@const why = rowWhy(s)}
				<div
					class="row"
					id={`row-${s.id}`}
					role="option"
					data-id={s.id}
					aria-selected={sel.has(s.id)}
					aria-posinset={i + 1}
					aria-setsize={rows.length}
					class:open={slipId === s.id}
					class:kfocus={focusId === s.id && kbdFocus}
					class:arriving={arriveIds.includes(s.id)}
					class:sel={sel.has(s.id)}
					draggable={finePointer}
					style="transform:translateY({i * rowH}px);height:{rowH}px"
				>
					<span class="pick" data-act="pick" aria-hidden="true">{@html IC.check}</span>
					<span class="mark" style={cx(clothOf(s.desk))}>{initial(s.name)}{#if essentialsOf(s)}<span class="ribbonw" title="Essential"><i class="ribbon"></i></span>{/if}</span>
					<div class="main">
						<div class="nm">
							<span class="t">{s.name}</span>
							{#if s.failing}
								<span class="hi warn" role="img" aria-label="Couldn’t check this source" title="Couldn’t check this source">{@html IC.warn}</span>
							{:else if s.quiet}
								<span class="hi quiet" role="img" aria-label="Nothing new lately" title="Nothing new lately">{@html IC.clock}</span>
							{/if}
						</div>
						<div class="sub">
							{#if why}<span class="why">{why}</span><span class="dot">·</span>{/if}
							<span class="k">{@html kindIcon(s)}{kindLabel(s)}</span>
							{#if showPath}
								<span class="dot">·</span><span class={s.desk ? '' : 'unsorted'}>{sectionPath(s.desk)}</span>
							{/if}
						</div>
					</div>
					<div class="labels">
						{#each s.tags.slice(0, 2) as t (t)}<span class="chip">{t}</span>{/each}
					</div>
					{#if s.url}
						<a class="ext" href={s.url} target="_blank" rel="noopener noreferrer" aria-label="Open {s.name} in a new tab" title="Open source" tabindex="-1">{@html IC.ext}</a>
					{/if}
					<button class="kebab" data-act="menu" aria-label="Actions for {s.name}" tabindex="-1">{@html IC.dots}</button>
				</div>
			{/each}
		</div>
	</div>
	{#if rows.length <= 4 && !filtered && deskSel === 'all'}
		<div class="invite">
			{@html EMPTY_ART}
			<h3>Room for more</h3>
			<div>Paste a link and it will be filed here.</div>
			<button class="btn primary" onclick={onAdd}>Add source</button>
		</div>
	{/if}
{/if}
