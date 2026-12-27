<script lang="ts">
	   
                                                                   
                                                                     
                                                                       
                                                                  
    
	import { cx } from './cloth';
	import { IC } from './icons';
	import { TERMS } from './terms';
	import { vigSVG } from './room';
	import type { Snippet } from 'svelte';

	interface Props {
		kick: string;
		title: string;
		clothKey: string;
		vigKey: string;
		                                                                   
		sourcesText: string;
		todo?: number;
		essential?: number;
		                                                                   
		showActions: boolean;
		onSettings: (anchor: HTMLElement) => void;
		children?: Snippet;
	}

	let {
		kick, title, clothKey, vigKey, sourcesText, todo = 0, essential = 0,
		showActions, onSettings, children
	}: Props = $props();
</script>

<div class="bandwrap">
	<div class="bandclip">
		<div class="band" style={cx(clothKey)}>
			{#key vigKey}
				<div class="vig swap" aria-hidden="true">{@html vigSVG(vigKey)}</div>
			{/key}
			<div class="band-in">
				<div class="band-t">
					<span class="kick">{kick}</span>
					<h2 class="crumbs">{title}</h2>
				</div>
				{#if showActions}
					<div class="bandacts">
						<button
							class="clothbtn"
							style={cx(clothKey)}
							aria-label="{TERMS.shelfSettings} for {title}"
							title="{TERMS.shelfSettings} — smart rules, header color, room"
							onclick={(e) => onSettings(e.currentTarget)}
						>
							<svg class="i" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="2.2"/><path d="M8 1.8v2M8 12.2v2M1.8 8h2M12.2 8h2M3.6 3.6l1.4 1.4M11 11l1.4 1.4M12.4 3.6 11 5M5 11l-1.4 1.4"/></svg>
							<span>{TERMS.shelfSettings}</span>
						</button>
					</div>
				{/if}
			</div>
			<div class="folio">
				<span><b>{sourcesText}</b> source{sourcesText === '1' ? '' : 's'}</span>
				{#if todo > 0}<span><b>{todo}</b> need{todo === 1 ? 's' : ''} you</span>{/if}
				{#if essential > 0}<span><i class="ribbon-big"></i><b>{essential}</b> Essential</span>{/if}
				{@render children?.()}
			</div>
		</div>
	</div>
</div>
