<script lang="ts">
	import { appearance } from './appearance';
	import type { TimePreference } from './solar';

	const owner = appearance();
</script>

<div class="appearance-setting">
	<label for="appearance">Appearance</label>
	<select id="appearance" value={owner?.state.value ?? 'auto'} disabled={!owner?.state.ready} onchange={(event) => owner?.select(event.currentTarget.value as TimePreference)}>
		<option value="auto">Auto</option>
		<option value="day">Day</option>
		<option value="night">Night</option>
	</select>
	<p class="hint">Auto follows sunrise and sunset at your saved weather location. Without one, it uses 6 a.m. to 6 p.m. on this device.</p>
	{#if owner?.state.busy}<p role="status">Saving appearance…</p>{/if}
	{#if owner?.state.error}
		<p role="alert">{owner.state.error}</p>
		<button type="button" onclick={() => owner.refresh()}>Retry</button>
	{/if}
	{#if owner?.state.candidate}
		<p>This browser has a previous appearance choice. Use it for this account?</p>
		<button type="button" disabled={!owner.state.ready || owner.state.busy} onclick={() => owner.migrate(true)}>Use previous choice</button>
		<button type="button" disabled={!owner.state.ready || owner.state.busy} onclick={() => owner.migrate(false)}>Keep Auto</button>
	{/if}
</div>

<style>
	label { display: block; font-family: var(--font-label); font-size: 13px; font-weight: 600; margin-bottom: 6px; }
	select { display: block; width: 100%; max-width: 20rem; padding: 10px; border: 1px solid var(--rule); background: var(--paper); color: var(--ink); font: 16px var(--font-label); }
	.hint { font-size: 13px; color: var(--muted); margin-top: 8px; }
	button { margin: 8px 8px 0 0; padding: 8px 12px; border: 1px solid var(--ink); background: transparent; color: var(--ink); cursor: pointer; }
</style>
