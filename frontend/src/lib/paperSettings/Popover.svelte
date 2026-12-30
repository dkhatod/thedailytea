<script lang="ts">
	   
                                                                  
                                                                   
                                                                     
                                                               
                                                                     
                                                             
    
	import type { Snippet } from 'svelte';

	interface Props {
		open: boolean;
		anchorEl: HTMLElement | null;
		label: string;
		width?: string;
		scrim?: boolean;
		sheet?: boolean;
		onClose: () => void;
		children: Snippet;
	}

	let { open, anchorEl, label, width, scrim = true, sheet = false, onClose, children }: Props = $props();

	let popEl = $state<HTMLDivElement | null>(null);
	let left = $state(8);
	let top = $state(8);
	let origin = $state('top left');
	let lastFocus: HTMLElement | null = null;

	function place() {
		if (!open || !popEl || !anchorEl) return;
		if (window.matchMedia('(max-width: 720px)').matches) return;                                 
		const r = anchorEl.getBoundingClientRect();
		const w = popEl.offsetWidth;
		const h = popEl.offsetHeight;
		left = Math.min(Math.max(8, r.left), window.innerWidth - w - 8);
		top = r.bottom + 6;
		origin = 'top left';
		if (top + h > window.innerHeight - 8) {
			top = Math.max(8, r.top - h - 6);
			origin = 'bottom left';
		}
		if (left + w > window.innerWidth - 8) origin = origin.replace('left', 'right');
		                                                                           
		requestAnimationFrame(() => {
			const r2 = popEl?.getBoundingClientRect();
			if (r2 && r2.right > window.innerWidth - 8) left = Math.max(8, left - (r2.right - (window.innerWidth - 8)));
		});
	}

	let wasOpen = false;
	$effect(() => {
		if (open && !wasOpen) {
			wasOpen = true;
			lastFocus = document.activeElement as HTMLElement | null;
			                                                               
			                                                      
			place();
			const first = popEl?.querySelector<HTMLElement>(
				'input, button:not([disabled]), select, [tabindex="0"]'
			);
			first?.focus({ preventScroll: true });
		} else if (!open && wasOpen) {
			wasOpen = false;
			const focusable = anchorEl?.matches('a[href],button,input,select,textarea,[tabindex]') ?? false;
			const back = focusable ? anchorEl : lastFocus;
			if (back && document.contains(back)) back.focus({ preventScroll: true });
		}
	});
	$effect(() => {
		if (!open) return;
		const onResize = () => place();
		window.addEventListener('resize', onResize);
		return () => window.removeEventListener('resize', onResize);
	});

	function onKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			e.preventDefault();
			onClose();
		} else if (e.key === 'Tab' && popEl) {
			const f = [...popEl.querySelectorAll<HTMLElement>('button:not([disabled]),input,select,[tabindex="0"]')]
				.filter((x) => x.offsetParent !== null);
			if (!f.length) return;
			const a = f[0];
			const z = f[f.length - 1];
			if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
			else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
		}
	}
</script>

{#if open}
	<div class="layer on" role="presentation" onkeydown={onKeydown}>
		{#if scrim}
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<div class="scrim" role="presentation" onclick={onClose}></div>
		{:else}
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<div
				role="presentation"
			style="position:absolute;inset:0"
				onmousedown={(e) => { if (e.target === e.currentTarget) onClose(); }}
			></div>
		{/if}
		<div
			bind:this={popEl}
			class="pop picker"
			class:sheet
			role="dialog"
			aria-label={label}
			style="left:{left}px;top:{top}px;transform-origin:{origin}{width ? `;width:${width}` : ''}"
		>
			{@render children()}
		</div>
	</div>
{/if}
