<script lang="ts">
	import { page } from '$app/state';
	import { settingsPath } from '../paper/routes';
	import type { Snippet } from 'svelte';

	let { weatherControl, inert = false }: { weatherControl?: Snippet; inert?: boolean } = $props();
	// Playfair Display is declared in src/lib/fonts/fonts.css (subset).

	const links = [
		{ href: '/home', label: 'Home', path: '/home' },
		{ href: '/sources', label: 'My Sources', path: '/sources' },
		
		{ href: '/archive', label: 'Archive', path: '/archive' },
		{ href: '/profile', label: 'Profile', path: '/profile' }
	];

	const paper = $derived('paper' in page.data ? page.data.paper : null);
	const paperSettings = $derived(paper && typeof paper === 'object' && 'id' in paper && typeof paper.id === 'string'
		? settingsPath(paper.id)
		: page.params.slug ? settingsPath(page.params.slug) : null);

	const dateValue = $derived(
		'today' in page.data && typeof page.data.today === 'string'
			? page.data.today
			: new Date().toISOString()
	);
	const dateLabel = $derived(
		new Intl.DateTimeFormat('en-US', {
			weekday: 'long',
			month: 'long',
			day: 'numeric',
			year: 'numeric',
			timeZone: 'UTC'
		}).format(new Date(dateValue))
	);

	function isCurrent(link: (typeof links)[number]) {
		return page.url.pathname === link.path;
	}
</script>

<header class="mastbar" {inert}>
	<div class="masthead">
		<a class="brand" href="/home">The Daily Tea</a>
		<div class="thick" aria-hidden="true"></div>
		<div class="dateline">
			<span>Vol. I · No. 1</span>
			<time datetime={dateValue.slice(0, 10)}>{dateLabel}</time>
							<div class="weather-slot">{@render weatherControl?.()}</div>

		</div>
		<div class="hair" aria-hidden="true"></div>
		<nav aria-label="Primary">
			{#each links as link (link.href)}
				<a href={link.href} aria-current={isCurrent(link) ? 'page' : undefined}>{link.label}</a>
			{/each}
			{#if paperSettings}
				<a href={paperSettings} aria-current={page.url.pathname === paperSettings ? 'page' : undefined}>Paper settings</a>
			{/if}
		</nav>
					<div class="hair" aria-hidden="true"></div>
	</div>
</header>

<style>
	.mastbar {
		position: absolute;
		top: 0;
		right: 0;
		left: 0;
		z-index: 20;
		padding: 1.5rem 1.5rem 0;
		background: transparent;
		color: var(--masthead-ink, #2a1a10);
		pointer-events: none;
	}

	.masthead {
		width: min(100%, 1180px);
		margin-inline: auto;
		text-align: center;
	}

	.brand {
		color: inherit;
		font-family: 'Playfair Display', Georgia, serif;
		font-size: clamp(40px, 7vw, 76px);
		font-weight: 800;
		line-height: 1;
		letter-spacing: -0.01em;
		text-decoration: none;
		pointer-events: auto;
	}

	.thick {
		height: 5px;
		margin: 14px 0 8px;
		border-radius: 2px;
		background: currentColor;
	}

	.dateline {
		display: grid;
		grid-template-columns: 1fr auto 1fr;
		align-items: center;
		gap: 12px;
		color: color-mix(in srgb, currentColor 72%, transparent);
		font: 600 11px/1.4 system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}

	.weather-slot { justify-self: end; min-width: 0; }

	.dateline > span {
		text-align: left;
	}

	.hair {
		height: 1px;
		margin: 8px 0;
		background: color-mix(in srgb, currentColor 28%, transparent);
	}

	nav {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0 clamp(14px, 3.5vw, 38px);
		padding: 10px 0;
		pointer-events: none;
	}

	nav a {
		position: relative;
		padding: 4px 2px;
		color: color-mix(in srgb, currentColor 72%, transparent);
		font: 600 12px/1.3 system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-decoration: none;
		text-transform: uppercase;
		pointer-events: auto;
	}

	nav a::after {
		position: absolute;
		right: 0;
		bottom: -2px;
		left: 0;
		height: 2px;
		background: currentColor;
		content: '';
		transform: scaleX(0);
		transform-origin: left;
		transition: transform 0.25s;
	}

	nav a:hover::after,
	nav a[aria-current='page']::after {
		transform: scaleX(1);
	}

	@media (max-width: 640px) {
		.mastbar {
			padding: 1rem 1rem 0;
		}

		.dateline {
			grid-template-columns: 1fr auto;
			font-size: 9px;
		}

		.weather-slot { grid-column: 1 / -1; justify-self: center; }
		.weather-slot:empty { display: none; }

		nav {
			column-gap: 14px;
		}
	}
</style>
