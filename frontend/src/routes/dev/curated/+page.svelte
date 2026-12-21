<script lang="ts">
	/**
	 * The walking skeleton's own page (step 1): the plan the server composed,
	 * drawn by the reader with nothing between them. There is no chrome here
	 * yet — this route exists to prove the drawing, not to be a reader.
	 */
	import '../../../lib/curated/curated-fonts.css';
	import PagePlanView from '../../../lib/curated/PagePlanView.svelte';
	import type { PagePlan } from '../../../lib/curated/page-plan';
	import type { PageData } from './$types';
	import { onMount } from 'svelte';

	let { data }: { data: PageData } = $props();
	const plan = $derived(data.plan as PagePlan);
	let hydrated = $state(false);
	onMount(() => {
		hydrated = true;
	});
</script>

<svelte:head>
	<title>Curated page plan — {data.fixture}</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<main class="curated-dev" data-fixture={data.fixture} data-pages={plan.pages.length} data-hydrated={hydrated ? 'true' : undefined}>
	<PagePlanView {plan} pictures={data.pictures} />
</main>

<style>
	/* The application's chrome is not part of a page (page kit §2), and a
	   development route has no reader around the paper yet: the rig covers the
	   chrome rather than pretending it is not there. */
	.curated-dev {
		position: fixed;
		inset: 0;
		z-index: 1000;
		padding: 16px;
		box-sizing: border-box;
		background: #2b2b2b;
		overflow: hidden;
	}
</style>
