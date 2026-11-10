<script lang="ts">
	import { page as currentPage } from '$app/state';

	/**
	 * Where a pointer's target lives, when the surface can address a page.
	 *
	 * The workbench addresses a sheet with `?sheet=`; a production edition has no
	 * such route, so the pointer prints as text there rather than as a dead link.
	 */
	function pointerHref(target: string | undefined): string | null {
		if (!target) return null;
		const url = currentPage.url;
		if (!url.searchParams.has('experiment')) return null;
		const params = new URLSearchParams(url.searchParams.toString());
		params.set('sheet', target);
		return `${url.pathname}?${params.toString()}`;
	}

	/**
	 * One frozen page, drawn where the composer put it (docs/reader-rebuild-design.md (Layout and opening),
	 * §10). Every number comes from the edition; this component measures one thing,
	 * and only one: whether its own index row holds the lead token it was asked to
	 * draw (`leadFits`).
	 */
	import type { Snippet } from 'svelte';
	import type { Edition, EditionItem, Placement } from '../layout/types';
	import {
		briefOf,
		gridStyle,
		headlineOf,
		isCut,
		pageContract,
		partBlocks,
		printedBlocks,
		showsTitle,
		jumpLine,
		textColumnsFor,
		typePx,
		plateAndCuts,
		plateAspectFor,
		runBlocks,
		panelGroups,
		roleOf,
		ROLES,
		quietNotes,
		sectionLabels,
		blockLabels,
		type DrawnPage
	} from '../layout/page';
	import Agenda from '../looks/Agenda.svelte';
	import Contents from '../looks/Contents.svelte';
	import Line from '../looks/Line.svelte';
	import Row from '../looks/Row.svelte';
	import Tile from '../looks/Tile.svelte';
	import { isEntryLook, lookFor } from '../looks';
	import Media from '../renderers/Media.svelte';
	import { rendererFor } from '../renderers';
	import Blocks from '../renderers/Blocks.svelte';
	import Masthead from '../layout/Masthead.svelte';
	import { formatLongDate } from '../layout/format';

	interface Props {
		page: DrawnPage;
		edition: Edition;
		/** The frozen page box, already resolved by the reader. */
		width: number;
		height: number;
		columns: number;
		gutter: number;
		rows: number;
		rowPx: number;
		/** Where this sheet sits in the reader's coordinate space. */
		x: number;
		y: number;
		/**
		 * Extra grid items drawn over the page, in the sheet's own rows and
		 * columns. The settings preview puts one target per block here
		 * (TASK-DK0104); the reader passes nothing.
		 */
		overlay?: Snippet;
		/** True for a sheet hidden altogether, so no sliver of the next row peeks in. */
		off?: boolean;
		/** Keep this sheet laid out and paint-ready while reading nearby. */
		ready?: boolean;
		/** The section's own name, for the label a shelf-scale sheet shows. */
		sectionTitle?: string;
		/**
		 * Show the label. The mockup prints one on every sheet at every zoom
		 * (`docs/mockups/reader/reader-lab.html`, five `.sheet-label`s), because it is
		 * how a reader knows which section they are in once a headline is too
		 * small to read and the toolbar only says "A1–A2".
		 */
		labelVisible?: boolean;
		/** Keep gallery labels readable without invalidating the page's inherited styles. */
		labelScale?: number;
		/** The reader's continuation-jump handler. */
		onFollow?: (page: string) => void;
		/** A brief arrival mark after a continuation jump. */
		highlight?: boolean;
		galleryCurrent?: boolean;
	}

	let {
		page,
		edition,
		width,
		height,
		columns,
		gutter,
		rows,
		rowPx,
		x,
		y,
		off = false,
		ready = false,
		sectionTitle = '',
		labelVisible = false,
		overlay,
		labelScale = 1,
		onFollow,
		highlight = false,
		galleryCurrent = false
	}: Props = $props();

	const letter = $derived(page.key.replace(/\d+$/, ''));
	/** Rows above the first block that the composer reserved for the band. */
	const headRows = $derived(page.sectionBandRows ?? 0);
	// The nameplate describes the edition, so it counts every placed story and
	// every source in the paper, not just the items on this sheet.
	// A teaser and the full story it points at are one story, printed twice.
	const stories = $derived(
		new Set(
			edition.items.filter((item) => showsTitle(item)).map((item) => item.url ?? item.title)
		).size
	);
	// The page contract the composer froze (docs/page-contract.md): the band,
	// the department label, the panel furniture and every reading size.
	const contract = $derived(pageContract(edition));
	/** The quiet sections' lines that print on this sheet, in row order. */
	const notes = $derived(quietNotes(page, edition));
	const labelPx = $derived(typePx(edition, 'label'));
	const microPx = $derived(typePx(edition, 'micro'));
	const sources = $derived(new Set(edition.items.map((item) => item.source).filter(Boolean)).size);

	/**
	 * The stacked looks draw a whole block as one continuous flow, not one cell
	 * per entry: the composer charges a block's entries by summing their pixels
	 * and rounding once, so an entry may own half a row while drawing more than
	 * that. Placing each entry in its own cell would overlap them
	 * (TASK-DK0093 calibration).
	 */
	interface Stack {
		key: string;
		look: 'line' | 'row' | 'agenda' | 'contents';
		entries: { item: EditionItem; placement: Placement }[];
		style: string;
	}

	const stacks = $derived.by(() => {
		const seen = new Set<string>();
		const groups: Stack[] = [];
		for (const entry of page.items) {
			const look = lookFor(entry.item.display);
			if (!isEntryLook(look) || look === 'tile') continue;
			const blockKey = entry.placement.blockKey ?? '';
			const groupKey = `${entry.placement.page ?? ''}:${blockKey}`;
			if (seen.has(groupKey)) continue;
			seen.add(groupKey);
			const entries = page.items.filter(
				(other) =>
					(other.placement.blockKey ?? '') === blockKey &&
					(other.placement.page ?? '') === (entry.placement.page ?? '')
			);
			const first = entries[0].placement;
			const rows = entries.reduce((total, one) => total + one.placement.rowSpan, 0);
			groups.push({
				key: groupKey,
				look: look as Stack['look'],
				entries,
				style: `grid-row: ${first.row + 1} / span ${rows}; grid-column: ${first.col + 1} / span ${first.colSpan}`
			});
		}
		return groups;
	});

	/** Entries drawn inside a stack must not be drawn again as their own cell. */
	const inStack = $derived(
		new Set(stacks.flatMap((stack) => stack.entries.map((one) => `${one.item.sectionKey}:${one.item.position}`)))
	);

	/**
	 * Whether the index line still shows the lead token.
	 *
	 * The row is one row the composer charged (`INSIDE_ROWS`). The token is the
	 * only part of the line the composer did not know about, so it is the part
	 * that yields: when the section list plus the token wraps to a second line,
	 * the token is dropped and the line prints exactly what it printed before
	 * T5c. Clipping the row instead would hide a section entry the reader
	 * navigates by (production-t5d, fourth defect).
	 *
	 * Measured after the line is drawn, because only the browser knows how wide
	 * these names are in this face. The reader draws without JavaScript too, so
	 * the token is rendered first and withdrawn only when it does not fit.
	 */
	let insideLine = $state<HTMLParagraphElement | null>(null);
	let leadFits = $state(true);

	$effect(() => {
		const line = insideLine;
		if (!line) return;
		leadFits = line.scrollHeight <= line.clientHeight;
	});
