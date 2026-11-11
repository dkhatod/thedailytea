<script lang="ts">

	import { afterNavigate } from '$app/navigation';
	import { onDestroy, onMount, tick } from 'svelte';
		import { greeting, todayCounts } from './summary';
	import { readEditionView, VIEW_STORAGE_PREFIX } from '../../lib/paper/editionViews';
	// Playfair Display is declared in src/lib/fonts/fonts.css (subset).
	import { homeWeather } from '../../lib/weather/context';
	import WeatherBackdrop from '../../lib/weather/WeatherBackdrop.svelte';
	import { readerPath } from '../../lib/paper/routes';
	import DeliveryScene from './DeliveryScene.svelte';
	import { describeNote, describeStatus } from '../../lib/paper/status';
		import { getDeliveryLifecycle } from '../../lib/delivery';
	import type { HomePageData } from './+page.server';

	let { data }: { data: HomePageData } = $props();
	let view = $state<'covers' | 'list'>('covers');
		const deliveryLifecycle = getDeliveryLifecycle();
		let showDelivery = $state(false);
				let deliveryReady = $state(false);
		onMount(() => {
			// The loader timestamp identifies this one-shot auth payload, even in navigation cache.
					showDelivery = deliveryLifecycle.claim(data.showDelivery ? data.today : undefined);
									deliveryReady = true;
		});
		let localNow = $state<Date | null>(null);
		let timeZone = $state('UTC');
		function refreshClock() {
			timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
			localNow = new Date();
		}
		onMount(() => {
			refreshClock();
			const timer = setInterval(refreshClock, 60_000);
			return () => clearInterval(timer);
		});
		const salutation = $derived(localNow ? greeting(localNow.getHours()) : 'Welcome');
		const totals = $derived(todayCounts(data.editions ?? null, localNow ?? new Date(data.today), timeZone));
	const weather = homeWeather();
	const theme = $derived(weather?.theme ?? 'neutral');
	const delivering = $derived(weather?.delivering ?? false);
		onDestroy(() => { if (weather) weather.delivering = false; });
	let heading: HTMLHeadingElement;
	let readStatus = $state<'pending' | 'read' | 'unread' | 'unavailable'>('pending');
	const readLabel = $derived(readStatus === 'read' ? 'Read' : readStatus === 'unread' ? 'New today' : readStatus === 'pending' ? '…' : 'Status unavailable');
	function refreshReadStatus() {
		if (!data.paper || !data.latest || data.error) return;
		const viewed = readEditionView(data.paper.id, data.latest.number);
		readStatus = viewed === null ? 'unavailable' : viewed ? 'read' : 'unread';
	}
	afterNavigate(refreshReadStatus);
	function readStorageChanged(event: StorageEvent) {
		if (event.key === null || event.key.startsWith(VIEW_STORAGE_PREFIX)) refreshReadStatus();
	}
	async function finishDelivery() {
		const restoreFocus = document.activeElement?.closest('.delivery-scene');
		if (weather) weather.delivering = false;
		await tick();
		if (restoreFocus) heading?.focus({ preventScroll: true });
	}
	const date = $derived(new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(new Date(data.today)));
	// The server cannot know the reader's timezone. Start with UTC for hydration,
	// then format the edition date in the browser's timezone after mounting.
	let readerTimezone = $state('UTC');
	const composed = $derived(data.latest?.composed_at && Number.isFinite(Date.parse(data.latest.composed_at))
		? new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: readerTimezone }).format(new Date(data.latest.composed_at)) : null);
	const href = $derived(data.paper && data.latest ? readerPath(data.paper.id, data.latest.number) : null);
	const count = $derived(data.latest?.item_count);
	// Why today's paper is late or missing (TASK-U0004), in the reader's timezone.
	const statusMessage = $derived(describeStatus(data.paperStatus?.status, timeZone));
	const lateNote = $derived.by(() => {
		const note = data.paperStatus?.notes.find((n) => n.code === 'catchup' && n.params.edition_number === data.latest?.number);
		return note ? describeNote(note, timeZone) : null;
	});

	onMount(() => {
		readerTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
	});
</script>

<svelte:window onstorage={readStorageChanged} onpageshow={refreshReadStatus} onfocus={refreshReadStatus} />

<svelte:head><title>Your newsstand · The Daily Tea</title><meta name="description" content="Your own papers. A finite read, at your own pace." /></svelte:head>

