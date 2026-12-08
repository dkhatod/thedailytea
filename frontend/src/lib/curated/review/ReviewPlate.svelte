<script lang="ts">
	/**
	 * One page of an edition, drawn as the reader draws it, with the review station's
	 * three layers over it (DK0375): a hit target for each primitive, the fit overlay
	 * (slack, columns) and the findings. The page itself stays print — the overlays are
	 * the station's, drawn in the same page pixels and switched off by default.
	 */
	import { useRawPictures } from '../picture-mode';
	import Page from '../Page.svelte';
	import {
		orderedPrimitives,
		textColourOn,
		type Frame,
		type Page as PagePlanPage,
		type PagePlan
	} from '../page-plan';
	import type { ReviewFinding, ReviewFrameBox } from './bundle';
	import { primitiveBox, reasonBox } from './bundle';

	export interface Selection {
		page_n: number;
		index: number;
	}

	// No reader session here: every picture below draws the url the plan states.
	useRawPictures();

	interface Props {
		page: PagePlanPage;
		plan: PagePlan;
		frame: ReviewFrameBox;
		selected: Selection | null;
		fit: boolean;
		findings: boolean;
		pins: ReviewFinding[];
		onselect: (selection: Selection) => void;
	}

	let { page, plan, frame, selected, fit, findings, pins, onselect }: Props = $props();

	const primitives = $derived(orderedPrimitives(plan, page));
	const frameOfPage = $derived<Frame>({ width_px: frame.width_px, height_px: frame.height_px });
	const content = $derived(frame.content);
	const stock = $derived(page.stock ? plan.palette.stock : plan.palette.paper);
	const ink = $derived(textColourOn(plan.palette, stock));
	/** The slack the composer left at the foot, from its own record. */
	const slack = $derived(Math.max(0, Math.round(page.slack_px)));
	const isSelected = $derived((index: number) => selected?.page_n === page.n && selected.index === index);
	/** A finding's hole, when the rule states where it is; a pin in the foot row otherwise. */
	const holes = $derived(
		pins.map((finding, at) => ({
			finding,
			at: at + 1,
			box: reasonBox(finding) ?? footSlot(at)
		}))
	);

	/** Pins with no place of their own line up in the page's bottom margin, off the text. */
	function footSlot(at: number) {
		const perRow = Math.max(1, Math.floor(content.w_px / 22));
		return {
			x_px: content.x_px + (at % perRow) * 22,
			y_px: content.y_px + content.h_px + 8 + Math.floor(at / perRow) * 20,
			w_px: 18,
			h_px: 16
		};
	}
</script>

