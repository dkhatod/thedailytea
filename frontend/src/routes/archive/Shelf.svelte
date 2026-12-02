<script lang="ts">
	import { monthLabel, moveMonth } from './grouping';
	import type { ArchiveMonths } from './types';
	let { months, current, open }: { months: ArchiveMonths; current: string; open: (month: string) => void } = $props();
	let volumes = $derived.by(() => {
		const counts = new Map(months.months.map((row) => [row.month, row.count]));
		const oldest = months.months.reduce((value, row) => row.month < value ? row.month : value, current);
		const rows: { month: string; count: number }[] = [];
		for (let month = oldest; month <= current; month = moveMonth(month, 1)) rows.push({ month, count: counts.get(month) ?? 0 });
		return rows;
	});
</script>
<section class="shelf" aria-label="Monthly volumes">
	<div class="volumes">
		{#each volumes as volume (volume.month)}<button class="volume" type="button" onclick={() => open(volume.month)} aria-label={`${monthLabel(volume.month)}, ${volume.count} editions. Open calendar.`}>
			{#if volume.month === current}<span class="ribbon">This month</span>{/if}
			<strong>{monthLabel(volume.month)}</strong><span>{volume.count} {volume.count === 1 ? 'edition' : 'editions'}</span>
		</button>{/each}
		<div class="volume future"><strong>{monthLabel(moveMonth(current, 1))}</strong><span>Not yet printed</span></div>
	</div><div class="rail" aria-hidden="true"></div>
</section>
<style>
	.shelf { margin-top: 30px; }
	.volumes { display: flex; gap: 18px; align-items: end; overflow-x: auto; padding: 28px 12px 12px; }
	.volume { position: relative; flex: 0 0 150px; min-height: 240px; border: 1px solid var(--paper-rule); border-left: 8px solid var(--paper-mark); border-radius: 3px 8px 8px 3px; background: var(--paper-band); color: var(--paper-ink); padding: 18px; display: flex; flex-direction: column; justify-content: space-between; text-align: left; cursor: pointer; }
	.volume strong { font: 600 23px 'Playfair Display', Georgia, serif; }
	.volume span { font: 12px system-ui, sans-serif; }
	.volume .ribbon { position: absolute; top: -20px; right: 10px; padding: 5px 7px; background: var(--paper-sheet); border: 1px solid var(--paper-rule); }
	.volume.future { border: 1px dashed var(--paper-rule); background: transparent; cursor: default; }
	.rail { height: 10px; background: var(--paper-rule); }
</style>
