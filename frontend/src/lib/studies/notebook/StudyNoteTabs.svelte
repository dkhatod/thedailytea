<script lang="ts">
	import { tick } from 'svelte';
	import type { StudyNote } from './model';

	/**
	 * The open-notes tab strip: history, the draggable tab row and the new-note
	 * affordance. It owns the ephemeral drag state; the root owns the order it
	 * reports via `onMove` and every navigation intent.
	 */
	let { tabs, notes, activeId, canGoBack, canGoForward, onSelect, onClose, onNew, onContext, onMove, onBack, onForward }: {
		tabs: string[];
		notes: StudyNote[];
		activeId: string;
		canGoBack: boolean;
		canGoForward: boolean;
		onSelect: (id: string) => void;
		onClose: (id: string) => void;
		onNew: () => void;
		onContext: (event: MouseEvent, id: string) => void;
		onMove: (keys: string[]) => void;
		onBack: () => void;
		onForward: () => void;
	} = $props();

	let dragging = $state<string | null>(null);

	function moveTab(overId: string) {
		if (!dragging || dragging === overId) return;
		const from = tabs.indexOf(dragging);
		const to = tabs.indexOf(overId);
		if (from < 0 || to < 0) return;
		const next = [...tabs];
		next.splice(from, 1);
		next.splice(to, 0, dragging);
		onMove(next);
	}

	function tabKeys(event: KeyboardEvent, id: string) {
		const index = tabs.indexOf(id);
		const move = { ArrowRight: 1, ArrowLeft: -1, Home: -index, End: tabs.length - 1 - index }[event.key];
		if (move === undefined) return;
		event.preventDefault();
		const next = tabs[Math.max(0, Math.min(tabs.length - 1, index + move))];
		onSelect(next);
		void tick().then(() => document.querySelector<HTMLButtonElement>('.note-tab [aria-selected="true"]')?.focus());
	}
</script>

<div class="tab-history" role="group" aria-label="Note history">
	<button aria-label="Back" title="Back" disabled={!canGoBack} onclick={onBack}>
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
	</button>
	<button aria-label="Forward" title="Forward" disabled={!canGoForward} onclick={onForward}>
		<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>
	</button>
</div>
<div class="note-tabs" role="tablist" aria-label="Open notes">
	{#each tabs as id (id)}
		{@const title = notes.find((n) => n.id === id)?.title ?? 'Untitled'}
		<div class="note-tab" class:active={id === activeId} role="presentation" oncontextmenu={(event) => onContext(event, id)}
			draggable="true"
			ondragstart={(event) => { dragging = id; event.dataTransfer?.setData('text/plain', id); }}
			ondragover={(event) => { event.preventDefault(); moveTab(id); }}
			ondragend={() => (dragging = null)}
		>
			<button role="tab" aria-selected={id === activeId} tabindex={id === activeId ? 0 : -1}
				onclick={() => onSelect(id)}
				onkeydown={(event) => tabKeys(event, id)}
				title={title}
			><span>{title}</span></button>
			<button class="tab-close" aria-label="Close {title} tab" title="Close tab" onclick={() => onClose(id)}>×</button>
		</div>
	{/each}
	<button class="note-tab-add" aria-label="New note" title="New note" onclick={onNew}>＋</button>
</div>
