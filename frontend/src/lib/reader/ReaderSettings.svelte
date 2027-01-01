<script lang="ts">
	/**
	 * Reading preferences (docs/reader.md (Orientation and chrome), (Persistence)).
	 *
	 * One short panel: paper, opening scale, motion, then the save/reset row.
	 * Article appearance lives in the article overlay's own Aa popover, not
	 * here, because a reader changes it while reading.
	 */
	import type { MotionMode, PaperTone, ReaderSettings, ReaderView } from './settings';

	interface Props {
		settings: ReaderSettings;
		view: ReaderView;
		isDefault: boolean;
		open: boolean;
		saveState: 'idle' | 'saving' | 'saved' | 'failed';
		onPaper: (paper: PaperTone) => void;
		onDefaultZoom: (zoom: number) => void;
		onMotion: (motion: MotionMode) => void;
		onSave: () => void;
		onReset: () => void;
		onClose: () => void;
	}

	let {
		settings,
		view,
		isDefault,
		open,
		saveState,
		onPaper,
		onDefaultZoom,
		onMotion,
		onSave,
		onReset,
		onClose
	}: Props = $props();

	const zoomLabel = $derived(`${Math.round(view.defaultZoom * 100)}%`);
	const reduced = $derived(settings.motion === 'reduce');
</script>

