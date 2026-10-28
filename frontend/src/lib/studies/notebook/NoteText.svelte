<script lang="ts">
	import { onDestroy } from 'svelte';
	import { sameTitle, type StudyNote } from './model';
	let { body, notes, onOpen }: { body: string; notes: StudyNote[]; onOpen: (id: string, event?: MouseEvent) => void } = $props();
	let hover = $state<StudyNote | null>(null);
	let point = $state({ x: 0, y: 0 });
	let timer: ReturnType<typeof setTimeout> | undefined;
	onDestroy(() => clearTimeout(timer));
	const blocks = $derived(body.split(/\n\s*\n/).filter(Boolean));
	/** `[[target|label]]`: the label is how the link reads, the target is where it goes. */
	function aliasOf(link: string): string | undefined {
		const label = link.slice(2, -2).split('|')[1]?.trim();
		return label ? label : undefined;
	}
	function find(link: string) {
		const target = link.slice(2, -2).split('|')[0].trim();
		if (target.startsWith('id:')) return notes.find((n) => n.id === target.slice(3));
		const matches = notes.filter((n) => sameTitle(n.title, target));
		return matches.length === 1 ? matches[0] : undefined;
	}
	function preview(note: StudyNote, element: HTMLElement) {
		clearTimeout(timer);
		const box = element.getBoundingClientRect();
		point = { x: Math.max(12, Math.min(box.left, window.innerWidth - 312)), y: Math.max(12, Math.min(box.bottom + 8, window.innerHeight - 200)) };
		hover = note;
	}
	function leave() { timer = setTimeout(() => { hover = null; }, 180); }
</script>

<svelte:window onkeydown={(event) => { if (event.key === 'Escape') hover = null; }} />

{#snippet inline(text: string)}
	{#each text.split(/(\[\[[^\]\n]+\]\]|\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`)/g) as part, index (index)}
		{@const note = part.startsWith('[[') ? find(part) : undefined}
		{#if note}
			<a href="#note-{note.id}" onclick={(event) => { event.preventDefault(); hover = null; onOpen(note.id, event); }} onpointerenter={(event) => preview(note, event.currentTarget)} onpointerleave={leave}>{aliasOf(part) ?? note.title}</a>
		{:else if part.startsWith('**') && part.endsWith('**') && part.length > 4}<strong>{part.slice(2, -2)}</strong>
		{:else if part.startsWith('*') && part.endsWith('*') && part.length > 2}<em>{part.slice(1, -1)}</em>
		{:else if part.startsWith('`') && part.endsWith('`') && part.length > 2}<code>{part.slice(1, -1)}</code>
		{:else}{part}{/if}
	{/each}
{/snippet}

<div class="note-prose">
	{#each blocks as block, index (index)}
		{#if block.startsWith('> [!')}
			<aside class="callout"><strong>{block.split('\n')[0].replace(/^> \[![^\]]+\]\s*/, '') || 'Note'}</strong><p>{@render inline(block.split('\n').slice(1).map((line) => line.replace(/^>\s?/, '')).join(' '))}</p></aside>
		{:else if block.startsWith('## ')}<h3>{@render inline(block.slice(3))}</h3>
		{:else if block.startsWith('# ')}<h2>{@render inline(block.slice(2))}</h2>
		{:else if block.startsWith('- ')}<ul>{#each block.split('\n') as line, i (i)}<li>{@render inline(line.replace(/^- /, ''))}</li>{/each}</ul>
		{:else if block.startsWith('> ')}<blockquote>{@render inline(block.replace(/^>\s?/gm, ''))}</blockquote>
		{:else}<p>{@render inline(block)}</p>{/if}
	{/each}
</div>
{#if hover}
	<div class="note-hover" role="tooltip" style:left="{point.x}px" style:top="{point.y}px" onpointerenter={() => clearTimeout(timer)} onpointerleave={leave}>
		<strong>{hover.title}</strong><p>{hover.body.replace(/\[\[|\]\]/g, '').slice(0, 170)}…</p>
	</div>
{/if}

<style>
	.note-prose { font: var(--notebook-writing-size, 17px)/1.8 var(--notebook-writing-font, 'Source Serif 4', Georgia, serif); overflow-wrap: anywhere; }
	p, ul, blockquote { margin: 0 0 1.2em; }
	ul { padding-left: 1.3em; list-style: disc; }
	h2, h3 { margin: 1.7em 0 .6em; font-size: 1.2em; font-weight: 600; line-height: 1.3; }
	a { color: var(--n-accent, #855b20); text-decoration: underline; text-decoration-color: #c6b797; text-underline-offset: 3px; }
	blockquote, .callout { padding: 10px 15px; border-left: 2px solid var(--n-accent, #855b20); }
	.callout { margin: 1.3em 0; background: var(--n-panel, #f3eee3); border-radius: 0 8px 8px 0; font-size: .94em; }
	.callout strong { font: 600 12px/1.5 system-ui, sans-serif; }
	.callout p { margin: 5px 0 0; }
	.note-hover { position: fixed; z-index: 150; width: 288px; max-height: 180px; overflow: auto; padding: 16px; border: 1px solid var(--n-line, #ded7c8); border-radius: 10px; background: var(--n-bg, #fbfaf7); box-shadow: 0 10px 30px #211e1926; font: 13px/1.6 system-ui, sans-serif; pointer-events: auto; }
	.note-hover p { margin: 7px 0 0; color: var(--n-muted, #6f665a); }
</style>
