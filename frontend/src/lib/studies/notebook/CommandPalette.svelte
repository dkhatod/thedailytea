<script lang="ts">
	import { tick } from 'svelte';
	import { sameTitle, type StudyNote } from './model';

	/**
	 * Switch notes by title or find commands here. The full library search has
	 * its own richer query grammar for tags, properties and operators.
	 */
	let {
		open = false,
		mode = 'all',
		notes,
		commands,
		onClose,
		onOpenNote,
		onCreate
	}: {
		open?: boolean;
		/** 'notes' is the quick switcher: title or create; 'all' adds commands. */
		mode?: 'all' | 'notes';
		notes: StudyNote[];
		commands: { label: string; hint?: string; run: () => void }[];
		onClose: (accepted?: boolean) => void;
		onOpenNote: (id: string) => void;
		onCreate?: (title: string) => void;
	} = $props();

	let query = $state('');
	let index = $state(0);
	let field = $state<HTMLInputElement>();
	let panel = $state<HTMLDivElement>();

	type Item = { key: string; label: string; hint: string; run: () => void };
	const items = $derived.by<Item[]>(() => {
		const title = query.trim().replace(/\s+/g, ' ');
		const q = title.normalize('NFKC').toLocaleLowerCase();
		const noteItems: Item[] = notes.map((note) => ({
			key: `note:${note.id}`,
			label: note.title,
			hint: note.articleId ? 'Note about an article' : note.tags.map((tag) => `#${tag}`).join(' ') || 'Note',
			run: () => onOpenNote(note.id)
		}));
		const commandItems: Item[] = commands.map((command) => ({
			key: `cmd:${command.label}`,
			label: command.label,
			hint: command.hint ?? 'Command',
			run: command.run
		}));
		const all = mode === 'notes' ? noteItems : [...commandItems, ...noteItems];
		const filtered = q ? all.filter((item) => (mode === 'notes' ? item.label : `${item.label} ${item.hint}`).normalize('NFKC').replace(/\s+/g, ' ').toLocaleLowerCase().includes(q)) : all;
		if (mode === 'notes' && title && title.length <= 200 && onCreate && !notes.some((note) => sameTitle(note.title, title))) {
			filtered.push({
				key: 'create',
				label: `Create “${title}”`,
				hint: 'New note',
				run: () => {
					const current = query.trim().replace(/\s+/g, ' ');
					if (!current || current.length > 200) return;
					const duplicate = notes.find((note) => sameTitle(note.title, current));
					if (duplicate) onOpenNote(duplicate.id);
					else onCreate(current);
				}
			});
		}
		return filtered;
	});

	$effect(() => {
		if (!open) return;
		mode; // A switch while open starts a fresh search.
		query = '';
		index = 0;
		void tick().then(() => field?.focus());
	});

	$effect(() => {
		if (index >= items.length) index = Math.max(0, items.length - 1);
	});

	function revealSelection() {
		void tick().then(() => panel?.querySelector<HTMLElement>(`#palette-${index}`)?.scrollIntoView({ block: 'nearest' }));
	}

	function move(delta: number) {
		if (!items.length) return;
		index = (index + delta + items.length) % items.length;
		revealSelection();
	}

	function run(item: Item | undefined) {
		if (!item) return;
		onClose(true);
		item.run();
	}

	function keydown(event: KeyboardEvent) {
		if (event.isComposing || event.keyCode === 229) return;
		if (event.key === 'Escape') { event.preventDefault(); onClose(); return; }
		if (event.target !== field && event.key !== 'Tab') return;
		if (event.key === 'Tab') {
			const focusable = [...(panel?.querySelectorAll<HTMLElement>('input, button:not([disabled])') ?? [])];
			const current = focusable.indexOf(document.activeElement as HTMLElement);
			if (focusable.length) {
				event.preventDefault();
				focusable[(current + (event.shiftKey ? -1 : 1) + focusable.length) % focusable.length]?.focus();
			}
		} else if (event.key === 'ArrowDown') { event.preventDefault(); move(1); }
		else if (event.key === 'ArrowUp') { event.preventDefault(); move(-1); }
		else if (event.key === 'Enter') { event.preventDefault(); run(items[index]); }
	}
</script>

{#if open}
	<div class="palette" role="dialog" aria-modal="true" aria-label="Command palette" tabindex="-1" onkeydown={keydown}>
		<button class="palette-scrim" tabindex="-1" aria-label="Close command palette" onclick={() => onClose()}></button>
		<div class="palette-panel" bind:this={panel}>
			<input
				bind:this={field}
				bind:value={query}
				oninput={() => { index = 0; revealSelection(); }}
				aria-label={mode === 'notes' ? 'Switch to a note' : 'Search notes and commands'}
				placeholder={mode === 'notes' ? 'Go to a note, or type a new name…' : 'Search notes, or type a command…'}
				autocomplete="off"
				role="combobox"
				aria-expanded="true"
				aria-controls="palette-list"
				aria-activedescendant={items[index] ? `palette-${index}` : undefined}
			/>
			<ul id="palette-list" role="listbox" aria-label="Results">
				{#each items as item, i (item.key)}
					<li id="palette-{i}" role="option" aria-selected={i === index} class:chosen={i === index}>
						<button type="button" onclick={() => run(items.find((candidate) => candidate.key === item.key))} onpointerenter={() => (index = i)}>
							<span>{item.label}</span>
							<small>{item.hint}</small>
						</button>
					</li>
				{:else}
					<li class="palette-empty">Nothing matches “{query}”.</li>
				{/each}
			</ul>
			<p class="palette-foot">↑ ↓ to choose · Enter to run · Esc to close</p>
		</div>
	</div>
{/if}

<style>
	.palette { position: fixed; inset: 0; z-index: 90; display: grid; place-items: start center; padding-top: 12vh; }
	.palette-scrim { position: absolute; inset: 0; border: 0; background: #211e1940; backdrop-filter: blur(1.5px); }
	.palette-panel { position: relative; width: min(560px, calc(100vw - 32px)); max-height: 62vh; display: flex; flex-direction: column; overflow: hidden; border: 1px solid var(--n-line); border-radius: 14px; background: var(--n-note); box-shadow: 0 24px 60px #211e1933; }
	.palette-panel input { width: 100%; padding: 15px 16px; border: 0; border-bottom: 1px solid var(--n-line); background: transparent; color: var(--n-fg); font: 15px/1.4 system-ui, sans-serif; }
	.palette-panel input:focus { outline: none; }
	.palette-panel ul { margin: 0; padding: 6px; overflow-y: auto; list-style: none; }
	.palette-panel li button { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; width: 100%; padding: 9px 10px; border: 0; border-radius: 8px; background: transparent; color: var(--n-fg); text-align: left; cursor: pointer; }
	.palette-panel li.chosen button { background: var(--n-panel); }
	.palette-panel li span { font: 13px/1.4 system-ui, sans-serif; }
	.palette-panel li small { color: var(--n-muted); font: 11px/1.4 system-ui, sans-serif; }
	.palette-empty { padding: 14px 12px; color: var(--n-muted); font: 12px system-ui, sans-serif; }
	.palette-foot { margin: 0; padding: 9px 14px 11px; border-top: 1px solid var(--n-line); color: var(--n-muted); font: 11px/1.5 system-ui, sans-serif; }
</style>
