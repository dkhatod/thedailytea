<script lang="ts">
	import ArticleReader from './ArticleReader.svelte';
	import type { ReaderState } from './state.svelte';
	import { muteWheel } from './input';
	import { writeReadingContext } from '../notes/readingContext';

	let { reader, notebookHref }: { reader: ReaderState; notebookHref: string } = $props();
	let stateBack = $state<HTMLButtonElement | null>(null);

	$effect(() => {
		if (reader.articleLoad === 'ready' || !stateBack) return;
		if (document.activeElement !== stateBack) stateBack.focus();
	});
</script>

<svelte:window onkeydown={(event) => {
	if (reader.articleLoad === 'ready' || event.key !== 'Escape') return;
	event.preventDefault();
	void reader.closeArticle();
}} />

{#if reader.openItem}
	<div class="article-screen">
		{#if reader.articleLoad !== 'ready'}
			<div
				class="article-state"
				role="dialog"
				tabindex="-1"
				aria-modal="true"
				aria-label={reader.openItem?.title ?? 'Saved article'}
			>
				<div role="status" aria-live="polite">
					<p class="state-heading">
						{reader.articleLoad === 'loading' ? 'Opening the saved article…' : "This saved article isn't available right now."}
					</p>
					<p class="state-note">
						{reader.articleLoad === 'loading' ? 'The version saved with this edition.' : 'Nothing newer was opened in its place.'}
					</p>
				</div>
				<button
					bind:this={stateBack}
					class="state-back"
					type="button"
					onclick={() => void reader.closeArticle()}
				>Back to the paper</button>
			</div>
		{:else}
			<ArticleReader
				anchoredComments
				item={reader.openItem}
				marks={reader.marks}
				textSize={reader.settings.textSize}
				theme={reader.view.articleTheme}
				font={reader.view.articleFont}
				timezone={reader.edition.timezone}
				onClose={() => void reader.closeArticle()}
				onWheelBack={() => muteWheel(reader)}
				notice={reader.returnNotice}
				focusPassage={reader.returnPassage}
				onDepth={(depth) => reader.noteDepth(depth)}
				onDismiss={() => {
					const item = reader.openItem;
					if (item?.itemId) reader.dismiss(item.itemId);
				}}
				onTextSize={(direction) => reader.setTextSize(direction)}
				onTheme={(theme) => reader.setTheme(theme)}
				onFont={(font) => reader.setFont(font)}
				onCreate={(mark) => reader.createMark(mark)}
				onNote={(id, note) => reader.noteMark(id, note)}
				{notebookHref}
				onNotebook={() => {
					const item = reader.openItem;
					if (!item?.itemId || !item.itemVersionId) return;
					try {
						const passage = reader.lastPassage?.versionId === item.itemVersionId ? { blockIndex: reader.lastPassage.blockIndex, startOffset: reader.lastPassage.startOffset, endOffset: reader.lastPassage.endOffset } : undefined;
						writeReadingContext(sessionStorage, { path: location.pathname, itemId: item.itemId, versionId: item.itemVersionId, ...(passage ? { passage } : {}) });
					} catch { /* Storage is optional. */ }
				}}
				onDelete={(id) => reader.deleteMark(id)}
			/>
		{/if}
	</div>
{/if}

<style>
	.article-state {
		max-width: 34rem;
		margin: min(12vh, 7rem) auto;
		padding: 1.5rem;
		text-align: center;
		font-family: var(--font-label, ui-sans-serif, system-ui, sans-serif);
		color: #211e19;
	}
	.state-heading { margin: 0; font-size: 1.0625rem; font-weight: 650; }
	.state-note { margin: 0.5rem 0 0; font-size: 0.875rem; color: #6f665a; }
	.state-back {
		margin-top: 1.25rem;
		padding: 0.5rem 0.9rem;
		border: 1px solid #ded7c8;
		border-radius: 999px;
		background: #fbfaf7;
		color: inherit;
		cursor: pointer;
		font: inherit;
		font-size: 0.875rem;
	}
	.state-back:focus-visible { outline: 2px solid #a2702a; outline-offset: 3px; }
	@media print {
		.article-screen { display: none; }
	}
</style>
