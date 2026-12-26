<script lang="ts">
	   
                                                                          
                                                                        
                                                                        
                                                                     
                                             
   
                                                                   
                                                                
    
	import { HOUSES, RIDER, houseSVG, isNight, skyFor } from './room';
	import { cx } from './cloth';
	import { snapHour } from './delivery';

	                                                                                      
	type StreetState = 'parked' | 'waiting' | 'off' | 'flat' | 'ride' | 'back';

	let {
		days,
		hour,
		                                                                          
		state: streetState,
		clothKey,
		onToggleDay,
		onHourChange
	}: {
		days: number[];
		hour: number;
		state: StreetState;
		clothKey: string;
		onToggleDay: (day: number) => void;
		onHourChange: (hour: number) => void;
	} = $props();

	const WD = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
	const WDN = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
	const ORDER = [1, 2, 3, 4, 5, 6, 0];

	const hTxt = (h: number): string => {
		const H = Math.floor(h);
		const M = Math.round((h % 1) * 60);
		return `${H % 12 || 12}:${String(M).padStart(2, '0')} ${H >= 12 ? 'pm' : 'am'}`;
	};

	                                                                                        
	function nextDayPos(ds: readonly number[], h: number): number {
		if (!ds.length) return -1;
		const n = new Date();
		const hh = Math.floor(h);
		const mm = Math.round((h % 1) * 60);
		for (let i = 0; i < 8; i++) {
			const d = new Date(n);
			d.setDate(n.getDate() + i);
			d.setHours(hh, mm, 0, 0);
			if (ds.includes(d.getDay()) && d > n) return (d.getDay() + 6) % 7;
		}
		return -1;
	}

	const sky = $derived(skyFor(hour));
	const night = $derived(isNight(hour));
	const orbX = $derived((hour / 24) * 100);
	const orbY = $derived(30 - Math.sin((Math.PI * hour) / 24) * 22);
	const riderP = $derived.by(() => {
		const pos = nextDayPos(days, hour);
		return pos < 0 ? -0.35 : pos;
	});

	                                                     
	let streetEl = $state<HTMLDivElement | null>(null);
	let dragging = $state(false);
	let dragX0 = 0;
	let dragH0 = 0;

	function onOrbPointerDown(e: PointerEvent): void {
		const orb = e.currentTarget as HTMLElement;
		orb.setPointerCapture(e.pointerId);
		dragX0 = e.clientX;
		dragH0 = hour;
		dragging = true;
		e.preventDefault();
	}

	function onOrbPointerMove(e: PointerEvent): void {
		if (!dragging || !streetEl) return;
		const w = streetEl.getBoundingClientRect().width;
		if (!w) return;
		onHourChange(snapHour(dragH0 + ((e.clientX - dragX0) / w) * 24));
	}

	function onOrbPointerEnd(e: PointerEvent): void {
		if (!dragging) return;
		dragging = false;
		try {
			(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
		} catch {
			                          
		}
	}

	                                                                   
	const KEY_MINUTES: Record<string, number> = {
		ArrowLeft: -15,
		ArrowDown: -15,
		ArrowRight: 15,
		ArrowUp: 15,
		PageUp: 60,
		PageDown: -60
	};

	function onOrbKeydown(e: KeyboardEvent): void {
		const step = KEY_MINUTES[e.key];
		if (step === undefined) return;
		e.preventDefault();
		const mins = Math.max(0, Math.min(1425, Math.round(hour * 60) + step));
		onHourChange(snapHour(mins / 60));
	}
</script>

<div
	bind:this={streetEl}
	class="street"
	data-state={streetState}
	data-night={night ? 1 : 0}
	style="--sky1:{sky[0]};--sky2:{sky[1]};{cx(clothKey)}"
>
	<svg class="hills" viewBox="0 0 400 60" preserveAspectRatio="none" aria-hidden="true">
		<path d="M0 60V34C40 14 80 30 130 22s90 10 140 0 90-12 130 6v28z" />
		<path d="M0 60V46c50-14 100-4 160-8s150-6 240 4v18z" />
	</svg>
	<i
		class="orb {night ? 'moon' : 'sun'}{dragging ? ' held' : ''}"
		style="left:{orbX}%;top:{orbY}%"
		tabindex="0"
		role="slider"
		aria-label="Delivery time"
		aria-valuemin="0"
		aria-valuemax="1425"
		aria-valuenow={Math.round(hour * 60)}
		aria-valuetext={hTxt(hour)}
		title="Drag to set the time  ← →"
		onpointerdown={onOrbPointerDown}
		onpointermove={onOrbPointerMove}
		onpointerup={onOrbPointerEnd}
		onpointercancel={onOrbPointerEnd}
		onkeydown={onOrbKeydown}
	></i>
	<div class="row7" role="group" aria-label="Delivery days">
		{#each ORDER as day, k (day)}
			{@const on = days.includes(day)}
			<button
				type="button"
				class="hse"
				data-day={day}
				aria-pressed={on}
				aria-label={WDN[day]}
				onclick={() => onToggleDay(day)}
			>
				{@html houseSVG(HOUSES[k], on)}
				<span class="hl">{WD[day]}</span>
			</button>
		{/each}
	</div>
	<div class="road" aria-hidden="true"></div>
	<div class="rider" style="--p:{riderP}" aria-hidden="true">{@html RIDER}</div>
</div>
