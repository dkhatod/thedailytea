<script lang="ts">
	                                                              
	import { IC } from './icons';

	interface Props {
		count: number;
		allEssential: boolean;
		onClear: () => void;
		onMove: (anchor: HTMLElement) => void;
		onEssential: () => void;
		onLabel: (anchor: HTMLElement) => void;
		onRemove: () => void;
	}

	let { count, allEssential, onClear, onMove, onEssential, onLabel, onRemove }: Props = $props();
</script>

<div class="bulk" role="toolbar" aria-label="Selected sources">
	<span class="bn" aria-live="polite">{count} selected</span>
	<button class="bx" aria-label="Clear selection" title="Clear (Esc)" onclick={onClear}>{@html IC.x}</button>
	<i class="bsep"></i>
	<button class="bb" title="Move to a section (M)" onclick={(e) => onMove(e.currentTarget)}>{@html IC.move}<span>Move</span></button>
	<button class="bb" aria-pressed={allEssential} title="{allEssential ? 'Take off Essential' : 'Make Essential'} (E)" onclick={onEssential}>{@html IC.ribbon}<span>Essential</span></button>
	<button class="bb" title="Add a label" onclick={(e) => onLabel(e.currentTarget)}>{@html IC.tag}<span>Label</span></button>
	<button class="bb danger" title="Remove from this paper" onclick={onRemove}>{@html IC.trash}<span>Remove</span></button>
</div>
