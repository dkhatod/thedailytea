<script lang="ts">
	import type { SourceSettings } from './schemaForm';

	const QUALITY_LABELS: Record<string, string> = { none: 'Unrated', bronze: 'Bronze', silver: 'Silver', gold: 'Gold' };

	let { quality }: { quality: SourceSettings['quality'] } = $props();
	const label = $derived(QUALITY_LABELS[quality.tier] ?? quality.tier);
	const nextRules = $derived(quality.unmet.map((rule) => rule.statement).join(' · '));
</script>

<section class="quality-band" data-testid="source-quality" aria-label="Source capability and quality">
	<p class="quality-line"><strong class="quality-tier" data-tier={quality.tier}>{label}</strong><span class="quality-next">{quality.unmet.length === 0 ? 'All checked rules met' : `Next: ${nextRules}`}</span></p>
	<p class="quality-capability">{quality.capability}</p>
</section>

<style>
	.quality-band { padding:8px 14px; border-bottom:1px solid var(--card-line); background:color-mix(in srgb, var(--pp-deep) 60%, var(--card-paper)); }
	.quality-line { display:flex; flex-wrap:wrap; align-items:baseline; gap:8px; margin:0; font-size:11px; line-height:1.45; }
	.quality-tier { color:var(--card-ink); font:600 10px/1.4 var(--font-ui); letter-spacing:.08em; text-transform:uppercase; }
	.quality-next { color:var(--card-muted); }
	.quality-capability { margin:3px 0 0; color:var(--card-muted); font-size:10.5px; line-height:1.45; }
</style>
