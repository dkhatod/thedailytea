<script lang="ts">
	/**
	 * The reading appearance popover: the page's background, its type, the text
	 * size, and — in a study — how loud the reader's own marks are.
	 *
	 * It draws the settings it is handed and reports every change. The reader
	 * owns them, so this panel cannot drift from the page it describes.
	 */
	import type { ArticleFont, ArticleTheme } from './settings';

	interface Props {
		open: boolean;
		theme: ArticleTheme;
		font: ArticleFont;
		/** How loud a mark is inside the article. */
		intensity: 'quiet' | 'balanced' | 'visible';
		annotationStudy?: boolean;
		onTheme: (theme: ArticleTheme) => void;
		onFont: (font: ArticleFont) => void;
		onTextSize: (direction: -1 | 1) => void;
		onIntensity?: (intensity: 'quiet' | 'balanced' | 'visible') => void;
		onClose: () => void;
	}

	let {
		open,
		theme,
		font,
		intensity,
		annotationStudy = false,
		onTheme,
		onFont,
		onTextSize,
		onIntensity,
		onClose
	}: Props = $props();
</script>

{#if open}
	<button type="button" class="popover-scrim" tabindex="-1" aria-label="Close appearance settings" onclick={onClose}></button>
	<div class="appearance" role="dialog" aria-label="Reading appearance">
		<p class="caption">Background</p>
		<div class="swatches" role="group" aria-label="Reader background">
			{#each [{ value: 'light', label: 'Light' }, { value: 'sepia', label: 'Sepia' }, { value: 'night', label: 'Night' }] as option (option.value)}
				<button
					type="button"
					class="swatch {option.value}"
					aria-pressed={theme === option.value}
					aria-label={option.label}
					title={option.label}
					onclick={() => onTheme(option.value as ArticleTheme)}
				></button>
			{/each}
		</div>
		<p class="caption">Type</p>
		<div class="type-row">
			<div class="font-segmented" role="group" aria-label="Article font">
				<button type="button" aria-pressed={font === 'serif'} onclick={() => onFont('serif')}>Serif</button>
				<button type="button" aria-pressed={font === 'sans'} onclick={() => onFont('sans')}>Sans</button>
			</div>
			<div class="size-controls" role="group" aria-label="Article text size">
				<button type="button" aria-label="Smaller article text" onclick={() => onTextSize(-1)}>A−</button>
				<button type="button" aria-label="Larger article text" onclick={() => onTextSize(1)}>A+</button>
			</div>
		</div>
		{#if annotationStudy && onIntensity}
			<p class="caption">Your marks</p>
			<div class="font-segmented" role="group" aria-label="Mark visibility">
				{#each [['quiet', 'Quiet'], ['balanced', 'Balanced'], ['visible', 'Visible']] as [value, label] (value)}
					<button type="button" aria-pressed={intensity === value} onclick={() => onIntensity(value as 'quiet' | 'balanced' | 'visible')}>{label}</button>
				{/each}
			</div>
		{/if}
	</div>
{/if}

<style>
	.popover-scrim {
		position: fixed;
		inset: 0;
		z-index: 5;
		border: 0;
		padding: 0;
		background: transparent;
	}
	.appearance {
		position: fixed;
		z-index: 8;
		top: 66px;
		right: max(14px, calc((100vw - 1120px) / 2));
		width: 258px;
		padding: 14px;
		border-radius: 14px;
		border: 1px solid var(--r-line);
		background: var(--r-panel);
		color: var(--r-fg);
		box-shadow:
			0 20px 50px rgb(0 0 0 / 0.22),
			0 2px 6px rgb(0 0 0 / 0.1);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		backdrop-filter: blur(20px);
	}
	.caption {
		margin: 0 0 8px;
		color: var(--r-muted);
		font-size: 10px;
		font-weight: 650;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.caption + .caption {
		margin-top: 15px;
	}
	.swatches {
		display: flex;
		gap: 10px;
		margin-bottom: 4px;
	}
	.swatch {
		width: 34px;
		height: 34px;
		padding: 0;
		border-radius: 50%;
		border: 1px solid var(--r-line);
		cursor: pointer;
		background-clip: padding-box;
	}
	.swatch.light {
		background: #fbfaf7;
	}
	.swatch.sepia {
		background: #f3e7cf;
	}
	.swatch.night {
		background: #1c1a17;
	}
	.swatch[aria-pressed='true'] {
		box-shadow:
			0 0 0 2px var(--r-accent),
			0 1px 4px rgb(0 0 0 / 0.2);
	}
	.type-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}
	.font-segmented,
	.size-controls {
		display: flex;
		padding: 2px;
		border-radius: 8px;
		border: 1px solid var(--r-line);
		background: var(--r-bg);
	}
	.font-segmented button,
	.size-controls button {
		height: 28px;
		padding: 0 9px;
		border: 0;
		border-radius: 6px;
		background: transparent;
		color: var(--r-muted);
		font: 500 11.5px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.font-segmented button[aria-pressed='true'] {
		background: var(--r-fg);
		color: var(--r-bg);
	}
	.size-controls button {
		font-family: 'Source Serif 4', Georgia, serif;
		font-size: 13px;
	}
	.size-controls button:hover {
		background: var(--r-soft);
		color: var(--r-fg);
	}

	@media (max-width: 640px) {
		.appearance {
			right: 10px;
			width: min(258px, calc(100vw - 20px));
		}
	}
	@media (max-width: 640px), (pointer: coarse) {
		.swatch {
			width: 44px;
			height: 44px;
		}
		.font-segmented button,
		.size-controls button {
			min-width: 44px;
			height: 44px;
		}
	}
</style>
