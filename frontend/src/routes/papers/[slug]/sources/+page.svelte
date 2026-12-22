<script lang="ts">
	import SourcesPage from '../../../sources/+page.svelte';
	// The route types differ from `routes/sources` only by the `slug` param: same page, same data.
	import type { ComponentProps } from 'svelte';
	import type { PageProps } from './$types';
	let { data, form, params }: PageProps = $props();
	const actionPath = $derived(params.slug ? `/papers/${encodeURIComponent(params.slug)}/sources` : '/sources');
</script>

<SourcesPage {...({ data, form, actionPath } as unknown as ComponentProps<typeof SourcesPage>)} />
