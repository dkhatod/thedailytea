<script lang="ts">
 import { tick } from 'svelte';
 import { studySources } from './fixtures';
 let { sources, onChange, onOpen }: { sources: string[]; onChange: (sources: string[]) => void; onOpen: (sourceId: string) => void } = $props();
 let query = $state('');
 let expanded = $state(false);
 let showAll = $state(false);
 let input: HTMLInputElement;
 const available = $derived(studySources.filter(s => !sources.includes(s.item.title!) && `${s.item.title} ${s.item.source}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())).sort((a, b) => Number(!a.item.title!.toLocaleLowerCase().startsWith(query.toLocaleLowerCase())) - Number(!b.item.title!.toLocaleLowerCase().startsWith(query.toLocaleLowerCase()))));
 const results = $derived(showAll ? available : available.slice(0, 3));
 async function removeSource(title: string, button: HTMLButtonElement) {
  const container = button.closest('.sources-property');
  const index = sources.indexOf(title);
  onChange(sources.filter(s => s !== title));
  await tick();
  const remaining = container?.querySelectorAll<HTMLButtonElement>('.remove-source');
  (remaining?.[Math.min(index, remaining.length - 1)] ?? input)?.focus({ preventScroll: true });
 }
 function choose(title: string) {
  if (!sources.includes(title)) onChange([...sources, title]);
  query = ''; showAll = false; expanded = false;
  input?.focus();
 }
 function keydown(event: KeyboardEvent) {
  const container = (event.currentTarget as HTMLElement).closest('.source-picker')!;
  if (event.key === 'Escape') { expanded = false; input?.focus(); event.preventDefault(); }
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
   const buttons = [...container.querySelectorAll<HTMLButtonElement>('.source-result')];
   if (!expanded) { expanded = true; return; }
   const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
   const next = event.key === 'ArrowDown' ? index + 1 : index - 1;
   (buttons[next] ?? input)?.focus();
   event.preventDefault();
  }
  if (event.key === 'Enter' && event.target === input && results[0]) { event.preventDefault(); choose(results[0].item.title!); }
 }
</script>

<div class="sources-property">
 <ul aria-label="Attached sources">
  {#each sources as title (title)}
   {@const source = studySources.find(s => s.item.title === title)}
   <li data-source-id={source?.id}>
    {#if source}<button class="source-title" type="button" onclick={() => onOpen(source.id)}>{title}</button>{:else}<span>{title}</span>{/if}
    <button class="icon-button remove-source" type="button" aria-label="Remove source {title}" title="Remove from this note’s Sources" onclick={(event) => removeSource(title, event.currentTarget)}>×</button>
   </li>
  {/each}
 </ul>
 <!-- Source storage remains title-based for these two fixtures. Duplicate article titles require an ID storage migration first. -->
 <div class="source-picker" role="group" aria-label="Add source">
  <input bind:this={input} onkeydown={keydown} aria-label="Find a source" placeholder="＋ Add source…" value={query} onfocus={() => expanded = true} oninput={(e) => { query = e.currentTarget.value; expanded = true; showAll = false; }} aria-expanded={expanded} aria-controls="study-source-results" />
  {#if expanded}
   <ul id="study-source-results" aria-label="Source results">
    {#each results as source (source.id)}<li data-source-id={source.id}><button class="source-result" type="button" onkeydown={keydown} onclick={() => choose(source.item.title!)}><span>{source.item.title}</span><small>{source.item.source}</small></button></li>{/each}
   </ul>
   {#if !available.length}<p>No matching sources</p>{/if}
   {#if !showAll && available.length > 3}<button type="button" onclick={() => showAll = true}>Show all ({available.length})</button>{/if}
  {/if}
 </div>
</div>

<style>
 .source-picker input { box-sizing: border-box; width: 100%; min-width: 0; font: inherit; padding: .35rem; background: transparent; border: 1px solid #b8ae9b; }
 .source-picker ul { list-style: none; padding: 0; margin: .3rem 0; }
 .source-result { display: grid; width: 100%; text-align: left; gap: .2rem; background: transparent; border: 1px solid #d3cbbd; padding: .5rem; cursor: pointer; font: inherit; }
 small { opacity: .7; }
</style>
