<script lang="ts">
	import { onMount } from 'svelte';
	import { liftDisclosureClip } from '../disclosure';
	import type { SearchPage, SourceChoice } from './data';

	interface Choice { value: string; label: string; tags?: string[] }
	interface Props {
		id: string;
		label: string;
		kind: 'tag' | 'source';
		slug: string;
		selected: string[];
		known?: SourceChoice[];
		tags?: string[];
		section: number;
		onchange: (value: string, selected: boolean) => void;
	}
	let { id, label, kind, slug, selected, known = [], tags = [], section, onchange }: Props = $props();
	let query = $state('');
	let choices = $state<Choice[]>([]);
	let names = $state<Record<string, string>>({});
	let cursor = $state<string | null>(null);
	let status = $state<'ready' | 'loading' | 'error'>('ready');
	let open = $state(false);
	let activeIndex = $state(-1);
	let root: HTMLDivElement;
	let input: HTMLInputElement;
	let request: AbortController | undefined;
	let timer: ReturnType<typeof setTimeout> | undefined;
	let version = 0;
	const options = $derived(choices.filter((choice) => !selected.some((value) => value.toLowerCase() === choice.value.toLowerCase())));
	const expanded = $derived(open && query.trim().length > 0);
	const listId = $derived(`${id}-options`);

	onMount(() => () => { request?.abort(); clearTimeout(timer); });

	function nameOf(value: string) {
		return names[value] ?? known.find((source) => source.alias === value)?.name ?? value;
	}
	async function search(text: string, next: string | null, sequence: number) {
		request?.abort();
		const controller = new AbortController();
		request = controller;
		const params = new URLSearchParams({ q: text });
		if (next) params.set('cursor', next);
		try {
			const response = await fetch(`/papers/${encodeURIComponent(slug)}/settings/search/${kind === 'tag' ? 'tags' : 'sources'}?${params}`, { signal: controller.signal });
			if (!response.ok) throw new Error('Search unavailable');
			const result: SearchPage<string | SourceChoice> = await response.json();
			if (sequence !== version) return;
			const found = result.items.map((item) => typeof item === 'string' ? { value: item, label: item } : { value: item.alias, label: item.name, tags: item.tags });
			choices = next ? [...choices, ...found.filter((item) => !choices.some((old) => old.value === item.value))] : found;
			cursor = result.next_cursor;
			status = 'ready';
		} catch {
			if (!controller.signal.aborted && sequence === version) status = 'error';
		}
	}
	function update(value: string) {
		query = value;
		open = true;
		activeIndex = -1;
		choices = [];
		cursor = null;
		request?.abort();
		clearTimeout(timer);
		const sequence = ++version;
		if (!value.trim()) { status = 'ready'; return; }
		status = 'loading';
		timer = setTimeout(() => void search(value.trim(), null, sequence), 200);
	}
	function choose(choice: Choice) {
		if (!selected.some((value) => value.toLowerCase() === choice.value.toLowerCase())) {
			names = { ...names, [choice.value]: choice.label };
			onchange(choice.value, true);
		}
		update('');
		open = false;
		input.focus();
	}
	function matchedTags(choice: Choice) {
		return (choice.tags ?? []).filter((channel) => tags.some((tag) => tag.trim().toLowerCase() === channel.trim().toLowerCase()));
	}
	function keydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown' && expanded && options.length) {
			event.preventDefault();
			activeIndex = Math.min(activeIndex + 1, options.length - 1);
		} else if (event.key === 'ArrowUp' && expanded && options.length) {
			event.preventDefault();
			activeIndex = Math.max(activeIndex - 1, 0);
		} else if (event.key === 'Enter' && query.trim()) {
			if (activeIndex >= 0 && options[activeIndex]) { event.preventDefault(); choose(options[activeIndex]); }
			else if (kind === 'tag') { event.preventDefault(); choose({ value: query.trim(), label: query.trim() }); }
		} else if (event.key === 'Escape' && expanded) {
			event.preventDefault();
			event.stopPropagation();
			open = false;
		}
	}
	function leave(event: FocusEvent) {
		if (event.relatedTarget instanceof Node && root.contains(event.relatedTarget)) return;
		if (kind === 'tag' && query.trim()) {
			const value = query.trim();
			if (!selected.some((item) => item.toLowerCase() === value.toLowerCase())) onchange(value, true);
			update('');
		}
		open = false;
	}
