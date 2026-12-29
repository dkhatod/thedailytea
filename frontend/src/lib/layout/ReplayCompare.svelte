<script lang="ts">
	import ReplayReceiptCard from './ReplayReceiptCard.svelte';
	import type { ReplayComparison, ReplayReceiptView } from './replayLab';

	interface Props {
		render: ReplayReceiptView;
		recipe: ReplayReceiptView;
		comparison: ReplayComparison;
	}

	let { render: renderReceipt, recipe, comparison }: Props = $props();
</script>

<div class="compare-grid">
	<ReplayReceiptCard receipt={renderReceipt} />
	<ReplayReceiptCard receipt={recipe} />
</div>

<section class="compare-section" aria-labelledby="compare-heading">
	<h2 id="compare-heading" class="compare-title">Compare stored and recomposed pages</h2>
	<div class="table-wrap">
		<table class="compare-table">
			<caption>Stored pages compared with recomposed pages</caption>
			<thead>
				<tr>
					<th scope="col">Fact</th>
					<th scope="col">Stored pages (render)</th>
					<th scope="col">Recomposed pages (recipe)</th>
				</tr>
			</thead>
			<tbody>
				{#each comparison.facts as row (row.label)}
					<tr>
						<th scope="row">{row.label}</th>
						<td>{row.render}</td>
						<td>{row.recipe}</td>
					</tr>
				{/each}
			</tbody>
			<tbody>
				<tr class="group-row">
					<th scope="colgroup" colspan="3">Checks</th>
				</tr>
				{#each comparison.checks as row (row.name)}
					<tr data-compare-check={row.name}>
						<th scope="row">{row.name}</th>
						<td>{row.render}</td>
						<td>{row.recipe}</td>
					</tr>
				{/each}
			</tbody>
			<tbody>
				<tr class="group-row">
					<th scope="colgroup" colspan="3">Stages</th>
				</tr>
				{#each comparison.stages as row (row.name)}
					<tr data-compare-stage={row.name}>
						<th scope="row">{row.name}</th>
						<td>{row.render}</td>
						<td>{row.recipe}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
</section>

<style>
	.compare-grid {
		display: grid;
		grid-template-columns: 1fr;
		gap: 1rem;
		margin-top: 1rem;
	}
	@media (min-width: 760px) {
		.compare-grid {
			grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		}
	}
	.compare-section {
		margin-top: 1.6rem;
	}
	.compare-title {
		margin: 0 0 0.6rem;
		font-size: 13px;
		font-weight: 700;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.table-wrap {
		overflow-x: auto;
	}
	.compare-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 12px;
	}
	.compare-table caption {
		padding-bottom: 0.5rem;
		color: var(--muted);
		font-size: 11px;
		text-align: left;
	}
	.compare-table th,
	.compare-table td {
		padding: 0.28rem 0.5rem;
		border-bottom: 1px solid var(--rule);
		text-align: left;
		vertical-align: top;
	}
	.compare-table thead th {
		border-bottom-color: var(--rule-strong);
		font-size: 10px;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.compare-table tbody th {
		font-weight: 600;
	}
	.compare-table .group-row th {
		padding-top: 0.7rem;
		color: var(--muted);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	@media print {
		.compare-grid {
			grid-template-columns: 1fr 1fr;
		}
	}
</style>
