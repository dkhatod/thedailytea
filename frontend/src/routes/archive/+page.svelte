<script lang="ts">
	import '@fontsource/playfair-display/600.css';
	import '@fontsource/playfair-display/800.css';
	import { coverSize } from './coverSize';
	import { readerPath } from '../../lib/paper/routes';
	import type { ArchivePageData } from './+page.server';
	let { data }: { data: ArchivePageData } = $props();
	function archivePath(view: string, cursor: string | null = null) {
		const query = new URLSearchParams({ view });
		if (cursor !== null) query.set('cursor', cursor);
		return `/archive?${query}`;
	}
	function date(value?: string) {
		if (!value || !Number.isFinite(Date.parse(value))) return 'Date unavailable';
		return new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
	}
</script>

<svelte:head><title>Archive · The Daily Tea</title><meta name="description" content="Your past editions. A finite shelf, ready to revisit." /></svelte:head>

<div class="archive">
	<div class="page">
		<header class="masthead">
			<h1>The Daily Tea</h1><div class="thick"></div>
			<p class="dateline">Your papers · Kept for another day</p>
			<nav aria-label="Primary"><a href="/home">Home</a><a href="/archive" aria-current="page">Archive</a><a href="/profile">Profile</a><a href="/sources">Sources</a></nav>
		</header>
		<main>
			<div class="hello"><div><h2>Archive</h2><p>{data.paper?.name ?? 'Your paper'} · Past editions, at your own pace.</p></div>
				<nav class="seg" aria-label="Archive view"><a href={archivePath('dashboard', data.cursor)} aria-current={data.view === 'dashboard' ? 'page' : undefined}>Dashboard</a><a href={archivePath('list', data.cursor)} aria-current={data.view === 'list' ? 'page' : undefined}>List</a></nav>
			</div>
			<h2 class="section-head">{data.cursor !== null ? 'Earlier editions' : 'Newest editions'}</h2>
			{#if data.error}
				<section class="empty" aria-labelledby="archive-error"><h3 id="archive-error">The archive is unavailable.</h3><p role="alert">{data.error}</p><a href={archivePath(data.view, data.cursor)} data-sveltekit-reload>Try again</a></section>
			{:else if data.editions.length && data.paper}
				{#if data.view === 'dashboard'}
					<div class="rack">
						<div class="shelf" aria-label="Edition shelf">
							{#each data.editions as edition (edition.id)}
								{@const size = coverSize(edition.item_count)}
								<a class="cover" style:--cover-width={`${size.width}px`} style:--cover-height={`${size.height}px`} href={readerPath(data.paper.id, edition.number)} aria-label={`Read ${data.paper.name}, edition ${edition.number}`}>
								<div class="c-top"><span>Independent by design</span><span>No. {edition.number}</span></div>
								<h3 class="c-name">{data.paper.name}</h3><div class="c-rule"></div>
								<div class="c-img" aria-hidden="true"><span class="cup">♨</span><span>THE DAILY TEA</span></div>
								<p class="c-head">A paper of your own.</p><p class="c-dek">A composed edition from the sources you chose.</p><div class="print-lines" aria-hidden="true"></div>
								<div class="c-foot"><span>{date(edition.composed_at)}</span><span>{edition.item_count === undefined ? 'Read edition' : `${edition.item_count} item${edition.item_count === 1 ? '' : 's'}`}</span></div>
							</a>
							{/each}
						</div>
						<div class="rail" aria-hidden="true"></div>
					</div>
				{:else}
					<ol class="list" aria-label="Editions">
						{#each data.editions as edition (edition.id)}
							<li><a class="row" href={readerPath(data.paper.id, edition.number)}><span class="sw" aria-hidden="true">{data.paper.name.slice(0, 1)}</span><span><h3>{data.paper.name} · No. {edition.number}</h3><span class="r-tag">{date(edition.composed_at)}{edition.item_count === undefined ? '' : ` · ${edition.item_count} item${edition.item_count === 1 ? '' : 's'}`}</span></span><span class="r-go">Read →</span></a></li>
						{/each}
					</ol>
				{/if}
			{:else}
				<section class="empty" aria-labelledby="archive-empty"><h3 id="archive-empty">{data.cursor !== null ? 'No older editions on this shelf.' : 'Your archive is waiting.'}</h3><p>{data.cursor !== null ? 'Return to the newest editions to keep reading.' : 'Once you compose your first edition, you can revisit it here.'}</p>{#if data.cursor === null}<a href="/sources">Prepare your first edition</a>{/if}</section>
			{/if}
			<nav class="pagination" aria-label="Archive pages">
				{#if data.cursor !== null}<a href={archivePath(data.view)}>← Newest</a>{/if}
				{#if !data.error && data.nextCursor !== null}<a href={archivePath(data.view, data.nextCursor)}>Older →</a>{/if}
			</nav>
			<footer class="colophon">Your paper. Your pace. Each edition has an end.</footer>
		</main>
	</div>
</div>

<style>
	.archive { --ink: #3f2417; --sheet: #faf7f0; --line: #cbbda7; min-height: 100vh; background: #f2e7cf; color: var(--ink); font-family: Georgia, serif; }
	.page { max-width: 1120px; margin: auto; padding: 36px 32px 70px; }
	h1, h2, h3, p { margin: 0; }
	.masthead { text-align: center; }
	.masthead h1 { font: 800 clamp(40px, 7vw, 76px)/1 'Playfair Display', Georgia, serif; }
	.thick { height: 5px; background: var(--ink); margin: 14px 0 8px; border-radius: 2px; }
	.dateline { padding: 4px 0 10px; border-bottom: 1px solid var(--line); font: 600 10px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .13em; }
	nav { display: flex; flex-wrap: wrap; gap: 24px; }
	.masthead nav { justify-content: center; padding: 14px 0; border-bottom: 1px solid var(--line); }
	nav a { font: 600 11px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .12em; text-decoration: none; padding: 4px 0; border-bottom: 2px solid transparent; }
	nav a:hover, nav a[aria-current] { border-color: var(--ink); }
	.hello { display: flex; justify-content: space-between; align-items: end; flex-wrap: wrap; gap: 20px; margin: 28px 0 20px; }
	.hello h2 { font: 600 38px 'Playfair Display', Georgia, serif; margin-bottom: 6px; }
	.hello p { font-style: italic; line-height: 1.5; }
	.seg { gap: 4px; background: #ffffff88; border: 1px solid var(--line); border-radius: 10px; padding: 3px; }
	.seg a { padding: 9px 14px; border: 0; border-radius: 7px; }
	.seg a[aria-current] { background: var(--ink); color: var(--sheet); }
	.section-head { display: flex; align-items: center; gap: 14px; margin: 22px 0 18px; font: 600 11px system-ui, sans-serif; letter-spacing: .2em; text-transform: uppercase; }
	.section-head::after { content: ''; flex: 1; height: 1px; background: var(--line); }
	.rack { min-width: 0; }
			.shelf { display: flex; flex-wrap: nowrap; gap: 28px; align-items: flex-end; justify-content: safe center; padding: 32px 16px 18px; overflow-x: auto; overflow-y: hidden; }
	.cover:nth-child(4n+2) { rotate: .9deg; }
			.cover:nth-child(4n+3) { rotate: -.5deg; }
			.cover:nth-child(4n+4) { rotate: 1.2deg; }
	.cover { width: var(--cover-width); min-height: var(--cover-height); flex: none; transform-origin: 50% 100%; box-sizing: border-box; background: radial-gradient(#3f241709 1px, transparent 1px) 0 0/5px 5px, var(--sheet); border: 1px solid var(--line); border-radius: 3px; padding: 16px; display: flex; flex-direction: column; text-decoration: none; rotate: -1.2deg; box-shadow: 3px 3px 0 -.5px #f1ebdd, 3px 3px var(--line), 6px 6px 0 -.5px #ece4d2, 6px 6px var(--line), 0 20px 26px -12px #3f241780; }
	.cover:hover { translate: 0 -4px; }
	.c-top, .c-foot { display: flex; justify-content: space-between; gap: 8px; font: 600 8px system-ui, sans-serif; text-transform: uppercase; }
	.c-name { font: 800 26px/1.05 'Playfair Display', Georgia, serif; text-align: center; margin: 12px 0 9px; overflow-wrap: anywhere; }
	.c-rule { border-top: 3px double var(--ink); border-bottom: 1px solid #a4472d; height: 6px; margin-bottom: 10px; }
	.c-img { min-height: 76px; display: grid; place-content: center; text-align: center; border: 1px solid var(--line); background: radial-gradient(#a4472d66 1.4px, transparent 1.6px) 0 0/8px 8px, #eee1d4; color: #7f3925; margin-bottom: 12px; }
	.c-img span { font: 700 8px system-ui, sans-serif; letter-spacing: .24em; background: #eee1d4; padding: 4px; }
	.c-img .cup { font-size: 42px; line-height: 1; }
	.c-head { font: 600 20px 'Playfair Display', Georgia, serif; margin-bottom: 6px; }
	.c-dek { font-size: 12px; line-height: 1.5; }
	.print-lines { margin: 12px 0; min-height: 20px; background: repeating-linear-gradient(transparent 0 4px, #5c4a3d22 4px 5px); }
	.c-foot { margin-top: auto; border-top: 1px solid var(--line); padding-top: 10px; }
	.rail { position: relative; height: 15px; margin-top: -12px; border-radius: 3px; background: linear-gradient(#7a5039, #3f2417 70%); box-shadow: 0 12px 16px -6px #2a1a1070; }
	.list { list-style: none; padding: 0; }
	.row { display: grid; grid-template-columns: 52px 1fr auto; gap: 20px; align-items: center; padding: 18px; margin-bottom: 12px; border: 1px solid var(--line); background: var(--sheet); text-decoration: none; }
	.row h3 { font: 600 22px 'Playfair Display', Georgia, serif; overflow-wrap: anywhere; }
	.sw { display: grid; place-content: center; height: 64px; background: #eee1d4; font-size: 30px; }
	.r-tag { display: block; margin-top: 6px; font-size: 14px; }
	.r-go { font: 600 11px system-ui, sans-serif; white-space: nowrap; }
	.empty { max-width: 580px; margin: 30px auto; border: 2px dashed #a9825a; padding: 36px 24px; text-align: center; background: #fbf9f499; }
	.empty h3 { font: 600 28px 'Playfair Display', Georgia, serif; }
	.empty p { margin: 16px 0; line-height: 1.6; }
	.pagination { justify-content: space-between; margin: 32px 0; }
	.colophon { text-align: center; border-top: 1px solid var(--line); padding-top: 24px; font-size: 13px; font-style: italic; }
	.archive :global(:focus-visible) { outline: 2px solid #7f3925; outline-offset: 4px; }
	@media (max-width: 600px) { .page { padding: 22px 16px 50px; } .row { grid-template-columns: 1fr auto; gap: 12px; } .sw { display: none; } }
</style>
