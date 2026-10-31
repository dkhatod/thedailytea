<script lang="ts">
	import { tick } from 'svelte';
	import type { NoteDraft } from './syncQueue';

	interface Props {
		notes: NoteDraft[];
		activeKey: string | null;
		tabs: string[];
		canGoBack: boolean;
		canGoForward: boolean;
		onOpen: (key: string) => void;
		onClose: (key: string) => void;
		onMove: (keys: string[]) => void;
		onBack: () => void;
		onForward: () => void;
		onCreate: () => void;
		onContextMenu: (event: MouseEvent, key: string) => void;
	}

	let { notes, activeKey, tabs, canGoBack, canGoForward, onOpen, onClose, onMove, onBack, onForward, onCreate, onContextMenu }: Props = $props();
	let dragging = $state<string | null>(null);
	let dragOriginal: string[] = [];
	let dragCommitted = false;
	let tabAnnouncement = $state('');

	async function focusActiveTab(): Promise<void> {
		await tick();
		document.querySelector<HTMLButtonElement>('.note-tabs [aria-selected="true"]')?.focus();
	}

	function moveTab(key: string, target: number): void {
		const from = tabs.indexOf(key);
		if (from < 0 || target < 0 || target >= tabs.length || from === target) return;
		const next = [...tabs];
		next.splice(from, 1);
		next.splice(target, 0, key);
		onMove(next);
	}

	function startTabDrag(event: DragEvent, key: string): void {
		if (!(event.target instanceof Element) || event.target.closest('.tab-close') || !event.dataTransfer) {
			event.preventDefault();
			return;
		}
		dragging = key;
		dragOriginal = [...tabs];
		dragCommitted = false;
		event.dataTransfer.effectAllowed = 'move';
		event.dataTransfer.setData('text/plain', key);
	}

	function hoverTab(event: DragEvent, key: string): void {
		if (!dragging || !event.dataTransfer || !tabs.includes(dragging)) return;
		event.preventDefault();
		event.dataTransfer.dropEffect = 'move';
		moveTab(dragging, tabs.indexOf(key));
	}

	function finishTabDrag(): void {
		if (dragging && !dragCommitted) {
			const current = tabs;
			onMove([...dragOriginal.filter((key) => current.includes(key)), ...current.filter((key) => !dragOriginal.includes(key))]);
		}
		dragging = null;
	}

	function tabKeys(event: KeyboardEvent, key: string): void {
		if (event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
			event.preventDefault();
			const target = tabs.indexOf(key) + (event.key === 'ArrowLeft' ? -1 : 1);
			if (target >= 0 && target < tabs.length) {
				const tab = event.currentTarget as HTMLElement;
				moveTab(key, target);
				tabAnnouncement = `${notes.find((note) => note.key === key)?.title || 'Untitled note'} moved to position ${target + 1} of ${tabs.length}.`;
				void tick().then(() => tab.focus());
			}
			return;
		}
		if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
		const index = tabs.indexOf(key);
		const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1
			: event.key === 'ArrowLeft' ? Math.max(0, index - 1)
				: event.key === 'ArrowRight' ? Math.min(tabs.length - 1, index + 1) : null;
		if (next === null) return;
		event.preventDefault();
		onOpen(tabs[next]);
		void focusActiveTab();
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
<div class="note-tabs" role="tablist" aria-label="Open notes" aria-describedby="tab-move-help">
	<span id="tab-move-help" class="sr-only">Drag tabs to rearrange. On a focused tab, press Alt Shift and left or right arrow to move it.</span>
	<span class="sr-only" role="status" aria-live="polite">{tabAnnouncement}</span>
	{#each tabs as key (key)}
		{@const tab = notes.find((note) => note.key === key)}
		{#if tab}
			<div class="note-tab" class:active={key === activeKey} class:dragging={key === dragging} role="presentation" oncontextmenu={(event) => onContextMenu(event, key)}
				draggable="true" ondragstart={(event) => startTabDrag(event, key)} ondragover={(event) => hoverTab(event, key)}
				ondrop={(event) => { if (dragging && event.dataTransfer?.getData('text/plain') === dragging) { event.preventDefault(); dragCommitted = true; } }} ondragend={finishTabDrag}>
				<button
					role="tab"
					aria-selected={key === activeKey}
					title="Drag to rearrange; Alt Shift + arrow moves this tab"
					tabindex={key === activeKey ? 0 : -1}
					onkeydown={(event) => tabKeys(event, key)}
					onclick={() => onOpen(key)}
				>
					<span>{tab.title || 'Untitled note'}</span>
				</button>
				<button
					class="tab-close"
					aria-label="Close {tab.title || 'Untitled note'} tab"
					title={tabs.length <= 1 ? 'Keep one note open' : 'Close tab'}
					disabled={tabs.length <= 1}
					onclick={() => onClose(key)}>×</button
				>
			</div>
		{/if}
	{/each}
	<button class="note-tab-add" aria-label="New note" title="New note" onclick={() => onCreate()}
		>＋</button
	>
</div>

<style>
	.note-tab.dragging { opacity: 0.55; }
</style>
