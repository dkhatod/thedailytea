<script lang="ts">
	   
                                                                      
                                                                     
                                                                     
                                                                        
                                                       
    
	import { deserialize } from '$app/forms';
	import { invalidateAll } from '$app/navigation';
	import '../../../../lib/paperSettings/paperSettings.css';
	import PaperSettings from '../../../../lib/paperSettings/PaperSettings.svelte';
	import type { PaperSettingsCallbacks } from '../../../../lib/paperSettings/PaperSettings.svelte';
	import { sectionFromApi, sourceFromApi } from '../../../../lib/paperSettings/types';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	                                                                     
	                                                                      
	const initialSections = $derived(data.deskRows.map(sectionFromApi));
	const initialSources = $derived(data.sources.map(sourceFromApi));
	const toJsDay = (iso: number) => (iso === 7 ? 0 : iso);
	const toIsoDay = (js: number) => (js === 0 ? 7 : js);

	let version = $state(0);

	async function postAction(name: string, entries: [string, string][]): Promise<boolean> {
		const form = new FormData();
		for (const [k, v] of entries) form.append(k, v);
		try {
			const res = await fetch(`?/${name}`, {
				method: 'POST',
				body: form,
				headers: { 'x-sveltekit-invalidated': '01' }
			});
			const text = await res.text();
			try {
				const r = deserialize(text);
				return r.type === 'success' || r.type === 'redirect';
			} catch {
				return res.ok;
			}
		} catch {
			return false;
		}
	}

	const callbacks: PaperSettingsCallbacks = {
		saveSourceChange: (id, change) =>
			postAction('sourceChange', [
				['id', id],
				...(change.desk !== undefined ? ([['desk', change.desk ?? '']] as [string, string][]) : []),
				...(change.treatment !== undefined
					? ([['treatment', change.treatment === 'always_feature' ? 'always' : change.treatment === 'list_only' ? 'list' : 'auto']] as [string, string][])
					: []),
				...(change.muted !== undefined ? ([['muted', change.muted ? '1' : '0']] as [string, string][]) : [])
			]),
		removeSource: (id) => postAction('sourceChange', [['id', id], ['remove', '1']]),
		saveDesks: (sections) =>
			postAction('save', [
				['desks', JSON.stringify(sections.map((s) => ({
					desk_id: s.id, room: s.room, hidden: s.hidden, position: s.position,
					...(s.cloth ? { cloth: s.cloth } : {}),
					...(s.isReader ? { name: s.name, parent_desk_id: s.parent } : {})
				})))]
			]),
		saveSchedule: (days, time) =>
			postAction('save', [
				...days.map((d) => ['day', String(toIsoDay(d))] as [string, string]),
				['time', time]
			]),
		addNew: async (typed, deskId) => {
			const ok = await postAction('addSource', [
				['source', typed],
				...(deskId ? ([['section', deskId]] as [string, string][]) : [])
			]);
			if (ok) {
				await invalidateAll();
				version += 1;
			}
			return ok;
		},
		fetchNow: (id) => postAction('fetchNow', [['id', id]]),
		setTags: (id, tags) => postAction('tags', [['id', id], ['tags', JSON.stringify(tags)]])
	};
</script>

<PaperSettings
	slug={data.slug}
	paperName={data.paperName}
	homeHref="/home"
	timezone={data.timezone}
	initialSections={initialSections}
	initialSources={initialSources}
	initialDays={data.days.map(toJsDay)}
	initialTime={data.time}
	initialTab={data.tab}
	initialDesk={data.desk}
	dataVersion={version}
	{callbacks}
/>
