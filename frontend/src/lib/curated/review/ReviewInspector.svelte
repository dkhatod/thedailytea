<script lang="ts">
	/**
	 * The review station's inspector: the selected primitive, its item, its block and
	 * the reasons it is in the edition, then the page's own record — findings, fit
	 * decisions, slack and the items printed (DK0375).
	 *
	 * Every line here is read from the bundle. The panel explains the page; it never
	 * measures it, and it writes no sentence the edition does not own.
	 */
	import type { Page, Primitive } from '../page-plan';
	import FeatureVerdicts, { type VerdictFeature } from './FeatureVerdicts.svelte';
	import type { FeatureVerdict, Verdict } from './verdicts';
	import {
		answerMark,
		blockOf,
		findingsOnPage,
		itemsOnPage,
		says,
		control,
		whyHere,
		type ReviewBundle,
		type ReviewFrame
	} from './bundle';

	interface Props {
		bundle: ReviewBundle;
		frame: ReviewFrame;
		page: Page | null;
		selected: Primitive | null;
		onselectitem: (itemId: string) => void;
		/** The owner's verdicts on this edition's features, and the one save that owns them. */
		verdicts: Record<string, FeatureVerdict>;
		pageFeatures: VerdictFeature[];
		onsaveverdict: (itemId: string, verdict: Verdict | null) => void;
		busy?: Record<string, boolean>;
	}

	let {
		bundle,
		frame,
		page,
		selected,
		onselectitem,
		verdicts,
		pageFeatures,
		onsaveverdict,
		busy = {}
	}: Props = $props();

	const items = $derived(page ? itemsOnPage(page) : []);
	const pins = $derived(page ? findingsOnPage(bundle, frame.frame.frame_id, page.n) : []);
	const why = $derived(selected?.item_id ? whyHere(bundle, selected.item_id) : null);
	const item = $derived(selected?.item_id ? bundle.items[selected.item_id] : null);
	const block = $derived(page && selected ? blockOf(page, selected) : null);
	const mark = $derived(selected?.item_id ? answerMark(bundle, selected.item_id) : null);
	/** What to say when a page has no finding: the truth, which differs by cause. */
	const emptyNote = $derived(
		bundle.critic.status === 'absent'
			? 'The critic judged nothing, and this page states no finding of its own.'
			: 'This page states no finding.'
	);
	/** The critic's report for the frame on the stage, not for the other one. */
	const report = $derived(bundle.critic.frames?.[frame.frame.frame_id] ?? null);
	const editionFindings = $derived(
		bundle.critic.findings.filter((finding) => finding.frame_id === frame.frame.frame_id)
	);
	const rules = $derived(
		report ? Object.entries(report.by_rule).filter(([, count]) => count > 0) : []
	);
</script>

