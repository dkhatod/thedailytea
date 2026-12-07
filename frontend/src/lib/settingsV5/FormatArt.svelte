<script lang="ts">
	/**
	 * A section's format drawn as a small page (settings-v5 mockup, `fmtArt`).
	 * The drawing is decoration; the format's name is always printed beside it.
	 */
	let { format, scale = 1 }: { format: string; scale?: number } = $props();

	type Bar = { x: number; y: number; w: number; h: number; o: number; r?: number };
	const bar = (x: number, y: number, w: number, h: number, o = 0.3, r = 0.6): Bar => ({ x, y, w, h, o, r });
	const rule = (n: number, y0: number, step: number, wide: number, narrow: number, opacity: number) =>
		Array.from({ length: n }, (_, k) => bar(3, y0 + k * step, k % 4 === 3 ? narrow : wide, 1.2, opacity));

	const bars = $derived.by((): Bar[] => {
		const head = bar(3, 3, 30, 2.6, 0.5);
		switch (format) {
			case 'agenda':
				return [head, ...Array.from({ length: 4 }, (_, k) => {
					const y = 9.5 + k * 9.2;
					return [bar(3, y, 8.5, 6.5, 0.34, 1), bar(14, y + 1, 19, 1.7, 0.42), bar(14, y + 5, 13, 1.1, 0.22)];
				}).flat()];
			case 'watch_grid':
			case 'watch_channels':
				return [head, ...[[3, 9.5], [19.5, 9.5], [3, 26], [19.5, 26]].map(([x, y]) => bar(x, y, 13.5, 13, 0.2, 1))];
			case 'feature':
				return [head, bar(3, 9.5, 30, 19, 0.22, 1), bar(3, 31.5, 26, 2.6, 0.5), bar(3, 35.6, 17, 2.6, 0.5),
					...Array.from({ length: 3 }, (_, k) => bar(3, 41 + k * 2.6, 30, 1.1, 0.22))];
			case 'digest':
			case 'wire':
				return [head, ...Array.from({ length: 6 }, (_, k) => bar(8.5, 9.5 + k * 6, 24 - k * 1.5, 1.5, 0.28))];
			default:
				return [head, ...rule(11, 9, 3.3, 30, 20, 0.24)];
		}
	});
</script>

<svg class="art" viewBox="0 0 36 48" width={Math.round(36 * scale)} height={Math.round(48 * scale)} aria-hidden="true">
	<rect x="0.5" y="0.5" width="35" height="47" rx="1.5" fill="currentColor" fill-opacity=".04" stroke="currentColor" stroke-opacity=".22" />
	<g fill="currentColor">
		{#each bars as b}<rect x={b.x} y={b.y} width={b.w} height={b.h} rx={b.r ?? 0.6} opacity={b.o} />{/each}
	</g>
</svg>
