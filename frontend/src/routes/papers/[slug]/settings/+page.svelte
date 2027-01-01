<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { postAction, postData } from '../../../../lib/paperSettings/postAction';
	import '../../../../lib/paperSettings/paperSettings.css';
	import PaperSettings from '../../../../lib/paperSettings/PaperSettings.svelte';
	import type { PaperSettingsCallbacks } from '../../../../lib/paperSettings/PaperSettings.svelte';
	import { sourceFromApi } from '../../../../lib/paperSettings/types';
	import {
		routesFromConfig, sectionRowsFromConfig,
		type PaperSectionConfig, type PreviewResult, type RoutingPreview, type SavedSections
	} from '../../../../lib/paperSettings/sections';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const initialSections = $derived(sectionRowsFromConfig(data.sectionsConfig));
	const initialRoutes = $derived(routesFromConfig(data.sectionsConfig.routes));
	const initialGraph = $derived(data.sectionsConfig.graph);
	const initialSources = $derived(data.sources.map(sourceFromApi));
	const toJsDay = (iso: number) => (iso === 7 ? 0 : iso);
	const toIsoDay = (js: number) => (js === 0 ? 7 : js);

	let version = $state(0);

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
		removeSource: async (id) => {
			const result = await postData<{ outcome?: string }>('sourceChange', [['id', id], ['remove', '1']]);
			if (!result.ok) return 'failed';
			return result.data?.outcome === 'gone' ? 'gone' : 'removed';
		},
		restoreSource: (id, snap) =>
			postAction('restoreSource', [
				['id', id],
				...(snap.alias ? ([['alias', snap.alias]] as [string, string][]) : []),
				...(snap.desk !== undefined ? ([['desk', snap.desk ?? '']] as [string, string][]) : []),
				...(snap.treatment !== undefined
					? ([['treatment', snap.treatment === 'always_feature' ? 'always' : snap.treatment === 'list_only' ? 'list' : 'auto']] as [string, string][])
					: []),
				...(snap.muted !== undefined ? ([['muted', snap.muted ? '1' : '0']] as [string, string][]) : [])
			]),
		saveSections: async (config: PaperSectionConfig): Promise<SavedSections> => {
			const result = await postData<Pick<SavedSections, 'sections' | 'receipt'>>('save', [['sections', JSON.stringify(config)]]);
			return result.ok && result.data?.sections
				? { ok: true, sections: result.data.sections, receipt: result.data.receipt }
				: { ok: false };
		},
		previewSections: async (config: PaperSectionConfig): Promise<PreviewResult> => {
			const result = await postData<{ preview: RoutingPreview }>('preview', [['sections', JSON.stringify(config)]]);
			return result.ok && result.data?.preview
				? { ok: true, preview: result.data.preview }
				: { ok: false, message: result.message };
		},
		saveSchedule: (days, time) =>
			postAction('save', [
				...days.map((d) => ['day', String(toIsoDay(d))] as [string, string]),
				['time', time]
			]),
		addNew: async (typed, deskId) => {
			const result = await postData<{ action: 'addSource' }>('addSource', [
				['source', typed],
				...(deskId ? ([['section', deskId]] as [string, string][]) : [])
			]);
			if (!result.ok) return { ok: false, message: result.message };
			await invalidateAll();
			version += 1;
			return { ok: true };
		},
		fetchNow: (id) => postAction('fetchNow', [['id', id]]),
		setTags: (id, tags) => postAction('tags', [['id', id], ['tags', JSON.stringify(tags)]])
	};
</script>

<svelte:head>
	<title>{data.paperName} · Settings · The Daily Tea</title>
	<meta name="description" content={`Follow sources, choose sections and set delivery for ${data.paperName}.`} />
</svelte:head>

<PaperSettings
	slug={data.slug}
	paperName={data.paperName}
	homeHref="/home"
	timezone={data.timezone}
	initialSections={initialSections}
	initialRoutes={initialRoutes}
	initialGraph={initialGraph}
	initialSources={initialSources}
	initialDays={data.days.map(toJsDay)}
	initialTime={data.time}
	initialTab={data.tab}
	initialDesk={data.desk}
	dataVersion={version}
	{callbacks}
/>