</script>

<div class="picker" bind:this={root} onfocusout={leave}>
	<div class="field">
		{#each selected as value (value)}
			<span class="chip">{nameOf(value)}<button type="button" aria-label="Remove {kind} {nameOf(value)} from section {section}" onclick={() => onchange(value, false)}>×</button></span>
		{/each}
		<input bind:this={input} {id} role="combobox" aria-label={label} aria-autocomplete="list" aria-expanded={expanded} aria-controls={expanded ? listId : undefined} aria-activedescendant={expanded && activeIndex >= 0 ? `${id}-option-${activeIndex}` : undefined} autocomplete="off" placeholder={kind === 'tag' ? 'Add a tag…' : 'Find a source…'} value={query} onfocus={() => { open = true; }} oninput={(event) => update(event.currentTarget.value)} onkeydown={keydown} />
	</div>
	{#if expanded}
		<div class="popover" use:liftDisclosureClip>
			<div class="options" id={listId} role="listbox" aria-label={kind === 'tag' ? 'Tag suggestions' : 'Source suggestions'}>
				{#each options as option, index (option.value)}
					<button type="button" role="option" id="{id}-option-{index}" aria-selected={activeIndex === index} onpointerdown={(event) => event.preventDefault()} onclick={() => choose(option)}>{option.label}{#if matchedTags(option).length}<small>Included by {matchedTags(option).map((tag) => `#${tag}`).join(' ')}</small>{/if}</button>
				{/each}
			</div>
			{#if status === 'loading'}<p role="status">Searching…</p>
			{:else if status === 'error'}<p role="status">Search unavailable.</p><button type="button" class="more" onclick={() => { input.focus(); status = 'loading'; void search(query.trim(), null, ++version); }}>Try again</button>
			{:else if !options.length}<p role="status">{kind === 'tag' ? 'Press Enter to add this tag.' : 'No sources found.'}</p>{/if}
			{#if cursor}<button type="button" class="more" aria-disabled={status === 'loading'} onclick={() => { if (status !== 'loading') { input.focus(); status = 'loading'; void search(query.trim(), cursor, ++version); } }}>Show more</button>{/if}
		</div>
	{/if}
</div>

<style>
	.picker { position: relative; min-width: 0; }
	.field { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; min-height: 2.55rem; padding: .3rem .35rem .45rem; border: 0; background: var(--pp-band); transition: background 120ms ease; }
	/* The field is a strip of paper, not a box: focus darkens what is already there. */
	.field:focus-within { background: color-mix(in srgb, var(--pp-ink) 5%, transparent); outline: 2px solid var(--pp-mark); outline-offset: 1px; }
	.field input { flex: 1 1 7rem; width: 100%; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--pp-ink); font: .85rem/1.4 var(--font-ui); padding: .25rem 0; }
	.field input::placeholder { color: var(--pp-ink-3); }
	.chip { display: inline-flex; align-items: center; gap: .3rem; padding: .2rem .35rem .2rem .5rem; background: color-mix(in srgb, var(--pp-ink) 7%, transparent); color: var(--pp-ink); font: .78rem/1.3 var(--font-ui); }
	.chip button { border: 0; background: none; color: var(--pp-ink-3); cursor: pointer; font-size: 1rem; line-height: 1; padding: .1rem; }
	.chip button:focus-visible, .more:focus-visible { outline: 2px solid var(--pp-mark); outline-offset: 2px; }
	.popover { position: absolute; top: 100%; left: 0; right: 0; z-index: 15; padding: .25rem; border: 1px solid var(--pp-rule-3); background: var(--pp-band); box-shadow: 0 7px 12px color-mix(in srgb, var(--pp-ink) 13%, transparent); }
	.options { max-height: 14rem; overflow-y: auto; }
	.options button, .more { display: block; width: 100%; border: 0; padding: .55rem; text-align: left; background: transparent; color: var(--pp-ink); font: .82rem/1.35 var(--font-ui); cursor: pointer; }
	.options small { display: block; margin-top: .15rem; color: var(--pp-ink-3); font-size: .73rem; }
	.options button:hover, .options button[aria-selected='true'], .more:hover { background: color-mix(in srgb, var(--pp-ink) 7%, transparent); }
	.popover p { margin: 0; padding: .55rem; color: var(--pp-ink-3); font: .8rem/1.35 var(--font-ui); }
</style>
