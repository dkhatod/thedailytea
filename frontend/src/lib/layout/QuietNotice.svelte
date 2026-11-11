<script lang="ts">
	/**
	 * The sections that printed nothing (TASK-DK0102).
	 *
	 * A quiet section spends no paper, so the reader learns it was quiet here
	 * instead: on screen only. Without this, a section that printed nothing and
	 * a section that broke look the same. The sentence is the section's own
	 * `empty` copy, so a paper can say it in its own voice.
	 */
	import type { QuietSection } from './types';

	interface Props {
		quiet: QuietSection[];
	}

	let { quiet }: Props = $props();
</script>

{#if quiet.length > 0}
	<aside class="quiet" aria-label="Quiet sections">
		<p class="label">Quiet today</p>
		<ul>
			{#each quiet as section (section.key)}
				<li>
					<span class="title">{section.title}</span>
					<span class="sentence">{section.empty}</span>
				</li>
			{/each}
		</ul>
	</aside>
{/if}

<style>
	.quiet {
		margin-bottom: 18px;
		padding-bottom: 12px;
		border-bottom: 1px solid var(--rule);
	}
	.label {
		margin: 0 0 4px;
		color: var(--muted);
		font-family: var(--font-label, inherit);
		font-size: 10px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	ul {
		margin: 0;
		padding: 0;
		list-style: none;
	}
	li {
		font-size: 13px;
		line-height: 1.5;
	}
	.title {
		font-weight: 600;
	}
	.title::after {
		content: ': ';
	}
	.sentence {
		color: var(--muted);
	}
	/* No ink: the notice exists so the reader knows, not to use paper. */
	@media print {
		.quiet {
			display: none;
		}
	}
</style>
