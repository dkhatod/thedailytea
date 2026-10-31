<script lang="ts">
 import type { Snippet } from 'svelte';
 import { SOURCE_FIELDS } from './sourceSchema';
 import type { StudyNote } from './model';
 import type { StudyProperty } from './propertiesTypes';
 import SourcesProperty from './SourcesProperty.svelte';
 import TokenField from './TokenField.svelte';
 let { note, articleTitle = '', showSources = true, sourcesSlot, suggestions = [], onChange, onOpen }: { note: StudyNote; articleTitle?: string; showSources?: boolean; sourcesSlot?: Snippet; suggestions?: string[]; onChange: (patch: Partial<StudyNote>) => void; onOpen: (sourceId: string) => void } = $props();
 let message = $state('');
 /** A note started from an article is bound to it: the binding is a fact, not a field. */
 const boundToArticle = $derived(!!note.articleId);
 // The fields a source note is made of, so a source is not a blank note.
 const sourceFields = SOURCE_FIELDS.filter((field) => field.automatic).slice(0, 5);
 const isSource = $derived(boundToArticle || note.sources.length > 0 || (note.properties ?? []).some((p) => p.name.toLowerCase() === 'type' && p.value.toLowerCase() === 'source'));
 const types: StudyProperty['type'][] = ['text', 'list', 'number', 'checkbox', 'date', 'datetime'];
 function patch(id: string, change: Partial<StudyProperty>) {
  onChange({ properties: (note.properties ?? []).map(p => p.id === id ? { ...p, ...change } : p) });
 }
 function valid(value: string, type: StudyProperty['type']) {
  if (!value || type === 'text' || type === 'list') return true;
  if (type === 'checkbox') return ['true', 'false'].includes(value);
  // Use the destination control's own sanitisation, not permissive Number/regex checks.
  const input = document.createElement('input');
  input.type = type === 'datetime' ? 'datetime-local' : type;
  input.value = value;
  return input.value === value;
 }
 function changeType(property: StudyProperty, type: StudyProperty['type'], select: HTMLSelectElement) {
  if (!valid(property.value, type)) {
   message = `Cannot change ${property.name} to ${type} without losing its value. Edit or clear the value first.`;
   select.value = property.type;
   return;
  }
  message = '';
  patch(property.id, { type });
 }
 function add(name = 'Property', value = '') {
  onChange({ properties: [...(note.properties ?? []), { id: crypto.randomUUID(), name, type: 'text', value }] });
 }
 function stamp(value?: string) {
  const date = value ? new Date(value) : null;
  return date && Number.isFinite(date.getTime()) ? date.toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : null;
 }
</script>

<details class="note-properties">
<summary>Properties</summary>
<div class="property-row"><span>Tags</span><TokenField values={note.tags} label="Tags" placeholder="Add tag…" {suggestions} onChange={(tags) => onChange({ tags })} /></div>
{#if boundToArticle}
 <div class="property-row"><span>Article</span><span class="property-fixed">{articleTitle || note.sources[0] || 'None'}</span></div>
{/if}
{#if sourcesSlot}<div class="property-row"><span>Sources</span>{@render sourcesSlot()}</div>{:else if showSources}<div class="property-row"><span>Sources</span><SourcesProperty sources={note.sources} onChange={(sources) => onChange({ sources })} {onOpen} /></div>{/if}
 {#each (note.properties ?? []).filter((property) => !sourcesSlot || property.name.toLowerCase() !== 'sources') as property (property.id)}
  <div class="custom-property" data-property-id={property.id}>
   <input aria-label="Property name" value={property.name} onchange={(e) => patch(property.id, { name: e.currentTarget.value })} />
   <select aria-label="Type for {property.name}" value={property.type} onchange={(e) => changeType(property, e.currentTarget.value as StudyProperty['type'], e.currentTarget)}>{#each types as type (type)}<option value={type}>{type}</option>{/each}</select>
   {#if property.type === 'checkbox'}
    <input type="checkbox" aria-label="Value for {property.name}" checked={property.value === 'true'} onchange={(e) => patch(property.id, { value: String(e.currentTarget.checked) })} />
   {:else if property.type === 'list'}
    <TokenField
     values={property.value.split(',').map((v) => v.trim()).filter(Boolean)}
     label="Value for {property.name}"
     placeholder="Add value…"
     onChange={(values) => patch(property.id, { value: values.join(', ') })}
    />
   {:else}
    <input aria-label="Value for {property.name}" type={property.type === 'datetime' ? 'datetime-local' : property.type} value={property.value} placeholder="Value" onchange={(e) => patch(property.id, { value: e.currentTarget.value })} />
   {/if}
   <button type="button" aria-label="Remove property {property.name}" onclick={() => onChange({ properties: (note.properties ?? []).filter(p => p.id !== property.id) })}>×</button>
  </div>
 {/each}
 {#if !(note.properties ?? []).some(p => p.name.toLowerCase() === 'type')}
  <div class="property-suggestions">Suggested type: {#each ['source', 'moc', 'note'] as value (value)}<button type="button" onclick={() => add('type', value)}>{value}</button>{/each}</div>
 {/if}
 {#if isSource}
  <div class="property-suggestions">Suggested fields: {#each sourceFields as field (field.name)}<button type="button" title={field.hint} onclick={() => add(field.name)}>{field.name}</button>{/each}</div>
 {/if}
 <button type="button" onclick={() => add()}>＋ Add property</button>
 {#if message}<p role="alert">{message}</p>{/if}
 {#if stamp(note.createdAt)}<p>Created {stamp(note.createdAt)}</p>{/if}
 {#if stamp(note.updatedAt)}<p>Updated {stamp(note.updatedAt)}</p>{/if}
</details>

<style>
 .note-properties { padding: .35rem 0; font-size: 13px; }
 summary { cursor: pointer; font-weight: 500; }
 .note-properties[open] { padding-bottom: 1rem; }
 .property-fixed { padding: .3rem 0; font-size: 12px; line-height: 1.5; }
 .property-row { display: grid; grid-template-columns: 4rem minmax(0, 1fr); align-items: start; gap: .5rem; margin-block: .5rem; }
 .custom-property { display: grid; grid-template-columns: minmax(0, 1fr) 6rem minmax(0, 1.5fr) 2rem; gap: .35rem; margin-block: .4rem; }
 input, select { min-width: 0; width: 100%; font: inherit; background: transparent; border: 1px solid #b8ae9b; padding: .3rem; box-sizing: border-box; }
 button { font: inherit; cursor: pointer; }
 .property-suggestions { display: flex; gap: .4rem; flex-wrap: wrap; margin-block: .5rem; }
 @media (max-width: 500px) { .custom-property { grid-template-columns: minmax(0, 1fr) 5rem; } }
</style>