<aside class="inspector" aria-label="What this page holds">
	<section class="selection" data-has-selection={selected ? 'true' : 'false'}>
		{#if selected}
			<h2>
				{#if item}
					<span class="title">{item.title}</span>
				{:else}
					<span class="title muted">{selected.item_id ?? 'No item'}</span>
				{/if}
			</h2>
			{#if item}
				<p class="byline">
					{item.creator}{#if item.outlet && item.outlet !== item.creator}, {item.outlet}{/if}
					<span class="dot">·</span>
					{item.kind}
					{#if item.minutes}
						<span class="dot">·</span>
						{item.minutes} min {item.unit}
					{/if}
				</p>
			{/if}
			{#if mark}
				<p class="mark" data-answer={mark}>
					{mark === 'lead' ? 'The owner marked this as the lead' : 'The owner picked this'}
				</p>
			{/if}

			<dl class="facts">
				<dt>Primitive</dt>
				<dd>
					{selected.type} · {selected.role}
					{#if selected.group_id}<span class="id">{selected.group_id}</span>{/if}
				</dd>
				<dt>Box</dt>
				<dd>{selected.x_px}, {selected.y_px} · {selected.w_px} × {selected.h_px} px</dd>
				{#if block}
					<dt>Block</dt>
					<dd>
						part {block.part} of {block.of_parts}
						<span class="id">{block.group_id}</span>
					</dd>
				{/if}
				{#if selected.block_index !== null && selected.block_index !== undefined}
					<dt>Block index</dt>
					<dd>{selected.block_index}</dd>
				{/if}
				{#if selected.note_n}
					<dt>Note</dt>
					<dd>{selected.note_n}</dd>
				{/if}
			</dl>

			<h3>Why it is here</h3>
			{#if why && 'reasons' in why}
				<p class="mode">printed as <strong>{why.mode}</strong>, weight {why.weight}</p>
				<ul class="reasons">
					{#each why.reasons as reason, index (index)}
						<li>
							<span class="says">{says(bundle, reason)}</span>
							<span class="setby">set by {control(bundle, reason)}</span>
							<code>{reason.kind} · {reason.code} {JSON.stringify(reason.params)}</code>
						</li>
					{/each}
				</ul>
			{:else if why && 'group' in why}
				<p class="mode">
					a rundown line in <strong>{why.group}</strong>: it did not earn room on this edition
				</p>
			{:else}
				<p class="mode muted">The editorial plan does not place this item.</p>
			{/if}
		{:else}
			<h2 class="prompt">Click a line, a picture or a rule on the page</h2>
			<p class="muted">Its item, its block and the reasons it is in the edition appear here.</p>
		{/if}
	</section>

	{#if page}
		<section class="page">
			<h2>Page {page.n}</h2>
			<dl class="facts">
				<dt>Role</dt>
				<dd>{page.role}{#if page.section} · {page.section}{/if}</dd>
				<dt>Slack</dt>
				<dd>{page.slack_px} px{#if page.air} · a page that may breathe{/if}</dd>
				{#if page.continued_from}
					<dt>Continued from</dt>
					<dd>page {page.continued_from}</dd>
				{/if}
			</dl>

			<h3>Findings <span class="count">{pins.length}</span></h3>
			{#if pins.length === 0}
				<p class="muted">{emptyNote}</p>
			{:else}
				<ul class="findings">
					{#each pins as finding, index (index)}
						<li data-finding={finding.code}>
							<span class="pin">{index + 1}</span>
							<span class="says">{finding.code}</span>
							<span class="by">{finding.source ?? 'plan'}</span>
							<code>{JSON.stringify(finding.params)}</code>
						</li>
					{/each}
				</ul>
			{/if}

			<h3>What the composer did <span class="count">{page.fit?.length ?? 0}</span></h3>
			{#if !page.fit || page.fit.length === 0}
				<p class="muted">No fit move on this page.</p>
			{:else}
				<ul class="fits">
					{#each page.fit as fit, index (index)}
						<li>
							<span class="step">step {fit.step}</span>
							<code>{fit.code}</code>
							<span class="params">{JSON.stringify(fit.params)}</span>
						</li>
					{/each}
				</ul>
			{/if}

			{#if pageFeatures.length > 0}
				<FeatureVerdicts
					features={pageFeatures}
					{verdicts}
					onsave={onsaveverdict}
					{busy}
					heading="The editor featured these"
					empty="No feature on this page."
				/>
			{/if}

			<h3>Items on this page <span class="count">{items.length}</span></h3>
			<ul class="items">
				{#each items as itemId (itemId)}
					<li>
						<button type="button" onclick={() => onselectitem(itemId)}>
							<span class="item-title">{bundle.items[itemId]?.title ?? itemId}</span>
							<span class="item-where">
								{#if answerMark(bundle, itemId)}
									<span class="answer" data-answer={answerMark(bundle, itemId)}>
										{answerMark(bundle, itemId) === 'lead' ? 'lead' : 'picked'}
									</span>
								{/if}
								{#if page.refs?.[itemId]}
									<span class="ref">→ {page.refs[itemId]}</span>
								{/if}
							</span>
						</button>
					</li>
				{/each}
			</ul>
		</section>

		<section class="critic">
			<h2>The critic <span class="count">{report ? report.findings : 0}</span></h2>
			{#if bundle.critic.status === 'absent'}
				<p class="muted">{bundle.critic.note}</p>
			{:else}
				<dl class="facts">
					<dt>Badness</dt>
					<dd>{report?.badness ?? bundle.badness ?? '—'}</dd>
					<dt>Worst page</dt>
					<dd>{report?.worst_page ?? '—'}</dd>
				</dl>
				{#if rules.length > 0}
					<ul class="rules">
						{#each rules as [rule, count] (rule)}
							<li><span class="rule">{rule}</span><span class="number">{count}</span></li>
						{/each}
					</ul>
				{/if}
				{#if editionFindings.length > 0}
					<h3>About the edition <span class="count">{editionFindings.length}</span></h3>
					<ul>
						{#each editionFindings as finding, index (index)}
							<li>
								<span class="says">{finding.code}</span>
								<code>{JSON.stringify(finding.params)}</code>
							</li>
						{/each}
					</ul>
				{/if}
			{/if}
		</section>
	{/if}
</aside>

<style>
	.inspector {
		width: 340px;
		flex: none;
		overflow-y: auto;
		padding: 18px 20px 40px;
		background: #1b1e1d;
		border-left: 1px solid #2c302e;
		color: #d9dbd7;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
		font-size: 12px;
		line-height: 18px;
	}
	section + section {
		margin-top: 22px;
		padding-top: 18px;
		border-top: 1px solid #2c302e;
	}
	h2 {
		margin: 0 0 6px;
		font-size: 14px;
		line-height: 20px;
		font-weight: 600;
		color: #f2f1ee;
	}
	h3 {
		margin: 16px 0 6px;
		font-size: 10px;
		letter-spacing: 0.09em;
		text-transform: uppercase;
		font-weight: 600;
		color: #8d968f;
	}
	.count {
		color: #6f7973;
		font-weight: 400;
	}
	.title {
		font-weight: 600;
	}
	.byline {
		margin: 0 0 8px;
		color: #a9b1ab;
	}
	.dot {
		color: #5c6560;
	}
	.mark {
		margin: 0 0 8px;
		color: #cbb07a;
	}
	.mark[data-answer='lead'] {
		color: #e3c489;
	}
	.facts {
		display: grid;
		grid-template-columns: 88px 1fr;
		gap: 2px 10px;
		margin: 8px 0 0;
	}
	.facts dt {
		color: #7b857f;
	}
	.facts dd {
		margin: 0;
		color: #d9dbd7;
	}
	.id,
	code {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 11px;
	}
	.id {
		display: block;
		color: #79837d;
		word-break: break-all;
	}
	code {
		display: block;
		color: #96a09a;
		word-break: break-word;
		margin-top: 2px;
	}
	.mode {
		margin: 0 0 6px;
		color: #b6bdb8;
	}
	ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	li {
		padding: 6px 0;
		border-bottom: 1px solid #242826;
	}
	li:last-child {
		border-bottom: 0;
	}
	.says {
		display: block;
		color: #e0e2de;
	}
	.setby {
		display: block;
		color: #7b857f;
	}
	.prompt {
		color: #b6bdb8;
		font-weight: 500;
	}
	.muted {
		color: #7b857f;
	}
	.findings li {
		display: grid;
		grid-template-columns: 20px 1fr;
		gap: 2px 8px;
	}
	.pin {
		width: 16px;
		height: 16px;
		border-radius: 50%;
		background: #b42b2b;
		color: #fff;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 9px;
		line-height: 16px;
		text-align: center;
	}
	.fits li {
		display: grid;
		grid-template-columns: auto 1fr;
		gap: 0 8px;
	}
	.step {
		color: #8d968f;
	}
	.params {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 11px;
		color: #79837d;
	}
	.items button {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 8px;
		width: 100%;
		padding: 4px 0;
		border: 0;
		background: none;
		color: #d9dbd7;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}
	.items button:hover,
	.items button:focus-visible {
		color: #fff;
		outline: 1px solid #4d6f92;
		outline-offset: 2px;
	}
	.item-where {
		flex: none;
		display: flex;
		gap: 6px;
		color: #79837d;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 10px;
	}
	.answer {
		color: #cbb07a;
	}
	.by {
		display: block;
		color: #6f7973;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 10px;
	}
	.rules li {
		display: flex;
		justify-content: space-between;
		padding: 3px 0;
	}
	.rule {
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 11px;
		color: #a9b1ab;
	}
	.number {
		color: #8d968f;
		font-variant-numeric: tabular-nums;
	}
	.ref {
		color: #79837d;
	}
</style>