<!-- Keep the fullscreen overlay outside the isolated paper surface so its existing
     fade reveals the root masthead and Home together. -->
{#if showDelivery}
	<DeliveryScene {theme} {date} onstart={() => { if (weather) weather.delivering = true; }} oncomplete={finishDelivery} />
{/if}
<div class="newsstand" data-weather={theme} data-delivery-pending={!deliveryReady}>
	<div class="homepage-content" inert={delivering}>
	<WeatherBackdrop {theme} />
	<div class="page">
		<main>
			<div class="editions-toolbar">
							<h1 class="greeting" id="papers" bind:this={heading} tabindex="-1">{salutation}{data.username ? `, ${data.username}` : ''}</h1>
				<div class="seg" role="group" aria-label="Choose view"><button aria-pressed={view === 'covers'} onclick={() => view = 'covers'}>Covers</button><button aria-pressed={view === 'list'} onclick={() => view = 'list'}>List</button></div>
			</div>
			<p class="section-head" title="Editions composed today for your current paper: new contains items; quiet contains none.">Today’s editions{localNow ? '' : ' (UTC)'} · {totals ? `${totals.fresh} new, ${totals.quiet} quiet` : 'Counts unavailable'}</p>

			{#if statusMessage && !data.error}
				<section class="paper-status" role="status" aria-labelledby="paper-status-title" data-status={statusMessage.code} data-testid="paper-status"><h2 id="paper-status-title">{statusMessage.headline}</h2><p>{statusMessage.body}</p>{#if statusMessage.action}<a href={statusMessage.action.href}>{statusMessage.action.label} <span aria-hidden="true">→</span></a>{/if}</section>
			{/if}
			{#if data.error}
				<section class="empty" aria-labelledby="load-error"><h3 id="load-error">The newsstand is unavailable.</h3><p role="alert">{data.error}</p><a class="btn" href="/home" data-sveltekit-reload>Try again</a></section>
			{:else if data.paper && data.latest && href}
				{#if view === 'covers'}
					<div class="hero">
						<div class="hero-left"><div class="shelf">
							<div class="cover">
							<a class="cover-read" {href} aria-label={`Read ${data.paper.name}, edition ${data.latest.number}`}>
								<span class={['stamp', { 'is-read': readStatus === 'read' }]}>{readLabel}</span><div class="c-top"><span>Independent by design</span><span>No. {data.latest.number}</span></div>
								<h3 class="c-name">{data.paper.name}</h3><div class="c-rule"></div>
								<div class="c-img" aria-hidden="true"><div class="cup">♨</div><span>THE DAILY TEA</span></div>
								<p class="c-head">A paper of your own.</p><p class="c-dek">A composed edition from the sources you chose. Ready when you are.</p>
								<div class="print-lines" aria-hidden="true"></div>
								<span class="cover-open">Open paper →</span>
							</a>
							<div class="c-foot"><span>{composed ?? 'Date unavailable'}</span><a href={`/papers/${encodeURIComponent(data.paper.id)}/settings`}>Settings</a></div>
							</div>
						</div><div class="rail"></div><p class="rail-label">Your paper · Your pace</p></div>
						<aside class="hero-side" aria-label="Edition details">
							<svg class="teacup" viewBox="0 0 120 100" width="90" height="75" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M22 40h60v25a30 22 0 0 1-60 0ZM82 44h10q20 14-9 23M12 90h90M40 28q-12-12 0-23M58 28q12-12 0-23"/></svg>
							<p class="kicker">On your shelf</p><p class={['reading-status', { 'is-read': readStatus === 'read' }]} role="status" title="Read means opened in this browser, not necessarily finished.">{readLabel}</p><h3>{data.paper.name}</h3>
							<dl><div><dt>Issue</dt><dd>No. {data.latest.number}</dd></div>{#if composed}<div><dt>Composed</dt><dd>{composed}</dd></div>{/if}{#if count !== undefined}<div><dt>Inside</dt><dd>{count} item{count === 1 ? '' : 's'}</dd></div>{/if}</dl>{#if lateNote}<p class="late-note" data-testid="late-note">{lateNote}</p>{/if}
							<a class="read-link" {href}>Settle in and read <span aria-hidden="true">→</span></a><p class="meta">No endless feed. This edition has an end.</p>
						</aside>
					</div>
				{:else}
					<div class="list"><a class="row" {href}><span class="sw" aria-hidden="true">{data.paper.name.slice(0, 1)}</span><span><h3>{data.paper.name}</h3><span class="r-tag">Edition No. {data.latest.number}{composed ? ` · ${composed}` : ''}</span>{#if count !== undefined}<span class="r-src">{count} item{count === 1 ? '' : 's'}</span>{/if}{#if lateNote}<span class="r-src late-note">{lateNote}</span>{/if}</span><span class={['chip', { 'is-read': readStatus === 'read' }]} title="Read means opened in this browser, not necessarily finished.">{readLabel}</span><span class="r-go">Read →</span></a><a class="paper-settings-link" href={`/papers/${encodeURIComponent(data.paper.id)}/settings`}>Settings</a></div>
				{/if}
			{:else}
				<section class="empty" aria-labelledby="empty-title"><svg viewBox="0 0 160 100" width="160" height="100" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M20 90V30h120v60M10 30 30 6h100l20 24ZM50 90V50h60v40M12 95h136M35 19h90"/><path d="M40 6v24M65 6v24M90 6v24M115 6v24"/></svg><h3 id="empty-title">Your newsstand is waiting.</h3>{#if data.paper}<p>No editions yet</p>{/if}<p>{data.paper ? 'Your first edition starts with the sources you choose. Add a source and compose your paper.' : 'Set up your paper to make this little corner of the world your own.'}</p><a class="btn" href="/sources">{data.paper ? 'Prepare your first edition' : 'Set up your paper'}</a>{#if data.paper}<br /><a class="paper-settings-link" href={`/papers/${encodeURIComponent(data.paper.id)}/settings`}>Settings</a>{/if}</section>
			{/if}
			<footer class="colophon"><b aria-hidden="true">❧</b><p>All the news you chose. And then, a little quiet.</p><a href="/sources">Tend to your sources</a></footer>
		</main>
	</div>
	</div>
</div>

<style>
	.newsstand { --home-paper: #f6f2ea; --home-sheet: #fbf9f4; --home-ink: #2a1a10; --home-soft: #5c4a3d; --home-muted: #786758; --home-line: #d9cdb9; position: relative; isolation: isolate; min-height: 100vh; color: var(--home-ink); font-family: 'Source Serif 4', Georgia, serif; background: radial-gradient(ellipse at 20% 0%, #fffaf0, transparent 60%), radial-gradient(ellipse at 100% 100%, #e9dfcc, transparent 55%), var(--home-paper); }
	.newsstand[data-weather='cloudy'], .newsstand[data-weather='rain'] { --home-paper: #eeebe4; }
	.newsstand[data-weather='heat'] { --home-paper: #f6e6c8; }
	.newsstand[data-weather='thunder'] { --home-paper: #e8e8e3; }
	.newsstand[data-weather='snow'], .newsstand[data-weather='blizzard'] { --home-paper: #f1f4f5; }
	.newsstand[data-weather='fog'] { --home-paper: #eeeee8; }
	.newsstand[data-weather='wind'] { --home-paper: #efede5; }
	.page { position: relative; z-index: 2; max-width: 1180px; margin: auto; padding: 8px 24px 80px; }
	:global(html:has(.delivery-scene.play)) { overflow: hidden; }
	h1, h3, p { margin: 0; }

	.editions-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 12px 0 18px; }
		.greeting { font: 600 clamp(24px, 4vw, 36px)/1.2 'Playfair Display', Georgia, serif; }
		.seg { flex-shrink: 0; }
	.seg { display: inline-flex; background: #ffffff88; border: 1px solid var(--home-line); border-radius: 10px; padding: 3px; }
	.seg button { cursor: pointer; border: 0; background: none; padding: 9px 14px; border-radius: 7px; font: 600 11px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .1em; }
	.seg button[aria-pressed='true'] { background: #3f2417; color: #f6f2ea; }
	.section-head { display: flex; align-items: center; gap: 14px; flex: 1; margin: 0; font: 600 11px system-ui, sans-serif; letter-spacing: .2em; text-transform: uppercase; color: var(--home-muted); }
	.section-head::after { content: ''; flex: 1; height: 1px; background: var(--home-line); }
	.hero { display: grid; grid-template-columns: minmax(300px, 1fr) minmax(260px, 1fr); gap: 70px; align-items: center; max-width: 900px; margin: auto; }
	.shelf { display: flex; justify-content: center; padding: 30px 16px 18px; }
	.cover { position: relative; width: 300px; max-width: 100%; aspect-ratio: 3/4.15; background: radial-gradient(#3f241709 1px, transparent 1px) 0 0/5px 5px, var(--home-sheet); border: 1px solid var(--home-line); border-radius: 3px; padding: 16px; display: flex; flex-direction: column; text-decoration: none; rotate: -1.2deg; box-shadow: 3px 3px 0 -.5px #f1ebdd, 3px 3px var(--home-line), 6px 6px 0 -.5px #ece4d2, 6px 6px var(--home-line), 0 20px 26px -12px #3f241780; transition: translate .3s, rotate .3s; }
	.cover:hover, .cover:focus-within { translate: 0 -10px; rotate: 0deg; }
	.cover-read { display: flex; flex: 1; flex-direction: column; color: inherit; text-decoration: none; }
	.cover-open { margin-top: auto; font: 600 9px system-ui, sans-serif; text-transform: uppercase; }
	.c-foot a { border: 0; padding: 4px 0; background: transparent; color: inherit; font: inherit; text-decoration: underline; cursor: pointer; }
	.stamp { position: absolute; top: -10px; right: 12px; rotate: 4deg; padding: 3px 7px; border: 1px solid #a4472d; color: #a4472d; background: var(--home-sheet); font: 700 9px system-ui, sans-serif; letter-spacing: .13em; text-transform: uppercase; }
	.c-top, .c-foot { display: flex; justify-content: space-between; gap: 8px; font: 600 8px system-ui, sans-serif; letter-spacing: .08em; text-transform: uppercase; color: var(--home-soft); }
	.c-name { font: 800 30px/1.05 'Playfair Display', Georgia, serif; text-align: center; margin: 12px 0 9px; overflow-wrap: anywhere; }
	.c-rule { border-top: 3px double var(--home-ink); border-bottom: 1px solid #a4472d; height: 6px; margin-bottom: 10px; }
	.c-img { min-height: 110px; position: relative; display: grid; place-content: center; text-align: center; border: 1px solid var(--home-line); background: radial-gradient(#a4472d66 1.4px, transparent 1.6px) 0 0/8px 8px, #eee1d4; color: #7f3925; margin-bottom: 12px; }
	.c-img .cup { font-size: 52px; line-height: 1; background: #eee1d4; }
	.c-img span { font: 700 8px system-ui, sans-serif; letter-spacing: .24em; background: #eee1d4; padding: 4px; }
	.c-head { font: 600 21px/1.2 'Playfair Display', Georgia, serif; margin-bottom: 6px; }
	.c-dek { font-size: 12px; line-height: 1.5; color: var(--home-soft); }
	.print-lines { margin: 12px 0; min-height: 20px; background: repeating-linear-gradient(transparent 0 4px, #5c4a3d22 4px 5px); }
	.c-foot { margin-top: auto; border-top: 1px solid var(--home-line); padding-top: 10px; font-size: 9px; }
	.rail { height: 15px; border-radius: 3px; background: linear-gradient(#7a5039, #3f2417 70%); box-shadow: 0 12px 16px -6px #2a1a1070; }
	.rail-label { text-align: center; margin-top: 15px; font: 10px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .25em; color: var(--home-muted); }
	.hero-side { padding: 20px 0; }
	.teacup { color: #a9825a; margin-bottom: 18px; }
	.kicker { font: 600 10px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .2em; color: var(--home-muted); }
	.hero-side h3 { font: 600 32px/1.2 'Playfair Display', Georgia, serif; margin: 8px 0 20px; overflow-wrap: anywhere; }
	dl { margin: 0 0 24px; }
	dl div { display: flex; justify-content: space-between; gap: 16px; border-bottom: 1px solid var(--home-line); padding: 10px 0; }
	dt { font-style: italic; color: var(--home-soft); } dd { margin: 0; }
	/* The shelf's one quiet door into settings: a ruled link, not a button kit. */
	.paper-settings-link {
		align-self: start;
		margin-top: 0.75rem;
		padding: 0.35rem 0;
		border: 0;
		border-bottom: 1px solid var(--home-line);
		background: none;
		color: var(--home-soft);
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 14px;
		font-style: italic;
		cursor: pointer;
	}
	.paper-settings-link:hover {
		color: var(--home-ink);
		border-bottom-color: var(--home-ink);
	}
	.paper-settings-link:focus-visible {
		outline: 2px solid var(--home-ink);
		outline-offset: 3px;
	}

	.read-link { font: 600 12px system-ui, sans-serif; letter-spacing: .06em; text-underline-offset: 5px; }
	.meta { font-size: 13px; font-style: italic; color: var(--home-muted); margin-top: 18px; }
	.list { max-width: 880px; margin: 30px auto; }
	.row { display: grid; grid-template-columns: 54px 1fr auto auto; align-items: center; gap: 18px; padding: 16px; border: 1px solid var(--home-line); border-left: 5px solid #a4472d; background: #fbf9f4cc; text-decoration: none; }
	.row:hover { background: var(--home-sheet); }
	.sw { display: grid; place-items: center; width: 54px; height: 64px; border: 1px solid var(--home-line); box-shadow: 2px 2px var(--home-line); font: 800 28px 'Playfair Display', Georgia, serif; color: #a4472d; }
	.row h3 { font: 600 23px 'Playfair Display', Georgia, serif; overflow-wrap: anywhere; }
	.r-tag { display: block; font-style: italic; font-size: 14px; color: var(--home-soft); }
	.r-src { display: block; font: 11px system-ui, sans-serif; margin-top: 6px; color: var(--home-muted); }
	.chip, .r-go { font: 600 10px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .1em; }
	.chip { border: 1px solid #a4472d; color: #8a3926; padding: 6px 9px; border-radius: 99px; white-space: nowrap; }
	.reading-status { display: inline-block; margin-top: 9px; font: 600 10px system-ui, sans-serif; letter-spacing: .1em; text-transform: uppercase; color: #8a3926; }
	.stamp.is-read, .chip.is-read { color: #47664e; border-color: #7f9683; }
	.reading-status.is-read { color: #47664e; }
	.paper-status { max-width: 900px; margin: 18px auto 6px; border: 1px solid #a4472d; border-left-width: 5px; background: #fbf9f4e6; padding: 16px 20px; }
	.paper-status h2 { margin: 0; font: 600 22px/1.25 'Playfair Display', Georgia, serif; }
	.paper-status p { margin-top: 6px; font-size: 15px; line-height: 1.5; color: var(--home-soft); }
	.paper-status a { display: inline-block; margin-top: 10px; font: 600 12px system-ui, sans-serif; letter-spacing: .06em; text-underline-offset: 5px; color: inherit; }
	.late-note { margin: -12px 0 20px; font-size: 13px; font-style: italic; color: #8a3926; }
	.r-src.late-note { margin: 4px 0 0; }
	.empty { max-width: 580px; margin: 30px auto; border: 2px dashed #a9825a; padding: 36px 24px; text-align: center; background: #fbf9f499; }
	.empty svg { margin: 0 auto 20px; color: #a9825a; }
	.empty h3 { font: 600 30px 'Playfair Display', Georgia, serif; }
	.empty p { font-size: 17px; font-style: italic; color: var(--home-soft); line-height: 1.5; margin: 12px 0 24px; }
	.btn { display: inline-block; background: #3f2417; color: #f6f2ea; border-radius: 5px; padding: 14px 20px; font: 600 11px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .13em; text-decoration: none; }
	.colophon { text-align: center; margin: 45px auto 0; color: var(--home-muted); font-style: italic; font-size: 15px; }
	.colophon b { display: block; font-size: 30px; color: #a9825a; margin-bottom: 8px; }
	.colophon a { display: inline-block; margin-top: 10px; text-underline-offset: 3px; font-size: 12px; }
	.newsstand :global(:focus-visible) { outline: 2px solid #7f3925; outline-offset: 4px; }
	@media (max-width: 720px) { .page { padding: 8px 16px 60px; } .hero { grid-template-columns: 1fr; gap: 8px; max-width: 400px; } .hero-side { text-align: center; } .teacup { margin: 0 auto 16px; } .hero-side h3 { font-size: 26px; } .row { grid-template-columns: 44px 1fr auto; gap: 12px; padding: 12px; } .sw { width: 44px; height: 56px; } .chip { padding: 5px 7px; font-size: 9px; } .r-go { display: none; } }
	@media (prefers-reduced-motion: reduce) { .cover { transition: none; } .cover:hover { translate: none; rotate: -1.2deg; } }
</style>
