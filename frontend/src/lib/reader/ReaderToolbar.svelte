<script lang="ts">
	/**
	 * The reader's only chrome (docs/reader-design.md §8).
	 *
	 * Frequent controls are icons and stay visible: zoom and text size are what a
	 * reader changes mid-page. Pages, the turn animation and the default live
	 * behind one button, because they are set once.
	 */
	import type { ReaderSettings } from './settings';
	import type { ContentsSection } from './contents';

	interface Props {
		settings: ReaderSettings;
		/** "B1–C1" for a spread, "D1" for one page, "Shelf" at the shelf. */
		rangeLabel: string;
		/** True when the live view already matches the saved default. */
		isDefault: boolean;
		contents: ContentsSection[];
		onZoom: (direction: -1 | 1) => void;
		onPace: (pace: ReaderSettings['pace']) => void;
		onPages: (pages: 1 | 2) => void;
		onTurn: (turn: ReaderSettings['turn']) => void;
		onSave: () => void;
		saveState?: 'idle' | 'saving' | 'saved' | 'failed';
		onReset: () => void;
		onJump: (page: string) => void;
		/** Every page of the paper, left to right, as the mockup's bar shows them. */
		pageKeys: string[];
		/** The pages of the open group, so a spread lights both of its tabs. */
		activeKeys: string[];
	}

	let {
		settings,
		rangeLabel,
		isDefault,
		contents,
		onZoom,
		onPace,
		onPages,
		onTurn,
		onSave,
		onReset,
		onJump,
		pageKeys = [],
		activeKeys = [],
		saveState = 'idle'
	}: Props = $props();

	let contentsOpen = $state(false);
	let moreOpen = $state(false);

	const tool = 'font-label rounded-sm px-2 py-1 text-[13px] hover:bg-white/10';
	const tab =
		'font-label rounded-sm border border-white/25 px-2 py-0.5 text-[10px] tracking-[0.12em] uppercase hover:border-white/60 aria-pressed:bg-(--paper) aria-pressed:text-(--ink) aria-pressed:border-(--paper)';
	const pill =
		'font-label rounded-sm border border-(--rule) px-2 py-1 text-[11px] tracking-[0.1em] uppercase aria-pressed:bg-(--ink) aria-pressed:text-(--paper) disabled:opacity-50';
</script>

<div
	class="reader-toolbar pointer-events-auto flex items-center gap-1"
	style="--panel: color-mix(in srgb, var(--ink) 92%, white)"
>
	<div class="relative">
		<button
			type="button"
			class="font-label flex items-center gap-2 rounded-sm px-2 py-1 text-[11px] tracking-[0.18em] uppercase hover:bg-white/10"
			aria-expanded={contentsOpen}
			onclick={() => (contentsOpen = !contentsOpen)}
		>
			<span class="font-bold">{rangeLabel}</span><span aria-hidden="true">▾</span>
		</button>
		{#if contentsOpen}
			<div
				class="absolute top-full left-0 z-20 mt-1 max-h-[70vh] w-[min(28rem,80vw)] overflow-auto border border-white/15 p-3 shadow-xl" style="background: var(--panel)"
			>
				<p class="font-label mb-2 text-[10px] tracking-[0.22em] text-white/55 uppercase">
					In this paper
				</p>
				{#each contents as section (section.sectionKey)}
					<p class="font-label mt-2 text-[10px] tracking-[0.2em] uppercase">
						{section.letter} · {section.sectionKey}
					</p>
					<ul>
						{#each section.entries as entry (entry.key)}
							<li>
								<button
									type="button"
									class="block w-full py-0.5 text-left text-[13px] leading-snug hover:underline"
									onclick={() => {
										contentsOpen = false;
										onJump(entry.page);
									}}
								>
									{entry.title}
									<span class="text-(--muted)">{entry.page}</span>
								</button>
							</li>
						{/each}
					</ul>
				{/each}
			</div>
		{/if}
	</div>

	{#if pageKeys.length > 0}
		<span class="mx-1 flex gap-1" aria-label="Pages">
			{#each pageKeys as key (key)}
				<button
					type="button"
					class="tab"
					aria-pressed={activeKeys.includes(key)}
					onclick={() => onJump(key)}
				>
					{key}
				</button>
			{/each}
		</span>
	{/if}

	<span class="mx-1 h-4 w-px bg-white/25" aria-hidden="true"></span>

	<button type="button" class={tool} aria-label="Zoom out" onclick={() => onZoom(-1)}>−</button>
	<button type="button" class={tool} aria-label="Zoom in" onclick={() => onZoom(1)}>+</button>

	<div class="relative ml-auto">
		<button
			type="button"
			class={tool}
			aria-label="More reading settings"
			aria-expanded={moreOpen}
			onclick={() => (moreOpen = !moreOpen)}
		>
			⋯
		</button>
		{#if moreOpen}
			<div
				class="absolute top-full right-0 z-20 mt-1 w-64 border border-white/15 p-3 text-[13px] shadow-xl" style="background: var(--panel)"
			>
				<p class="font-label mb-1 text-[10px] tracking-[0.22em] text-white/55 uppercase">Pace</p>
				<div class="mb-3 flex gap-1">
					{#each [['paper', 'Newspaper'], ['magazine', 'Magazine']] as [value, label] (value)}
						<button
							type="button"
							class={pill}
							aria-pressed={settings.pace === value}
							onclick={() => onPace(value as ReaderSettings['pace'])}
						>
							{label}
						</button>
					{/each}
				</div>
				<p class="font-label mb-1 text-[10px] tracking-[0.22em] text-white/55 uppercase">Pages</p>
				<div class="mb-3 flex gap-1">
					{#each [1, 2] as count (count)}
						<button
							type="button"
							class={pill}
							aria-pressed={settings.pages === count}
							onclick={() => onPages(count as 1 | 2)}
						>
							{count} {count === 1 ? 'page' : 'pages'}
						</button>
					{/each}
				</div>
				{#if settings.pace === 'magazine' && settings.pages === 2}
					<!-- Turning a page means flipping a spread in place. With one
					     page per stop, or in newspaper pace, the reader moves
					     across the paper instead, so the choice means nothing. -->
					<label class="mb-3 flex items-center gap-2">
						<input
							type="checkbox"
							checked={settings.turn === 'slide'}
							onchange={(event) => onTurn(event.currentTarget.checked ? 'slide' : 'none')}
						/>
						Turn the page
					</label>
				{/if}
				{#if saveState !== 'idle'}
					<p class="mb-2 text-[11px] text-(--muted)">
						{saveState === 'saving'
							? 'Saving…'
							: saveState === 'saved'
								? 'Saved. It follows you to your other devices.'
								: 'Saved on this device. The server did not take it.'}
					</p>
				{/if}
				<div class="flex gap-1 border-t border-(--rule) pt-2">
					<button type="button" class={pill} disabled={isDefault} onclick={onSave}>
						{isDefault ? 'This is your default' : 'Make this my default'}
					</button>
					<button type="button" class={pill} onclick={onReset}>Reset</button>
				</div>
			</div>
		{/if}
	</div>
</div>
