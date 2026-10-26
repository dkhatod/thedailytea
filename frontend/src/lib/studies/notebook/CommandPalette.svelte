<script lang="ts">
	import { tick } from 'svelte';
	import type { StudyNote } from './model';

	/**
	 * One field for everything: notes, operators and commands. It replaces
	 * hunting through panels, so the chrome stays out of the way. Not a second
	 * search engine — it runs the same query as the library.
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
		onClose: () => void;
		onOpenNote: (id: string) => void;
		onCreate?: (title: string) => void;
	} = $props();

	let query = $state('');
	let index = $state(0);
	let field = $state<HTMLInputElement>();

	type Item = { key: string; label: string; hint: string; run: () => void };
	const items = $derived.by<Item[]>(() => {
		const q = query.trim().toLocaleLowerCase();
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
		const all = [...commandItems, ...noteItems];
		const filtered = q ? all.filter((item) => `${item.label} ${item.hint}`.toLocaleLowerCase().includes(q)) : all;
		if (mode === 'notes' && query.trim() && onCreate && !notes.some((note) => note.title.toLocaleLowerCase() === q)) {
			filtered.unshift({
				key: 'create',
				label: `Create “${query.trim()}”`,
				hint: 'New note',
				run: () => onCreate(query.trim())
			});
		}
		return filtered;
	});

	$effect(() => {
		if (!open) return;
		query = '';
		index = 0;
		void tick().then(() => field?.focus());
	});

	function move(delta: number) {
		if (!items.length) return;
		index = (index + delta + items.length) % items.length;
	}

	function run(item: Item | undefined) {
		if (!item) return;
		item.run();
		onClose();
	}

	function keydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown') { event.preventDefault(); move(1); }
		else if (event.key === 'ArrowUp') { event.preventDefault(); move(-1); }
		else if (event.key === 'Enter') { event.preventDefault(); run(items[index]); }
		else if (event.key === 'Escape') { event.preventDefault(); onClose(); }
	}
</script>

{#if open}
	<div class="palette" role="dialog" aria-modal="true" aria-label="Command palette">
		<button class="palette-scrim" tabindex="-1" aria-label="Close command palette" onclick={onClose}></button>
		<div class="palette-panel">
			<input
				bind:this={field}
				bind:value={query}
				onkeydown={keydown}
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
						<button type="button" onclick={() => run(item)} onpointerenter={() => (index = i)}>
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
