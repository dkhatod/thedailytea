<script lang="ts">
	/**
	 * The "changed in another app" review. Presentational: it shows the two
	 * versions of each changed note and reports the choice. The vault logic lives
	 * in the root; this is the quiet banner that appears while there is a conflict.
	 */
	let { changes, onKeepMine, onTakeTheirs }: {
		changes: { id: string; title: string; content: string; local: string; file: string }[];
		onKeepMine: (id: string) => void;
		onTakeTheirs: (id: string, content: string) => void;
	} = $props();
</script>

{#if changes.length}
	<div class="vault-review" role="region" aria-label="Changed in another app">
		<p><strong>{changes.length}</strong> {changes.length === 1 ? 'note was' : 'notes were'} changed in another app. Pick the version to keep.</p>
		{#each changes as change (change.id)}
			<div class="vault-change">
				<strong>{change.title}</strong>
				<span class="vault-version">In this app: {change.local}</span>
				<span class="vault-version">In the file: {change.file}</span>
				<button onclick={() => onKeepMine(change.id)}>Keep my version</button>
				<button onclick={() => onTakeTheirs(change.id, change.content)}>Use the file’s version</button>
			</div>
		{/each}
	</div>
{/if}