</script>

<article
	class="sheet placed-sheet absolute overflow-hidden bg-(--paper) text-(--ink)"
	class:is-off={off}
	class:is-ready={ready}
	class:is-target={highlight}
	class:is-gallery-current={galleryCurrent}
	style="left: {x}px; top: {y}px; width: {width}px; height: {height}px;"
	data-page={page.key}
	id="page-{page.key}"
>
	<!-- The mockup's sheet label: how a reader names a sheet at contact-sheet
	     scale, where the headline is no longer readable. -->
	<span class="sheet-label" class:is-shown={labelVisible} style:transform="scale({labelScale})">{letter}{sectionTitle ? ` · ${sectionTitle}` : ''}</span>
	<!-- A rule at the foot, in the bottom margin. It gives the sheet an edge, so
	     a page whose type ends a few rows short reads as a newspaper page rather
	     than as a gap (docs/paper-page-design.md). -->
	<div class="foot-rule" aria-hidden="true">
		<span>The Daily Tea · No. {edition.number}</span>
		<span>{page.key}{edition.pageCount ? ` of ${edition.pageCount}` : ''}</span>
	</div>
	<!-- The running head lives in the page's top margin, not in a grid row: a
	     row is a row the composer may already have placed text on, and the two
	     printed through each other. -->
	{#if page.mastheadRows === 0}
		<p
			class="running-head font-label justify-between border-b border-(--rule-strong) text-[10px] tracking-[0.22em] uppercase"
		>
			<span>{page.key}</span>
			<span>The Daily Tea · {formatLongDate(edition.localDate)}</span>
			<span>No. {edition.number}</span>
		</p>
	{/if}
	<!-- The composer's rows are the paper's rows, so the nameplate is a grid item
	     spanning the rows it reserved. No arithmetic, no duplicated constants. -->
	<div
		class="grid h-full w-full px-(--page-margin-x) py-(--page-margin-y)"
		style="grid-template-columns: repeat({columns}, minmax(0, 1fr)); grid-template-rows: repeat({rows}, {rowPx}px); column-gap: {gutter}px;"
	>
		{#if page.mastheadRows > 0}
			<div style="grid-row: 1 / span {page.mastheadRows}; grid-column: 1 / -1;">
				<Masthead
					paperName={edition.paperName}
					number={edition.number}
					localDate={edition.localDate}
					label={page.key}
					stories={stories}
					sources={sources}
				/>
			</div>
		{/if}
		{#if page.insideRows && page.inside?.length}
			<!-- The index line: where each section begins, drawn in the row the
			     composer charged for it. A reader navigates by letter, and the
			     letter is derived from the placement rows, so this line cannot
			     disagree with the page it names (ADR-0047). -->
			<p
				bind:this={insideLine}
				data-inside-line={page.key}
				class="inside-line font-label flex flex-wrap items-baseline gap-x-3 gap-y-0 overflow-hidden border-y border-(--rule) py-0.5 tracking-[0.14em] uppercase"
				style="grid-row: {page.mastheadRows + 1} / span {page.insideRows}; grid-column: 1 / -1; font-size: {microPx}px;"
			>
				<span class="tracking-[0.28em] font-bold">Inside</span>
				{#if page.lead && leadFits}
					<!-- What leads, and how far it runs, in the same row and voice as the
					     index. Not the headline: that is the display type under this line,
					     and a title long enough to name it wraps the row (production-t5c).
					     Withdrawn when the row would wrap, so no section entry is lost. -->
					<span class="text-(--muted)" data-lead-token>
						<span class="tracking-[0.28em] font-bold text-(--ink)">Lead</span>
						<span class="font-bold text-(--ink)">
							{page.lead.from}{page.lead.to === page.lead.from ? '' : `–${page.lead.to}`}
						</span>
					</span>
				{/if}
				{#each page.inside as entry, index (entry.letter + entry.title)}
					<span class="text-(--muted)" data-inside-entry>
						{index > 0 || (page.lead && leadFits) ? '· ' : ''}{entry.title}
						<span class="font-bold text-(--ink)">{entry.letter}</span>
					</span>
				{/each}
			</p>
		{/if}
		{#if page.sectionStart && headRows > 0}
			<!-- The band the composer reserved follows the nameplate on A1. It is
			     label type and a rule, not a display letter: a 64px glyph is four
			     rows of the page spent on one character (docs/page-contract.md §7). -->
			<div
				class="section-band flex items-baseline gap-2"
				style="grid-row: {page.mastheadRows + (page.insideRows ?? 0) + 1} / span {headRows}; grid-column: 1 / -1; font-size: {labelPx}px;"
			>
				<span class="section-band-letter font-label font-bold">{letter}</span>
				<span class="tracking-[0.28em] uppercase">{sectionTitle || page.sectionKey}</span>
				<span class="h-0 flex-1 self-center border-t border-(--rule-strong)"></span>
			</div>
		{/if}

		{#each panelGroups(page, contract) as group (group.blockKey)}
			<!-- One panel is one unit: a header with its count, its picture tiles,
			     and a footer. The composer reserved these rows (ADR-0017). -->
			<div
				class="panel-head flex items-baseline gap-2 border-b-2 border-(--rule-strong) pb-1"
				style="grid-row: {group.headerRow + 1} / span {contract.panelHeaderRows}; grid-column: {group.col + 1} / span {group.colSpan}; font-size: {microPx}px;"
			>
				<span class="font-label tracking-[0.28em] uppercase">{group.label}</span>
				<span class="font-label ml-auto tracking-[0.16em] text-(--muted) uppercase">
					{group.items.length} items
				</span>
			</div>
			<div
				class="panel-foot font-label self-end border-t border-(--rule) pt-1 tracking-[0.14em] text-(--muted) uppercase"
				style="grid-row: {group.footerRow + 1}; grid-column: {group.col + 1} / span {group.colSpan}; font-size: {microPx}px;"
			>
				Frozen in this edition
			</div>
		{/each}

		{#each notes as note (note.key)}
			<!-- A section that printed nothing still says so, in the one row the
			     composer charged it (ADR-0047). The row comes from the edition, so
			     the sheet measures nothing and a past paper reads the same. -->
			<div
				class="quiet-note"
				style="grid-row: {note.row + 1}; grid-column: 1 / -1; font-size: {microPx}px;"
				data-testid="quiet-note"
			>
				<span class="quiet-note-title font-label">{note.title}</span>
				<span class="quiet-note-text">{note.text}</span>
			</div>
		{/each}

		{#each sectionLabels(page, edition.layout, contract) as label (label.title)}
			<!-- A section that starts below another one on this sheet names itself,
			     in the rows the composer reserved above its first block. -->
			<div
				class="section-label font-label"
				style="grid-row: {label.row + 1} / span {contract.sharedLabelRows}; grid-column: {label.col + 1} / span {label.colSpan}; font-size: {microPx}px;"
			>
				{label.title}
			</div>
		{/each}

		{#each blockLabels(page, contract) as label (label.row + ':' + label.col)}
			<!-- A brief block opens with its name, in the two rows the composer
			     charged above its first entry, in the block's own columns
			     (docs/page-contract.md §7). Older editions charged none. -->
			<div
				class="block-label font-label"
				style="grid-row: {label.row + 1} / span {contract.sharedLabelRows}; grid-column: {label.col + 1} / span {label.colSpan}; font-size: {microPx}px;"
			>
				{label.title}
			</div>
		{/each}

		{#each stacks as stack (stack.key)}
			<!-- One stacked block: its entries flow, in the rows the block owns. -->
			<div
				style={stack.style}
				data-block={stack.key}
				data-look={stack.look}
				data-stacked="true"
				class="stacked-look"
			>
				{#each stack.entries as { item } (item.sectionKey + ':' + item.position)}
					{#if stack.look === 'line'}
						<Line {item} />
					{:else if stack.look === 'contents'}
						<Contents {item} />
					{:else if stack.look === 'row'}
						<Row {item} span={stack.entries[0].placement.colSpan} />
					{:else}
						<Agenda {item} timezone={edition.timezone} />
					{/if}
				{/each}
			</div>
		{/each}

		{#each page.items as { item, placement } (`${item.sectionKey}:${item.position}`)}
			{@const part = placement.part ?? 1}
			{@const jump = jumpLine(item)}
			{@const role = roleOf(edition, item)}
			{@const look = lookFor(item.display)}
			{@const stacked = inStack.has(`${item.sectionKey}:${item.position}`)}
			{@const aspect: [number, number] = item.display?.aspect ?? [1, 1]}
			<div
				style={gridStyle(placement)}
				data-item={`${item.sectionKey}:${item.position}`}
				data-role={placement.role ?? 'main'}
				data-look={stacked ? '' : (look ?? '')}
				class:rail={role === 'rail' || role === 'brief'}
				class:compact-brief={item.display?.brief?.compact === true}
			>
				{#if stacked}
					<!-- Drawn once, inside its block's stack above. -->
				{:else if item.sketch}
					<!-- A sketch sample, not a story (ADR-0047 §4). Its rows are the
					     composer's, measured on real text of the same length; only the
					     words are missing, because they were borrowed to measure and
					     were never stored or printed. Placeholder rules stand in for
					     the body, so the shape stays honest without invented prose. -->
					<div class="sketch-item">
						{#if showsTitle(item)}
							<h3
								class="story-headline font-headline font-bold"
								style="font-size: {ROLES[role]?.titlePx ?? 17}px; line-height: 1.14;"
							>
								{headlineOf(item) ?? 'Sample story'}
							</h3>
						{/if}
						<div
							class="sketch-body"
							data-testid="sketch-lines"
							style="--sketch-line: 0.4em;"
							aria-hidden="true"
						>
							{#each Array(role === 'brief' || role === 'rail' ? 3 : 7) as _, line (line)}
								<span
									class="sketch-line"
									style="width: {line === 2 || line === 6 ? 44 : 92 + ((line * 7) % 8)}%;"
								></span>
							{/each}
						</div>
					</div>
				{:else if look === 'tile'}
					<!-- The tile look: the picture in the block's one aspect, under
					     it a caption of the two lines the composer charged. -->
					<Tile {item} {aspect} />
				{:else if placement.role === 'tile'}
					<!-- A panel tile is a picture and its duration, nothing else:
					     the title belongs to the item view. -->
					<div class="relative h-full w-full">
						<Media image={item.image ?? { url: undefined, alt: item.title ?? '' }} ratio="h-full" />
						{#if item.durationMinutes}
							<span
								class="font-label absolute right-1 bottom-1 bg-(--ink) px-1 tracking-[0.08em] text-(--paper)"
								style="font-size: {microPx}px;"
							>
								{item.durationMinutes}:00
							</span>
						{/if}
					</div>
				{:else if part > 1 || placement.blockStart !== null}
					<!-- A placement that names its own text prints only that range
					     (ADR-0013 §11). Drawing the whole body would print the story twice. -->
					{@const type = ROLES[role]}
					{#if role === 'lead' && sectionTitle && showsTitle(item)}
						<!-- The kicker names the department above the paper's opening
						     story, once: the composer charges it to the first part only,
						     so a continuation that printed it would draw an unmeasured row. -->
						<p
							class="font-label mt-1 tracking-[0.26em] text-(--accent) uppercase"
							style="font-size: {microPx}px;"
						>
							{sectionTitle}
						</p>
					{/if}
					{#if showsTitle(item)}
						<!-- svelte-ignore a11y_no_noninteractive_tabindex (a headline is the keyboard handle for its article) -->
						<h3
							class="story-headline font-headline mt-1 font-bold"
							style="font-size: {type.titlePx}px; line-height: {item.display?.brief?.compact ? '16px' : type.titleLeading};"
							tabindex="0"
						>
							{headlineOf(item) ?? 'Untitled'}
						</h3>
					{/if}
					{#if showsTitle(item) && role !== 'brief' && role !== 'rail' && item.summary}
						<p class="story-deck font-body mt-2 text-[17px] leading-[1.34] text-(--ink-soft) italic">
							{item.summary}
						</p>
					{/if}
					{#if showsTitle(item) && role !== 'brief' && role !== 'rail' && item.byline}
						<p
							class="story-byline font-label mt-2 border-t border-(--rule-faint) pt-1.5 tracking-[0.14em] text-(--muted) uppercase"
							style="font-size: {microPx}px;"
						>
							{item.byline}
						</p>
					{/if}
					{@const columns = textColumnsFor(edition, placement.colSpan)}
					{@const brief = briefOf(item)}
					{@const split = brief
						? { plate: null, rest: printedBlocks(item, []) }
						: plateAndCuts(partBlocks(item), columns, part === 1)}
					{@const plateAspect = plateAspectFor(edition)}
					{@const partBody = brief ? split.rest : partBlocks(item)}
					<!-- A contract edition prints the item's own picture as the
					     plate on part 1. A pre-contract edition keeps the old
					     lifted cut. Body pictures print in their column.
					     The body's copy of a picture is skipped only when that
					     picture is the one drawn above it: skipping on the item's
					     cover alone lost four pictures per edition, because a cover
					     the contract refuses to promote (`plate === false`) is
					     charged in the flow and never drawn as a plate. -->
					{@const plate = plateAspect
						? (part === 1 &&
								columns > 1 &&
								item.image?.url &&
								item.display?.plate !== false
								? item.image
								: null)
						: split.plate}
					{@const rest = plateAspect ? partBody : split.rest}
					<!-- The body's copy of the plate is skipped on *every* part, because the
					     plate prints once on part 1. A cover the contract refuses to promote
					     (`display.plate === false`) is not drawn as a plate at all, so its
					     body copy must print where the story put it: skipping on the item's
					     cover alone lost four pictures per edition. -->
					{@const skipCover = plateAspect
						? item.display?.plate === false
							? undefined
							: item.image?.url
						: plate?.url}
					<!-- The composer's drawing plan: text runs, spanning figures and
					     the inline pictures it measured (docs/page-contract.md §6).
					     An older edition has none and prints one column flow. -->
					{@const runs = brief ? null : (item.display?.runs ?? null)}
					{#if plate}
						<!-- The plate spans the story in its reserved box; the
						     composer charged the same rows (docs/page-contract.md §6). -->
						<figure class="mt-2 mb-2">
							<Media
								image={{ url: plate.url, alt: plate.alt ?? '' }}
								ratio={type.plateAspect}
								aspectRatio={plateAspect}
								fit={plateAspect ? 'cover' : 'contain'}
							/>
						</figure>
					{/if}
					{#if runs}
						{@const inline = new Map(
							runs
								.filter((run) => run.kind === 'inline')
								.map((run) => [run.block, run.kind === 'inline' ? run.rows : 0])
						)}
						{#each runs as run, runIndex (runIndex)}
							{#if run.kind === 'text'}
								<div
									class="story-body font-body text-[length:var(--reader-size)] leading-(--reader-leading)"
									class:drop={role === 'lead' && part === 1 && run.from === 0}
									style="column-count: {columns}; column-gap: {gutter}px; column-rule: 1px solid var(--rule-faint);"
								>
									<Blocks
										blocks={runBlocks(item, run.from, run.to)}
										offset={run.from}
										inlineRows={inline}
										{rowPx}
										preview
										imageAspect={plateAspect}
										skipImageUrl={skipCover}
									/>
								</div>
							{:else if run.kind === 'figure'}
								{@const picture = (item.body ?? [])[run.block]}
								{#if picture && picture.kind === 'image'}
								<!-- The picture breaks the text across the story's measure;
								     the composer charged exactly these rows. A wide picture
								     (a screenshot, a banner) shrinks to fit the box, so its
								     content is never cut at the edges of the box. -->
								<!-- The box is the rows the composer charged, in page pixels:
								     `--reader-leading` is a line-height multiplier, not a length. -->
								<figure
									class="break-inside-avoid"
									style="height: {run.rows * rowPx}px;"
								>
									<Media
										image={{ url: picture.url, alt: picture.alt ?? '' }}
									ratio=""
									fill
									fit="contain"
								/>
									</figure>
								{/if}
							{/if}
						{/each}
						{:else}
						<div
							class="story-body font-body text-[length:var(--reader-size)] leading-(--reader-leading)"
							class:brief-body={brief !== null}
							class:drop={role === 'lead' && part === 1}
							style="column-count: {columns}; column-gap: {gutter}px; column-rule: 1px solid var(--rule-faint);"
						>
							<Blocks
								blocks={rest}
								preview
								imageAspect={plateAspect}
								skipImageUrl={skipCover}
							/>
						</div>
					{/if}
					{#if brief?.source}
						<!-- The brief's source line, on the row the composer charged
						     beneath the body and stored with the placement (docs/
						     page-contract.md §4). Older editions stored none, so no
						     line is drawn: an uncharged row is never invented. -->
						<p
							class="font-label mt-1 tracking-[0.14em] text-(--muted) uppercase brief-source"
							style="font-size: {microPx}px;"
						>
							{brief.source}
						</p>
					{/if}
					{#if item.display?.summary && item.display?.pointer}
						<!-- A pointer, not a brief that stands for the story (ADR-0065,
						     proposed). It says where the story itself starts, so a clipped
						     excerpt cannot be mistaken for the whole of it, and the page in
						     the workbench is one click away. -->
						<p
							class="font-label mt-1 tracking-[0.14em] text-(--muted) uppercase brief-pointer"
							style="font-size: {microPx}px;"
						>
							Full story, page
							{#if pointerHref(item.display.pointer)}
								<a href={pointerHref(item.display.pointer)}>{item.display.pointer}</a>
							{:else}
								<span>{item.display.pointer}</span>
							{/if}
						</p>
					{/if}
				{:else}
					{@const Renderer = rendererFor(item.type)}
					<Renderer
						{item}
						style={placement.role === 'pull_quote' ? 'compact' : 'list'}
						timezone={edition.timezone}
						localDate={edition.localDate}
						span={placement.colSpan}
					/>
				{/if}
				{#if isCut(item) && !jump}
					<!-- The page budget cut this story. The composer charged this
					     line as a row on the last part; the whole text is in the reader. -->
					<p
						class="story-foot font-label mt-1 tracking-[0.16em] text-(--muted) uppercase"
						style="font-size: {microPx}px;"
					>
						The rest of this story is in your reader
					</p>
				{/if}
				{#if jump}
					{@const target = placement.continuesOnPage ?? placement.continuedFromPage}
					<button
						type="button"
						class="font-label mt-1 text-[10px] tracking-[0.16em] text-(--muted) uppercase underline decoration-dotted decoration-1 underline-offset-2 hover:text-(--ink) focus-visible:text-(--ink)"
						data-goto={target}
						onclick={(event) => {
							event.stopPropagation();
							if (target) onFollow?.(target);
						}}
					>
						{jump}
					</button>
				{/if}
			</div>
		{/each}

		{@render overlay?.()}
	</div>
</article>

<style>
	/* The reader positions and sizes the sheet from the composed box; the
	   global sheet's own padding would make the frozen grid disagree with the
	   text. */
	.placed-sheet {
		padding: 0;
		/* Every page of the edition stays mounted in every rung — a rung change is
		   a re-flow, not a rebuild — so a sheet outside the viewport would still
		   cost style, layout and raster forever. `content-visibility: auto` skips
		   all three until the camera brings it back. Width and height are set
		   inline from the composed box, so a skipped sheet still occupies exactly
		   its printed size: nothing shifts when it wakes up. */
		content-visibility: auto;
	}
	/* Only the current/neighboring reading sheets (and slide faces) stay ready.
	   Distant pages retain the browser's skip optimization. */
	.placed-sheet.is-ready {
		content-visibility: visible;
	}
	/* Printing walks the whole edition through the renderer; what a printed page
	   contains must never depend on where the viewport was. */
	@media print {
		.placed-sheet {
			content-visibility: visible;
		}
	}
	/* The focus band: outside the open spread nothing shows, so the next row of
	   the desk cannot peek in under the reading position. Opacity, not
	   `filter: brightness()`: a filter transition is not compositor-only, so it
	   gives every stepping-back sheet its own render surface and repaints it
	   each frame — for a sheet that is already fully transparent. */
	.sheet.is-off {
		opacity: 0;
		pointer-events: none;
	}
	/* The running head, in the top margin the composer left blank. */
	.running-head {
		position: absolute;
		top: 0;
		left: 0;
		right: 0;
		z-index: 4;
		display: flex;
		align-items: center;
		height: var(--page-margin-y);
		padding-inline: var(--page-margin-x);
		padding-bottom: 4px;
	}
	.sheet {
		transition: opacity var(--motion-fade) var(--motion-ease);
	}
	.sheet.is-target {
		animation: arrival 1500ms ease-out;
	}
	.sheet.is-gallery-current {
		outline: 5px solid #e3b978;
		outline-offset: 4px;
		z-index: 2;
	}
	@keyframes arrival {
		0%, 42% {
			background-color: color-mix(in srgb, var(--paper) 55%, #e7c980);
		}
		100% {
			background-color: var(--paper);
		}
	}
	/* Under stillness the arrival animation is killed globally (layout.css).
	   layout.css keeps a static outline in its place, so the mark still reads. */
	/* Scaled back up on the label itself, because page-scale text shrinks to
	   nothing on the shelf. Hidden while a group is open: there the sheet is
	   large enough to read. */
	.sheet-label {
		position: absolute;
		top: 10px;
		right: 12px;
		z-index: 5;
		padding: 4px 9px;
		border-radius: 2px;
		background: rgba(20, 17, 13, 0.62);
		color: #e9e2d2;
		font-family: system-ui, sans-serif;
		font-size: 9px;
		font-weight: 600;
		letter-spacing: 1.6px;
		text-transform: uppercase;
		opacity: 0;
		transition: opacity 300ms;
		transform-origin: top right;
		pointer-events: none;
		white-space: nowrap;
	}
	/* A department label for a section that starts below another one. */
	.quiet-note {
		align-self: center;
		display: flex;
		gap: 0.4em;
		align-items: baseline;
		color: var(--ink-3);
	}

	.quiet-note-title {
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--accent);
	}

	.quiet-note-text {
		font-style: italic;
	}

	.section-label {
		align-self: end;
		border-top: 1px solid var(--rule-strong);
		padding-top: 2px;
		font-size: 10px;
		letter-spacing: 0.26em;
		text-transform: uppercase;
		color: var(--accent);
	}

	/* A brief block opens with its name above its first entry (the mockup's
	   "In Brief" header), in the rows the composer charged there. */
	.block-label {
		align-self: end;
		padding-bottom: 4px;
		border-bottom: 1px solid var(--rule);
		font-size: 10px;
		letter-spacing: 0.28em;
		text-transform: uppercase;
		color: var(--ink);
	}

	/* A rail entry prints at the ladder's 13 px step, in the italic cut of the
	   body face, at a leading that fits its charged rows (docs/in-brief-rail-
	design.md): the double class outranks the reader-size utilities above.
	   The reader setting keeps acting on lead and story, never on the rail. */
	.sketch-item {
		display: flex;
		flex-direction: column;
		gap: 0.5em;
	}

	.sketch-body {
		display: flex;
		flex-direction: column;
		gap: 0.55em;
		overflow: hidden;
		color: var(--ink);
	}

	.sketch-line {
		display: block;
		height: var(--sketch-line);
		border-radius: 1px;
		/* Placeholder text, not a rule: soft enough to read as unset type, solid
		   enough to show where the lines land. */
		background: currentColor;
		opacity: 0.22;
	}

	.story-body.brief-body {
		font-size: 13px;
		line-height: 1.42;
		font-style: italic;
	}

	/* Only newly composed compact briefs use this pixel contract. These values
	   match layout.py's BRIEF_*_PX constants; legacy entries keep their spacing.
	   A source owns one row and the pointer is reserved even when absent. */
	.compact-brief .story-headline {
		margin-top: 0;
	}
	.compact-brief .story-body.brief-body {
		margin-top: 4px;
		line-height: 19px;
		white-space: pre-line;
	}
	.compact-brief .brief-body :global(p) {
		margin: 0;
	}
	.compact-brief .brief-source {
		margin-top: 4px;
		line-height: 15px;
		letter-spacing: 0;
	}
	.compact-brief [data-goto] {
		display: block;
		margin-top: 4px;
		line-height: 15px;
	}

	/* A rail entry is separated from its neighbours by a rule drawn *outside* the
	   box: the composer measured the full column width, so a border or padding
	   would shorten the measure and change the line count. */
	[data-item].rail {
		position: relative;
	}
	[data-item].rail::before {
		content: '';
		position: absolute;
		left: -7px;
		top: 0;
		bottom: 0;
		width: 1px;
		background: var(--rule);
	}
	[data-item].rail + [data-item].rail::after {
		content: '';
		position: absolute;
		left: 0;
		right: 0;
		top: -5px;
		height: 1px;
		background: var(--rule-faint);
	}

	/* The foot rule sits in the bottom margin, so it costs the composer no row. */
	.foot-rule {
		position: absolute;
		left: var(--page-margin-x);
		right: var(--page-margin-x);
		bottom: calc(var(--page-margin-y) / 3);
		display: flex;
		justify-content: space-between;
		gap: 8px;
		padding-top: 4px;
		border-top: 1px solid var(--rule);
		font-family: var(--font-label);
		font-size: 7.5px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--muted);
	}

	/* A drop cap opens the paper's lead story, as it does in print. */
	:global(.placed-sheet .drop > p:first-of-type)::first-letter {
		float: left;
		margin: 2px 6px 0 0;
		font-family: var(--font-headline);
		font-size: 3.1em;
		line-height: 0.82;
		font-weight: 700;
	}

	.sheet-label.is-shown {
		opacity: 1;
	}
</style>
