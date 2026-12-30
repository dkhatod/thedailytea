<script lang="ts">
	import type { components } from '../../lib/api/generated/client';
	import type { PageProps } from './$types';

	type ExtensionPackage = components['schemas']['ExtensionPackage'];

	let { data }: PageProps = $props();

	const KIND_LABELS: Record<string, string> = {
		source: 'Source',
		style: 'Looks & Layouts'
	};
	const PERMISSION_LABELS: Record<string, string> = {
		network: 'Fetches URLs',
		secrets: 'Uses stored secrets',
		layout: 'Changes layout only'
	};
	const TRUST_LABELS: Record<string, string> = {
		operator_code: 'Operator-installed code',
		data_only: 'Data-only pack (no code)'
	};
	const STATUS_LABELS: Record<string, string> = {
		enabled: 'Enabled',
		disabled: 'Disabled'
	};

	function kindLabel(kind: string): string {
		return KIND_LABELS[kind] ?? kind;
	}

	function permissionLabel(code: string): string {
		return PERMISSION_LABELS[code] ?? code;
	}

	function matches(pkg: ExtensionPackage, filter: string): boolean {
		if (filter === 'sources') return pkg.capabilities.some((capability) => capability.kind === 'source');
		if (filter === 'looks') return pkg.capabilities.some((capability) => capability.kind === 'style');
		return true;
	}

	const packages = $derived(data.packages.filter((pkg) => matches(pkg, data.filter)));
</script>

<svelte:head>
	<title>Extensions · The Daily Tea</title>
	<meta name="description" content="Add sources and change how your papers look." />
</svelte:head>

<main class="extensions-desk paper-ground font-serif">
	<div class="wrap">
		<header class="head">
			<p class="eyebrow">The Daily Tea</p>
			<h1>Extensions</h1>
			<p class="lede">Add sources and change how your papers look.</p>
			{#if data.paperName}
				<p class="paper-context">For {data.paperName}</p>
			{/if}
		</header>

		<nav class="jobs" aria-label="Extension jobs">
			<a href="/extensions" aria-current={data.filter === 'all' ? 'page' : undefined}>All</a>
			<a href="/extensions?job=sources" aria-current={data.filter === 'sources' ? 'page' : undefined}>
				Sources
			</a>
			<a href="/extensions?job=looks" aria-current={data.filter === 'looks' ? 'page' : undefined}>
				Looks &amp; Layouts
			</a>
		</nav>

		{#if packages.length === 0}
			<p class="quiet">No extensions to show yet.</p>
		{:else}
			<ul class="cards">
				{#each packages as pkg (pkg.id)}
					<li class="card" data-testid="extension-card">
						<header class="card-head">
							<h2>{pkg.name}</h2>
							<p class="meta">
								Version {pkg.version} · {pkg.owner} · {pkg.license}
							</p>
							{#if pkg.description}
								<p class="description">{pkg.description}</p>
							{/if}
							<p class="compatibility">Works with {pkg.compatibility}</p>
						</header>

						{#each pkg.capabilities as capability (capability.id)}
							<section class="capability" aria-labelledby={`${capability.id}-title`}>
								<h3 id={`${capability.id}-title`}>{kindLabel(capability.kind)}</h3>
								<p class="trust">{TRUST_LABELS[capability.trust_tier] ?? capability.trust_tier}</p>
								<p class="permissions">
									{#if (capability.permissions ?? []).length === 0}
										No extra access
									{:else}
										{#each capability.permissions ?? [] as permission, index (permission)}
											{#if index > 0} · {/if}{permissionLabel(permission)}
										{/each}
									{/if}
								</p>
								<p class="status">{STATUS_LABELS[capability.status] ?? capability.status}</p>
								{#if (capability.used_by ?? []).length > 0}
									<p class="used-by">
										{#if data.paperName && (capability.used_by ?? []).includes(data.paperName)}
											Used by this paper ({data.paperName})
										{:else}
											Used by {(capability.used_by ?? []).join(', ')}
										{/if}
									</p>
								{:else}
									<p class="used-by quiet">Not used by your papers yet</p>
								{/if}
							</section>
						{/each}
					</li>
				{/each}
			</ul>
		{/if}
	</div>
</main>

<style>
	.extensions-desk {
		min-height: 100vh;
		background-color: var(--paper-ground);
		color: var(--paper-ink);
	}
	.wrap {
		max-width: 960px;
		margin: 0 auto;
		padding: 2.5rem 1.25rem 4rem;
	}
	.head h1 {
		margin: 0.25rem 0;
		font-size: clamp(2rem, 4vw, 2.75rem);
		letter-spacing: -0.02em;
	}
	.eyebrow {
		margin: 0;
		font-size: 0.75rem;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--paper-ink-3);
	}
	.lede {
		margin: 0.5rem 0 0;
		color: var(--paper-ink-2);
	}
	.jobs {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin: 1.75rem 0 1.5rem;
	}
	.jobs a {
		padding: 0.4rem 0.85rem;
		border: 1px solid var(--paper-rule);
		border-radius: 999px;
		color: var(--paper-ink);
		text-decoration: none;
		background: var(--paper-sheet);
	}
	.jobs a[aria-current='page'] {
		background: var(--paper-ink);
		border-color: var(--paper-ink);
		color: var(--paper-ground);
	}
	.cards {
		display: grid;
		gap: 1rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.card {
		padding: 1.25rem;
		border: 1px solid var(--paper-rule);
		border-radius: 12px;
		background: var(--paper-sheet);
	}
	.card-head h2 {
		margin: 0;
		font-size: 1.35rem;
	}
	.meta,
	.compatibility,
	.trust,
	.permissions,
	.status,
	.used-by {
		margin: 0.35rem 0 0;
		font-size: 0.9rem;
		color: var(--paper-ink-2);
	}
	.description {
		margin: 0.5rem 0 0;
	}
	.capability {
		margin-top: 1rem;
		padding-top: 1rem;
		border-top: 1px solid var(--paper-rule);
	}
	.capability h3 {
		margin: 0;
		font-size: 1rem;
	}
	.paper-context {
		margin: 0.5rem 0 0;
		font-size: 0.9rem;
		color: var(--paper-ink-2);
	}
	.quiet {
		color: var(--paper-ink-3);
	}
</style>
