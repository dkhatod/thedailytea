<script lang="ts">
	   
                                                                       
                                                                     
                                                                  
   
                                                                      
                                                                   
                                                                      
                                                        
    
	import { onDestroy, untrack } from 'svelte';

	import StreetScene from './StreetScene.svelte';
	import { hourToTime, nextDelivery, saysLine, snapHour, timeToHour } from './delivery';

	let {
		paperName,
		initialDays,
		initialTime,
		timezone,
		clothKey,
		onSave,
		onDirtyChange,
		bare = false
	}: {
		paperName: string;
		initialDays: number[];
		initialTime: string;
		timezone: string;
		clothKey: string;
		onSave: (days: number[], time: string) => Promise<boolean>;
		                                                                                              
		onDirtyChange?: (dirty: boolean) => void;
		                                                                            
		bare?: boolean;
	} = $props();

	const WD = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
	const ORDER = [1, 2, 3, 4, 5, 6, 0];
	const slug = untrack(() =>
		paperName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
	);

	const fmtTime = (t: string): string => {
		const [H, M] = t.split(':').map(Number);
		return `${H % 12 || 12}:${String(M).padStart(2, '0')} ${H >= 12 ? 'pm' : 'am'}`;
	};
	const sameDays = (a: readonly number[], b: readonly number[]): boolean =>
		[...a].sort((x, y) => x - y).join() === [...b].sort((x, y) => x - y).join();

	let baseline = $state(untrack(() => ({ days: [...initialDays], time: initialTime })));
	let draftDays = $state<number[]>(untrack(() => [...initialDays]));
	let draftTime = $state(untrack(() => initialTime));
	let saving = $state(false);
	let saveErr = $state(false);
	let savedVisible = $state(false);
	let ridePhase = $state<'ride' | 'back' | null>(null);

	const dirty = $derived(draftTime !== baseline.time || !sameDays(draftDays, baseline.days));
	const streetState = $derived(
		saveErr
			? 'flat'
			: !draftDays.length
				? 'off'
				: dirty
					? 'waiting'
					: (ridePhase ?? 'parked')
	);
	const draftHour = $derived(timeToHour(draftTime));
	const next = $derived(nextDelivery(draftDays, draftTime));
	const savedNext = $derived(nextDelivery(baseline.days, baseline.time));
	const savedDays = $derived(ORDER.filter((d) => baseline.days.includes(d)));
	const says = $derived(saysLine(draftDays, draftTime));

	                                                                       
	                                                                     
	                                                         
	$effect(() => {
		const d = dirty;
		untrack(() => onDirtyChange?.(d));
	});

	                                                                      
	const timers = new Set<ReturnType<typeof setTimeout>>();
	function after(ms: number, fn: () => void): void {
		const t = setTimeout(() => {
			timers.delete(t);
			fn();
		}, ms);
		timers.add(t);
	}
	onDestroy(() => {
		for (const t of timers) clearTimeout(t);
		timers.clear();
	});

	                           
	function toggleDay(day: number): void {
		draftDays = draftDays.includes(day)
			? draftDays.filter((d) => d !== day)
			: [...draftDays, day];
	}

	function setHour(h: number): void {
		const t = hourToTime(snapHour(h));
		if (t !== draftTime) draftTime = t;
	}

	function setDraftTime(h12: number, mins: number, pm: boolean): void {
		draftTime = `${String((h12 % 12) + (pm ? 12 : 0)).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
	}

	const timeParts = $derived.by(() => {
		const [H, M] = draftTime.split(':').map(Number);
		return {
			h12: H % 12 || 12,
			mins: M,
			pm: H >= 12,
			options: [...new Set([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, M])].sort(
				(a, b) => a - b
			)
		};
	});

	function onHourSelect(e: Event): void {
		setDraftTime(Number((e.currentTarget as HTMLSelectElement).value), timeParts.mins, timeParts.pm);
	}
	function onMinsSelect(e: Event): void {
		setDraftTime(timeParts.h12, Number((e.currentTarget as HTMLSelectElement).value), timeParts.pm);
	}

	                                                  
	async function doSave(): Promise<void> {
		if (saving || !draftDays.length) return;
		saving = true;
		saveErr = false;
		savedVisible = false;
		let ok = false;
		try {
			ok = await onSave([...draftDays], draftTime);
		} catch {
			ok = false;
		}
		saving = false;
		if (!ok) {
			saveErr = true;
			return;
		}
		baseline = { days: [...draftDays], time: draftTime };
		savedVisible = true;
		after(4000, () => (savedVisible = false));
		                                                                         
		ridePhase = 'ride';
		after(1000, () => (ridePhase = 'back'));
		after(1700, () => (ridePhase = null));
	}

	function discard(): void {
		draftDays = [...baseline.days];
		draftTime = baseline.time;
		saveErr = false;
		ridePhase = null;
	}
</script>

<div class={bare ? 'ps-delivery-bare' : 'formpane wide'} style={bare ? undefined : 'flex:1'}>
	<StreetScene
		days={draftDays}
		hour={draftHour}
		state={streetState}
		{clothKey}
		onToggleDay={toggleDay}
		onHourChange={setHour}
	/>
	{#if !bare}
		<div>
			<h2>When {paperName} arrives</h2>
			<p class="says">{says}</p>
			<p class="note">
				Tap a house to turn its day on or off. Drag the sun, or use the boxes, to choose the time.
			</p>
		</div>
	{/if}
	<div class="pair">
		<div>
			<label
				for="psd-{slug}-hour"
				style="font:600 .875rem var(--sans);display:block;margin-bottom:.625rem">Time</label
			>
			<div style="display:flex;gap:.875rem;align-items:center;flex-wrap:wrap">
				<div class="timepick" role="group" aria-label="Delivery time">
					<select
						id="psd-{slug}-hour"
						aria-label="Hour"
						value={timeParts.h12}
						onchange={onHourSelect}
					>
						{#each Array.from({ length: 12 }, (_, i) => i + 1) as v (v)}
							<option value={v}>{v}</option>
						{/each}
					</select>
					<b aria-hidden="true">:</b>
					<select aria-label="Minutes" value={timeParts.mins} onchange={onMinsSelect}>
						{#each timeParts.options as v (v)}
							<option value={v}>{String(v).padStart(2, '0')}</option>
						{/each}
					</select>
					<span class="seg" role="group" aria-label="Morning or evening">
						<button
							type="button"
							aria-pressed={!timeParts.pm}
							onclick={() => setDraftTime(timeParts.h12, timeParts.mins, false)}>am</button
						>
						<button
							type="button"
							aria-pressed={timeParts.pm}
							onclick={() => setDraftTime(timeParts.h12, timeParts.mins, true)}>pm</button
						>
					</span>
				</div>
				<span class="note">Your time zone: {timezone}</span>
			</div>
		</div>
		<div class="nextcard" aria-live="polite">
			<span class="note">{dirty ? 'With these changes' : 'Next paper'}</span>
			{#if next}
				<b>{next.text}</b>
				<span class="note">{next.rel}. It may arrive a few minutes later.</span>
			{:else}
				<b>No paper will be prepared</b>
				<span class="note">Pick at least one day.</span>
			{/if}
			{#if dirty && savedNext}
				<span class="note">Now: {savedNext.text}</span>
			{/if}
		</div>
	</div>
	{#if !bare && savedDays.length}
		<section class="marks" aria-label="On your days">
			<h3>On your days</h3>
			<ol>
				{#each savedDays as day, k (day)}
					<li style="--tilt:{((k * 3 + 2) % 9) - 4}deg">
						<span class="pm" aria-hidden="true"><b>{WD[day]}</b></span>
						<span class="pt"><b>{fmtTime(baseline.time)}</b></span>
					</li>
				{/each}
			</ol>
		</section>
	{/if}
	{#if saveErr}
		<div class="errbar" role="alert">
			<span style="flex:1"><b>Couldn’t save.</b> Your changes are still here.</span>
			<button type="button" class="btn" onclick={() => void doSave()}>Try again</button>
		</div>
	{/if}
	{#if !dirty && savedVisible}
		<div class="note"><span class="inkline sweep">Saved.</span></div>
	{/if}
</div>
{#if dirty}
	<div class="savebar">
		<span class="grow"
			><b>Unsaved changes.</b> {paperName} keeps its old schedule until you save.</span
		>
		<button type="button" class="btn quiet" onclick={discard}>Discard</button>
		<button
			type="button"
			class="btn primary"
			disabled={!draftDays.length || saving}
			onclick={() => void doSave()}>{saving ? 'Saving…' : 'Save'}</button
		>
	</div>
{/if}
