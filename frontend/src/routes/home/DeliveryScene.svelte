<script lang="ts">
	import { onMount } from 'svelte';
	import type { WeatherTheme } from '../../lib/weather/weather';
	import './DeliveryScene.css';

	let { theme = 'neutral', date = '', onstart, oncomplete }: {
		theme?: WeatherTheme;
		date?: string;
		onstart?: () => void;
		oncomplete?: () => void;
	} = $props();
	let playing = $state(false);
	let fading = $state(false);
	let today = $state('');
	let displayDate = $derived(date || today);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let completed = false;
	let disposed = false;

	function complete() {
		if (completed || disposed) return;
		completed = true;
		clearTimeout(timer);
		playing = false;
		oncomplete?.();
	}

	function fadeOut() {
		if (!playing || fading || completed) return;
		clearTimeout(timer);
		fading = true;
		timer = setTimeout(complete, 700);
	}

	onMount(() => {
		const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
		if (motion.matches) {
			complete();
			return;
		}
		today = new Intl.DateTimeFormat(undefined, { dateStyle: 'full' }).format(new Date());
		playing = true;
		onstart?.();
		timer = setTimeout(fadeOut, 4700);
		function motionChanged(event: MediaQueryListEvent) {
			if (event.matches) complete();
		}
		motion.addEventListener('change', motionChanged);
		return () => {
			disposed = true;
			clearTimeout(timer);
			motion.removeEventListener('change', motionChanged);
		};
	});
</script>

<svelte:window onkeydown={(event) => {
	if (!playing) return;
	if (event.key === 'Escape') fadeOut();
	if (event.key === 'Tab') {
		event.preventDefault();
		document.querySelector<HTMLButtonElement>('.delivery-scene .skip')?.focus();
	}
}} />

