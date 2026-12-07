<script lang="ts">
	import SourcesPage from '../../../sources/+page.svelte';
	// The route types differ from `routes/sources` only by the `slug` param: same page, same data.
	import type { ComponentProps } from 'svelte';
	const props = $props();
</script>

<SourcesPage {...(props as unknown as ComponentProps<typeof SourcesPage>)} />