{#if open}
	<button type="button" class="scrim" tabindex="-1" aria-label="Close settings" onclick={onClose}></button>
	<div class="sheet" role="dialog" aria-label="Reading preferences" aria-modal="false">
		<header>
			<h2>Reading preferences</h2>
			<button type="button" class="close" aria-label="Close settings" onclick={onClose}>×</button>
		</header>

		<div class="group">
			<p class="caption" id="paper-label">Paper</p>
			<div class="segmented" role="group" aria-labelledby="paper-label">
				<button
					type="button"
					aria-pressed={view.paper === 'bright'}
					onclick={() => onPaper('bright')}
				>
					<span class="swatch bright" aria-hidden="true"></span>Bright
				</button>
				<button
					type="button"
					aria-pressed={view.paper === 'newsprint'}
					onclick={() => onPaper('newsprint')}
				>
					<span class="swatch news" aria-hidden="true"></span>Newsprint
				</button>
			</div>
		</div>

		<div class="group">
			<div class="row">
				<label for="default-zoom">Opening scale</label>
				<output for="default-zoom">{zoomLabel}</output>
			</div>
			<input
				id="default-zoom"
				type="range"
				min="1"
				max="2"
				step="0.25"
				value={view.defaultZoom}
				oninput={(event) => onDefaultZoom(Number(event.currentTarget.value))}
			/>
			<p class="hint">Applied when you open a paper. Page turns keep your live zoom.</p>
		</div>

		<div class="group">
			<label class="switch-row">
				<span>
					<span class="switch-label">Reduce page-turn motion</span>
					<span class="hint">Auto follows your device setting.</span>
				</span>
				<input
					type="checkbox"
					role="switch"
					checked={reduced}
					onchange={(event) => onMotion(event.currentTarget.checked ? 'reduce' : 'auto')}
				/>
				<span class="track" aria-hidden="true"><span class="thumb"></span></span>
			</label>
		</div>

		{#if saveState !== 'idle'}
			<p class="state" class:failed={saveState === 'failed'} role="status">
				{saveState === 'saving'
					? 'Saving…'
					: saveState === 'saved'
						? 'Saved. Your reading preferences follow you.'
						: 'Saved on this device. The server did not take it.'}
			</p>
		{/if}

		<footer>
			<button type="button" class="primary" disabled={isDefault} onclick={onSave}>
				{isDefault ? 'This is your default' : 'Make this my default'}
			</button>
			<button type="button" class="quiet" onclick={onReset}>Reset view</button>
		</footer>
		<p class="footnote">
			Mode, article text size and motion follow you. Paper, article look and opening
			scale stay in this browser until the reader-preference migration lands.
		</p>
	</div>
{/if}

<style>
	.scrim {
		position: fixed;
		inset: 0;
		z-index: 55;
		padding: 0;
		border: 0;
		background: transparent;
		cursor: default;
	}
	/* The notebook's paper panel: same warm surface, same quiet rules. Reading
	   preferences should feel like the desk they belong to, not a dark popover. */
	.sheet {
		--panel-ink: var(--n-fg, #282b2e);
		--panel-muted: var(--n-muted, #60666b);
		--panel-line: var(--n-line, #d4d6d5);
		--panel-fill: var(--n-hover, #282b2e14);
		--panel-accent: var(--n-accent, #36566f);
		--panel-raised: var(--n-soft, #282b2e09);
		position: fixed;
		z-index: 56;
		top: 68px;
		right: 12px;
		width: min(300px, calc(100vw - 24px));
		padding: 16px;
		border-radius: 12px;
		border: 1px solid var(--panel-line);
		background: var(--n-note, #f4f4f1);
		color: var(--panel-ink);
		box-shadow:
			0 18px 44px rgb(33 30 25 / 0.18),
			0 2px 6px rgb(33 30 25 / 0.08);
		font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
		font-size: 12px;
	}
	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 14px;
	}
	h2 {
		margin: 0;
		font-size: 13px;
		font-weight: 650;
		letter-spacing: 0.01em;
	}
	.close {
		width: 26px;
		height: 26px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--panel-muted);
		font-size: 20px;
		line-height: 1;
		cursor: pointer;
	}
	.close:hover {
		background: var(--panel-fill);
		color: var(--panel-ink);
	}
	.group + .group {
		margin-top: 15px;
		padding-top: 14px;
		border-top: 1px solid var(--panel-line);
	}
	.caption {
		margin: 0 0 7px;
		color: var(--panel-muted);
		font-size: 10px;
		font-weight: 650;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		margin-bottom: 8px;
	}
	.row label {
		font-size: 12px;
	}
	.row output {
		color: var(--panel-muted);
		font-size: 11px;
		font-variant-numeric: tabular-nums;
	}
	.segmented {
		display: flex;
		gap: 2px;
		padding: 2px;
		border-radius: 9px;
		border: 1px solid var(--panel-line);
		background: var(--panel-raised);
	}
	.segmented button {
		flex: 1;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
		height: 30px;
		border: 0;
		border-radius: 7px;
		background: transparent;
		color: var(--panel-muted);
		font: 550 12px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.segmented button:hover {
		color: var(--panel-ink);
		background: var(--panel-fill);
	}
	.segmented button[aria-pressed='true'] {
		background: var(--n-bg, #f8f8f6);
		color: var(--panel-accent);
		box-shadow:
			0 1px 2px rgb(33 30 25 / 0.14),
			inset 0 0 0 1px var(--panel-accent);
	}
	.swatch {
		width: 11px;
		height: 11px;
		border-radius: 50%;
		border: 1px solid rgb(0 0 0 / 0.22);
	}
	.swatch.bright {
		background: var(--paper-tone-bright);
	}
	.swatch.news {
		background: var(--paper-tone-newsprint);
	}
	input[type='range'] {
		width: 100%;
		margin: 0;
		accent-color: var(--panel-accent);
	}
	.hint {
		display: block;
		margin: 6px 0 0;
		color: var(--panel-muted);
		font-size: 10.5px;
		line-height: 1.4;
	}
	.switch-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		cursor: pointer;
	}
	.switch-label {
		display: block;
		font-size: 12px;
	}
	.switch-row input {
		position: absolute;
		opacity: 0;
		pointer-events: none;
	}
	.track {
		flex: none;
		position: relative;
		width: 38px;
		height: 22px;
		border-radius: 99px;
		background: color-mix(in srgb, var(--panel-ink) 14%, transparent);
		box-shadow: inset 0 1px 2px rgb(33 30 25 / 0.16);
		transition: background 160ms ease;
	}
	.thumb {
		position: absolute;
		top: 2px;
		left: 2px;
		width: 18px;
		height: 18px;
		border-radius: 50%;
		background: var(--n-bg, #fdfdfb);
		box-shadow: 0 1px 2px rgb(33 30 25 / 0.28);
		transition: transform 160ms cubic-bezier(0.2, 0.8, 0.2, 1);
	}
	.switch-row input:checked + .track {
		background: var(--panel-accent);
	}
	.switch-row input:checked + .track .thumb {
		transform: translateX(16px);
	}
	.switch-row input:focus-visible + .track {
		outline: 2px solid var(--panel-accent);
		outline-offset: 2px;
	}
	.state {
		margin: 12px 0 0;
		padding: 8px 10px;
		border-radius: 8px;
		background: color-mix(in srgb, #4f7d3f 10%, transparent);
		color: #3f6231;
		font-size: 11px;
		line-height: 1.4;
	}
	.state.failed {
		background: color-mix(in srgb, #a3483a 10%, transparent);
		color: #8c3a2d;
	}
	.state:focus {
		outline: none;
	}
	footer {
		display: flex;
		gap: 6px;
		margin-top: 14px;
		padding-top: 13px;
		border-top: 1px solid var(--panel-line);
	}
	footer button {
		flex: 1;
		height: 32px;
		padding: 0 8px;
		border-radius: 8px;
		font: 550 11.5px/1 system-ui, -apple-system, sans-serif;
		cursor: pointer;
	}
	.primary {
		border: 1px solid var(--panel-accent);
		background: var(--n-bg, #f8f8f6);
		color: var(--panel-accent);
	}
	.primary:hover:not(:disabled) {
		background: color-mix(in srgb, var(--panel-accent) 8%, transparent);
	}
	.primary:disabled {
		opacity: 0.45;
		cursor: default;
	}
	.quiet {
		border: 1px solid var(--panel-line);
		background: transparent;
		color: var(--panel-ink);
	}
	.quiet:hover {
		background: var(--panel-fill);
	}
	.footnote {
		margin: 11px 0 0;
		color: var(--panel-muted);
		font-size: 10px;
		line-height: 1.45;
	}
	.sheet :focus-visible {
		outline: 2px solid var(--panel-accent);
		outline-offset: 2px;
	}
	@media (max-width: 1050px) {
		.sheet {
			top: 104px;
		}
	}
	@media (max-width: 600px), (pointer: coarse) {
		.close {
			width: 44px;
			height: 44px;
		}
		.segmented button {
			min-width: 44px;
			height: 44px;
		}
		input[type='range'] {
			height: 44px;
		}
		.switch-row {
			position: relative;
			min-height: 44px;
		}
		.switch-row input {
			width: 44px;
			height: 44px;
		}
		footer button {
			height: 44px;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.track,
		.thumb {
			transition: none;
		}
	}
</style>
