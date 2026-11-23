<script lang="ts">
	import ArticleReader from './ArticleReader.svelte';
	import type { ReaderState } from './state.svelte';
	import { muteWheel } from './input';
	import { writeReadingContext } from '../notes/readingContext';

	let { reader, notebookHref }: { reader: ReaderState; notebookHref: string } = $props();
</script>

{#if reader.openItem}
	<div class="article-screen">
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
					writeReadingContext(sessionStorage, { path: location.pathname, itemId: item.itemId, versionId: item.itemVersionId });
				} catch { /* Storage is optional. */ }
			}}
			onDelete={(id) => reader.deleteMark(id)}
		/>
	</div>
{/if}

<style>
	@media print {
		.article-screen { display: none; }
	}
</style>