<div class="delivery-scene" class:play={playing} class:done={fading} data-wx={theme} role="dialog" aria-modal={playing ? "true" : undefined} aria-hidden={!playing} aria-label="Today's delivery">
  <button class="skip" type="button" onclick={fadeOut}>Skip →</button>
  <div class="sun" aria-hidden="true"></div>
  <svg class="skyline" viewBox="0 0 1200 120" preserveAspectRatio="none" aria-hidden="true"><path fill="#2a1a10" d="M0 120V80h60V50l30-26 30 26v30h50V60h70V90h40V40l20-16 20 16v50h80V70h60V50l36-28 36 28v20h60V84h90V56h50l30-22 30 22v28h70V74h80V44l26-22 26 22v40h70V90h90V64h60l30-24 30 24v26h70V80h60V120Z"/></svg>
  <div class="bolt" aria-hidden="true"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><path d="M60 0L40 38H56L34 100L72 46H54L74 0Z" fill="#fff9d6"/></svg></div>
  <div class="fogs" aria-hidden="true"><i></i><i></i></div>
  <svg class="drifts" viewBox="0 0 1200 160" preserveAspectRatio="none" aria-hidden="true"><path fill="#fff" stroke="#c9d5e0" stroke-width="2" d="M0 160V96Q80 44 190 84T400 74Q520 44 640 88T860 70Q980 40 1100 84T1200 74V160Z"/></svg>
  <div class="cleared" aria-hidden="true"></div>
  <div class="flood" aria-hidden="true"><i></i><i></i></div>
  <div class="heat" aria-hidden="true"></div>
  <div class="road"></div>

  <div class="goose" aria-hidden="true"><span class="honk">HONK!</span><div class="goose-i"><svg viewBox="0 0 100 100" width="96"><g stroke="#2a1a10" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
      <path d="M34 92V80M56 92V80" fill="none" stroke="#e8933a" stroke-width="3.5"/><path d="M26 92h12M48 92h12" fill="none" stroke="#e8933a" stroke-width="3"/>
      <path d="M78 62Q96 52 92 42Q84 54 74 54Z" fill="#fbf9f4"/><ellipse cx="52" cy="68" rx="30" ry="17" fill="#fbf9f4"/>
      <path d="M26 62Q12 44 22 28Q28 14 38 22Q42 30 37 40Q35 52 46 58Z" fill="#fbf9f4"/>
      <path d="M44 66Q62 56 78 68Q62 78 44 72Z" fill="#e9e1cf"/>
      <path d="M26 24L8 28L26 33Z" fill="#f0a030"/><circle cx="31" cy="23" r="2.2" fill="#2a1a10" stroke="none"/></g></svg></div></div>
  <div class="rider" aria-hidden="true">
    <!-- Rig 1: bicycle (clear, heat, cloudy, rain, snow, fog, wind) -->
    <svg class="rig rig-bike" viewBox="0 0 250 150">
      <g fill="none" stroke="#2a1a10" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
        <g class="wheel"><circle cx="50" cy="112" r="31"/><path d="M50 81V143M19 112H81M28 90L72 134M72 90L28 134" stroke-width="1.2"/></g>
        <g class="wheel"><circle cx="196" cy="112" r="31"/><path d="M196 81V143M165 112H227M174 90L218 134M218 90L174 134" stroke-width="1.2"/></g>
        <path d="M50 112L104 112L94 64L50 112M94 64L170 64L104 112M170 64L196 112"/>
        <path d="M170 64L166 50L184 48"/>
        <path d="M84 60H104" stroke-width="5"/>
      </g>
      <g class="acc acc-fog"><path d="M186 50L249 22L249 84Z" fill="#fff3b0" opacity=".55"/></g>
      <g class="bobber" stroke="#2a1a10" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">
        <path d="M96 58L116 92L106 120" fill="none" stroke="#3f2417" stroke-width="8"/>
        <path d="M96 58L136 28" fill="none" stroke="#a4472d" stroke-width="14"/>
        <path d="M98 50L80 60L88 84L110 76Z" fill="#6b4a2f"/>
        <rect x="76" y="46" width="18" height="9" rx="2" fill="#fbf9f4" transform="rotate(-24 85 50)"/>
        <rect x="84" y="44" width="18" height="9" rx="2" fill="#efe6d2" transform="rotate(-8 93 48)"/>
        <path d="M136 30L156 42L168 50" fill="none" stroke="#a4472d" stroke-width="7"/>
        <circle cx="147" cy="15" r="10" fill="#e8c4a0"/>
        <g class="cap"><path d="M136 12Q147 -2 159 11L168 13L136 15Z" fill="#3f2417"/></g>
        <g class="throw-arm"><path d="M140 30L162 50L172 56" fill="none" stroke="#a4472d" stroke-width="7"/><circle cx="173" cy="56" r="4.5" fill="#e8c4a0"/><g class="mug" transform="translate(173 56) scale(1.45) translate(-173 -56)"><path d="M167 41h12v9a6 6 0 0 1-12 0z" fill="#fbf9f4" stroke="#2a1a10" stroke-width="2"/><path d="M179 44q6 0 5 4.5t-5 3" fill="none" stroke="#2a1a10" stroke-width="2"/><path class="steam" d="M170 37q-3-4 0-8M176 37q3-4 0-8" fill="none" stroke="#6b5a4c" stroke-width="1.6"/></g></g>
        <g class="acc acc-rain"><path d="M112 2Q147 -38 184 2Z" fill="#3b4a7a"/><path d="M148 2V30" fill="none"/></g>
        <g class="acc acc-snow"><path d="M138 27Q150 34 160 25" fill="none" stroke="#c0453b" stroke-width="6"/><path d="M140 29L128 42" fill="none" stroke="#c0453b" stroke-width="6"/></g>
        <g class="acc acc-sun"><rect x="149" y="11" width="13" height="5" rx="2" fill="#2a1a10"/></g>
        <g class="acc acc-heat" stroke="none"><path class="sweat" d="M134 6q-3 5 0 8q3-3 0-8z" fill="#6aa6d6"/><path class="sweat" style="animation-delay:.4s" d="M160 22q-3 5 0 8q3-3 0-8z" fill="#6aa6d6"/><path class="sweat" style="animation-delay:.7s" d="M128 20q-3 5 0 8q3-3 0-8z" fill="#6aa6d6"/></g>
      </g>
    </svg>

    <!-- Rig 2: snowplow (blizzard) -->
    <svg class="rig rig-plow" viewBox="0 0 250 150">
      <g stroke="#2a1a10" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">
        <g class="shake">
          <rect x="38" y="82" width="176" height="30" rx="6" fill="#d98a1f"/>
          <path d="M150 82V68Q150 60 158 60H204Q214 60 214 70V82Z" fill="#e9a23b"/>
          <path d="M66 82V38Q66 30 74 30H126Q136 30 139 40L148 82Z" fill="#e9a23b"/>
          <path d="M74 44H126L132 78H74Z" fill="#cfe3ee"/>
          <circle cx="98" cy="58" r="11" fill="#e8c4a0"/>
          <g class="cap"><path d="M86 54Q98 40 111 53L119 55L87 57Z" fill="#3f2417"/></g>
          <circle class="beacon" cx="100" cy="24" r="5" fill="#ff8a00"/>
          <g class="throw-arm" style="transform-origin:112px 68px"><path d="M112 68L146 68L172 56" fill="none" stroke="#a4472d" stroke-width="7"/><circle cx="173" cy="56" r="4.5" fill="#e8c4a0"/><g class="mug" transform="translate(173 56) scale(1.45) translate(-173 -56)"><path d="M167 41h12v9a6 6 0 0 1-12 0z" fill="#fbf9f4" stroke="#2a1a10" stroke-width="2"/><path d="M179 44q6 0 5 4.5t-5 3" fill="none" stroke="#2a1a10" stroke-width="2"/><path class="steam" d="M170 37q-3-4 0-8M176 37q3-4 0-8" fill="none" stroke="#6b5a4c" stroke-width="1.6"/></g></g>
          <path d="M214 62L246 46L250 120L214 122Z" fill="#f2c14b"/>
          <path d="M222 72L243 62M222 92L245 86M222 110L247 106" fill="none" stroke-width="1.6"/>
        </g>
        <g class="wheel"><circle cx="72" cy="120" r="24" fill="#2a1a10"/><circle cx="72" cy="120" r="9" fill="#d7ccb8"/><path d="M72 100V140M52 120H92" stroke="#d7ccb8" stroke-width="2"/></g>
        <g class="wheel"><circle cx="178" cy="120" r="24" fill="#2a1a10"/><circle cx="178" cy="120" r="9" fill="#d7ccb8"/><path d="M178 100V140M158 120H198" stroke="#d7ccb8" stroke-width="2"/></g>
        <g stroke="none" fill="#fff"><circle class="spr" cx="236" cy="44" r="3.5"/><circle class="spr" cx="242" cy="52" r="3"/><circle class="spr" cx="232" cy="38" r="2.5"/></g>
      </g>
    </svg>

    <!-- Rig 3: inflatable raft (thunderstorm / flooding) -->
    <svg class="rig rig-raft" viewBox="0 0 250 150">
      <g class="bobber" stroke="#2a1a10" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">
        <path d="M40 104Q125 88 214 104Q220 132 196 134L58 134Q34 132 40 104Z" fill="#e1792a"/>
        <path d="M52 113Q125 101 202 113" fill="none" stroke="#f6b270" stroke-width="3"/>
        <path d="M100 100L122 68" fill="none" stroke="#a4472d" stroke-width="14"/>
        <path d="M117 58H131L128 76H119Z" fill="#f5c542" stroke-width="2"/>
        <circle cx="127" cy="48" r="10" fill="#e8c4a0"/>
        <g class="cap"><path d="M117 45Q127 32 139 44L147 46L117 48Z" fill="#3f2417"/></g>
        <path d="M104 80L62 124" fill="none" stroke="#7a5a3a" stroke-width="4"/>
        <ellipse cx="58" cy="128" rx="9" ry="4" fill="#7a5a3a"/>
        <rect x="150" y="90" width="26" height="17" rx="4" fill="#f2c14b"/>
        <path d="M156 90Q163 80 170 90" fill="none"/>
        <g class="throw-arm" style="transform-origin:128px 64px"><path d="M128 64L152 62L172 56" fill="none" stroke="#a4472d" stroke-width="7"/><circle cx="173" cy="56" r="4.5" fill="#e8c4a0"/><g class="mug" transform="translate(173 56) scale(1.45) translate(-173 -56)"><path d="M167 41h12v9a6 6 0 0 1-12 0z" fill="#fbf9f4" stroke="#2a1a10" stroke-width="2"/><path d="M179 44q6 0 5 4.5t-5 3" fill="none" stroke="#2a1a10" stroke-width="2"/><path class="steam" d="M170 37q-3-4 0-8M176 37q3-4 0-8" fill="none" stroke="#6b5a4c" stroke-width="1.6"/></g></g>
      </g>
      <path class="wave" d="M-30 134q12-8 24 0t24 0t24 0t24 0t24 0t24 0t24 0t24 0t24 0t24 0t24 0t24 0" fill="none" stroke="#5f8fb0" stroke-width="4" stroke-linecap="round"/>
      <defs><clipPath id="aboveWater"><rect x="-320" y="-220" width="900" height="346"/></clipPath></defs>
      <g class="sharks" clip-path="url(#aboveWater)" stroke="#2a1a10" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">
        <g class="fin f1"><path d="M-62 128Q-60 112 -52 100Q-50 118 -30 128Z" fill="#6b7c8a"/><path d="M-96 126q10-5 20 0M-110 130q14-5 28 0" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2"/></g>
        <g class="fin f2"><path d="M-152 128Q-150 114 -143 103Q-141 119 -124 128Z" fill="#7a8b98"/><path d="M-182 126q10-5 20 0" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="2"/></g>
        <g class="leap"><g transform="scale(.95)">
          <path d="M-52 -8L-34 4L-52 20Z" fill="#6b7c8a"/>
          <path d="M-36 6Q-28 -16 2 -18Q34 -18 56 -2L24 5Z" fill="#6b7c8a"/>
          <path d="M-32 9Q-10 24 24 21Q42 18 54 8L24 7Z" fill="#e9eef1"/>
          <path d="M24 5L56 -2L54 8L24 7Z" fill="#b3342f"/>
          <path d="M28 4l3-6l3 6M38 2l3-6l3 6M30 8l3 6l3-6M40 8l3 6l3-6" fill="#fff" stroke-width="1.2"/>
          <path d="M-8 -17L-1 -35L10 -18Z" fill="#6b7c8a"/><circle cx="16" cy="-8" r="2.4" fill="#fff"/><circle cx="16.5" cy="-8" r="1.1" fill="#2a1a10" stroke="none"/>
        </g></g>
      </g>
    </svg>
  </div>

  <div class="rolls" id="rolls"><div class="roll" style="--k:0"></div><div class="roll" style="--k:1"></div><div class="roll" style="--k:2"></div></div>
  <div class="unfold" aria-hidden="true">
    <div class="m">The Daily Tea</div><div class="d">{displayDate}</div>
    <div class="ln h"></div><div class="ln"></div><div class="ln"></div><div class="ln"></div><div class="ln h" style="width:52%"></div><div class="ln"></div><div class="ln"></div><div class="ln"></div><div class="ln"></div><div class="ln"></div>
  </div>
  <div class="caption"><div class="c1">A little calm, delivered.</div><div class="c2">A finite read. A fresh pot. Your own pace.</div></div>
</div>