<figure class="plate" data-page={page.n} data-role={page.role} data-stock={page.stock ? 'true' : 'false'}>
	<div class="paper" style:width="{frame.width_px}px" style:height="{frame.height_px}px">
		<Page {page} {plan} frame={frameOfPage} />

		<div class="layer hits">
			{#each primitives as primitive, index (index)}
				<button
					type="button"
					class="hit"
					class:selected={isSelected(index)}
					data-primitive-index={index}
					data-item={primitive.item_id ?? ''}
					data-role={primitive.role}
					data-type={primitive.type}
					style:left="{primitive.x_px}px"
					style:top="{primitive.y_px}px"
					style:width="{primitive.w_px}px"
					style:height="{primitive.h_px}px"
					aria-label={`Inspect the ${primitive.role} on page ${page.n}`}
					onclick={() => onselect({ page_n: page.n, index })}
				></button>
			{/each}
		</div>

		{#if fit}
			<div class="layer" aria-hidden="true">
				{#each frame.columns as column, index (index)}
					<div
						class="column"
						data-column={index}
						style:left="{column.x_px}px"
						style:top="{content.y_px}px"
						style:width="{column.w_px}px"
						style:height="{content.h_px}px"
					></div>
				{/each}
				{#if slack > 0}
					<div
						class="slack"
						data-slack={slack}
						style:left="{content.x_px}px"
						style:top="{content.y_px + content.h_px - slack}px"
						style:width="{content.w_px}px"
						style:height="{slack}px"
					><span>{slack} px slack</span></div>
				{/if}
			</div>
		{/if}

		{#if findings}
			<div class="layer" aria-hidden="true">
				{#each holes as hole (hole.at)}
					<div
						class="hole"
						data-finding={hole.finding.code}
						style:left="{hole.box.x_px}px"
						style:top="{hole.box.y_px}px"
						style:width="{hole.box.w_px}px"
						style:height="{hole.box.h_px}px"
					>
						<span class="pin" style:color={ink}>{hole.at}</span>
					</div>
				{/each}
			</div>
		{/if}
	</div>

	<figcaption>
		<span class="page-number">Page {page.n}</span>
		<span class="page-role">{page.role}</span>
		{#if page.section}<span class="page-section">{page.section}</span>{/if}
		{#if pins.length > 0}
			<span class="page-pins">{pins.length} finding{pins.length === 1 ? '' : 's'}</span>
		{/if}
		{#if slack > 0}<span class="page-slack">{slack} px slack</span>{/if}
	</figcaption>
</figure>

<style>
	.plate {
		margin: 0;
		flex: none;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.paper {
		position: relative;
		overflow: hidden;
		border-radius: 1px;
		box-shadow:
			0 1px 2px rgba(0, 0, 0, 0.4),
			0 18px 40px -18px rgba(0, 0, 0, 0.65);
	}
	.layer {
		position: absolute;
		inset: 0;
		pointer-events: none;
	}
	.hits {
		pointer-events: auto;
	}
	.hit {
		position: absolute;
		margin: 0;
		padding: 0;
		border: 0;
		background: transparent;
		cursor: pointer;
	}
	.hit:hover,
	.hit:focus-visible {
		outline: 1px solid rgba(120, 170, 255, 0.85);
		outline-offset: -1px;
		background: rgba(120, 170, 255, 0.08);
	}
	.hit.selected {
		outline: 1.5px solid rgba(120, 170, 255, 1);
		outline-offset: 0;
		background: rgba(120, 170, 255, 0.12);
	}
	.column {
		position: absolute;
		border-left: 1px dashed rgba(30, 90, 160, 0.35);
		border-right: 1px dashed rgba(30, 90, 160, 0.35);
		box-sizing: border-box;
	}
	.slack {
		position: absolute;
		box-sizing: border-box;
		border-top: 1px solid rgba(200, 120, 40, 0.8);
		background: repeating-linear-gradient(
			-45deg,
			rgba(200, 120, 40, 0.16) 0 6px,
			transparent 6px 12px
		);
	}
	.slack span {
		position: absolute;
		right: 6px;
		bottom: 4px;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 10px;
		letter-spacing: 0.02em;
		color: #8a4a10;
		background: rgba(255, 250, 240, 0.86);
		padding: 1px 3px;
	}
	.hole {
		position: absolute;
		box-sizing: border-box;
		border: 1px solid rgba(180, 40, 40, 0.75);
		background: rgba(180, 40, 40, 0.12);
	}
	.pin {
		position: absolute;
		left: -7px;
		top: -7px;
		width: 15px;
		height: 15px;
		border-radius: 50%;
		background: #b42b2b;
		color: #fff !important;
		font-family: ui-monospace, 'SFMono-Regular', monospace;
		font-size: 9px;
		line-height: 15px;
		text-align: center;
	}
	figcaption {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 8px;
		font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
		font-size: 11px;
		line-height: 16px;
		color: #9aa3a0;
	}
	.page-number {
		color: #e8e6e1;
		font-weight: 600;
	}
	.page-role,
	.page-section {
		color: #7f8a86;
	}
	.page-pins {
		color: #e07070;
	}
	.page-slack {
		color: #c88a44;
	}
</style>
