<script lang="ts">
	/**
	 * The login scene, after docs/mockups/login-final.html (locked final):
	 * blurred newspaper backdrop, WebGL day/night light, coffee ring, a stack
	 * of paper sheets, and the auth card on top. `/login` renders it in
	 * "login" mode; `/register` in "register" mode.
	 */
	import { enhance } from '$app/forms';
	import { STAGE_STYLE, startLightEngine } from './light';
	import '@fontsource/playfair-display/400.css';
	import '@fontsource/playfair-display/700.css';
	import '@fontsource/playfair-display/900.css';
	import '@fontsource/playfair-display/400-italic.css';
	import '@fontsource/source-serif-4/400.css';
	import '@fontsource/source-serif-4/400-italic.css';
	import '@fontsource/inter/400.css';
	import '@fontsource/inter/500.css';
	import '@fontsource/inter/600.css';
	import '@fontsource/inter/700.css';
	import '@fontsource/caveat/500.css';
	import '@fontsource/caveat/600.css';

	export interface AuthFormState {
		message?: string;
		field?: string;
		values?: Record<string, string>;
	}

	let {
		mode: seedMode,
		form = {}
	}: { mode: 'login' | 'register'; form?: AuthFormState } = $props();

	// The tabs swap the form in place on this same page — the prop only seeds
	// which form shows first, based on which URL was loaded. Each route
	// remounts this component, so capturing the initial value is intentional.
	// svelte-ignore state_referenced_locally
	let mode = $state(seedMode);

	const register = $derived(mode === 'register');

	// Without JavaScript the tabs are plain links that navigate to the other
	// route; with JavaScript they swap in place and sync the URL for refresh
	// and deep links, keeping SvelteKit's own history state intact.
	function pick(event: MouseEvent, next: 'login' | 'register') {
		event.preventDefault();
		mode = next;
		history.replaceState(history.state, '', next === 'register' ? '/register' : '/login');
	}
	const message = $derived(form.message ?? '');
	const field = $derived(form.field ?? '');

	// Server error → which field gets the marginalia note. A failed login is
	// always about the credentials; sign-up names the field.
	const fieldErr = (name: string) => register ? field === name : name === 'password' && !!message;
	const formNote = $derived(register && !!message && !field);

	let peek = $state(false);
	let busy = $state(false);
	let night = $state(false);
	let editionDate = $state('');
	let timezone = $state('');

	// Newer ICU also lists 'UTC' among the IANA zones — dedupe, the keyed each
	// would otherwise crash the page with a duplicate key.
	const known = [...new Set(['UTC', ...Intl.supportedValuesOf('timeZone')])];
	const zones = $derived(!timezone || known.includes(timezone) ? known : [timezone, ...known]);

	// Detected from the browser, editable. Without JavaScript the select posts
	// the detected value only when the client has filled it; the API applies
	// its default otherwise.
	$effect(() => {
		if (!register) return;
		timezone = form.values?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || '';
	});

	$effect(() => {
		if (form.values) return; // server-provided value wins
		editionDate = new Date().toLocaleDateString('en-US', {
			weekday: 'long',
			month: 'long',
			day: 'numeric',
			year: 'numeric'
		});
	});

	let shade: HTMLCanvasElement | undefined;
	let glowEl: HTMLCanvasElement | undefined;
	let stackEl: HTMLElement | undefined;

	// The light engine owns two WebGL canvases; the $effect's return value
	// cancels the frame loop on unmount. No WebGL → no light, scene still works.
	$effect(() => {
		if (!shade || !glowEl || !stackEl) return;
		return startLightEngine({
			shade,
			glow: glowEl,
			stack: stackEl,
			onNight: (n) => {
				night = n;
			}
		});
	});
</script>

<div class="auth-scene">
	<div class="paper-texture" aria-hidden="true"></div>

	<svg width="0" height="0" style="position:absolute" aria-hidden="true">
		<defs>
			<filter id="wobble" x="-15%" y="-15%" width="130%" height="130%">
				<feTurbulence type="fractalNoise" baseFrequency="0.03" numOctaves="3" seed="2" result="n" />
				<feDisplacementMap in="SourceGraphic" in2="n" scale="9" />
			</filter>
			<symbol
				id="brand-mark"
				viewBox="0 0 120 120"
				fill="none"
				stroke="currentColor"
				stroke-width="2.4"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M22 90 L98 90 L104 104 L16 104 Z" />
				<path d="M26 77 L94 77 L98 90 L22 90 Z" />
				<path d="M32 64 L88 64 L94 77 L26 77 Z" />
				<path d="M60 64 L60 77" stroke-dasharray="2 3" opacity="0.45" />
				<path d="M42 30 L78 30 L73 58 Q60 63 47 58 Z" />
				<path d="M78 36 Q92 36 92 46 Q92 56 76 56" />
				<path d="M36 62 Q60 67 84 62" />
			</symbol>
		</defs>
	</svg>

	<div class="vignette" aria-hidden="true"></div>

	<canvas class="shade" bind:this={shade} aria-hidden="true"></canvas>
	<canvas class="glow" bind:this={glowEl} aria-hidden="true"></canvas>

	<div class="scene">
		<div class="demo" aria-hidden="true">
			<div class="demo-inner">
				<div class="demo-masthead">The Daily Tea</div>
				<div class="demo-sub">
					<span>Vol. I · No. 1</span>
					<span>{editionDate}</span>
					<span>Composed for you</span>
				</div>
				<div class="demo-grid">
					<div>
						<div class="demo-kicker">Front page</div>
						<div class="demo-headline">Local Developer Builds Newspaper That Reads Itself</div>
						<div class="demo-figure">
							<svg viewBox="0 0 320 128" fill="none">
								<defs>
									<marker
										id="demo-arr"
										viewBox="0 0 8 8"
										refX="7"
										refY="4"
										markerWidth="6"
										markerHeight="6"
										orient="auto"
									>
										<path d="M0 0 L8 4 L0 8 Z" fill="#4A4540" />
									</marker>
								</defs>
								<g stroke="#4A4540" stroke-width="1.3">
									<rect x="4" y="8" width="48" height="22" rx="4" fill="#E9DFC9" />
									<rect x="68" y="8" width="48" height="22" rx="4" fill="#E9DFC9" />
									<rect x="132" y="8" width="48" height="22" rx="4" fill="#E9DFC9" />
									<rect x="196" y="8" width="48" height="22" rx="4" fill="#E9DFC9" />
									<rect x="260" y="8" width="48" height="22" rx="4" fill="#E9DFC9" />
									<path d="M52 19 h16" marker-end="url(#demo-arr)" />
									<path d="M116 19 h16" marker-end="url(#demo-arr)" />
									<path d="M180 19 h16" marker-end="url(#demo-arr)" />
									<path d="M244 19 h16" marker-end="url(#demo-arr)" />
									<path d="M284 30 v32" marker-end="url(#demo-arr)" />
									<rect x="252" y="64" width="60" height="22" rx="4" fill="#E9DFC9" />
									<rect x="150" y="64" width="70" height="22" rx="4" fill="#E9DFC9" />
									<rect x="40" y="64" width="60" height="22" rx="4" fill="#E9DFC9" />
									<path d="M252 75 h-28" marker-end="url(#demo-arr)" />
									<path d="M150 75 h-28" marker-end="url(#demo-arr)" />
								</g>
								<g font-family="Inter, sans-serif" font-size="8" fill="#1A1817" text-anchor="middle">
									<text x="28" y="22">Sources</text>
									<text x="92" y="22">Fetch</text>
									<text x="156" y="22">Rank</text>
									<text x="220" y="22">Compose</text>
									<text x="284" y="22">Edition</text>
									<text x="282" y="78">Postgres</text>
									<text x="185" y="78">SvelteKit</text>
									<text x="70" y="78">Browser</text>
								</g>
								<text
									x="160"
									y="106"
									font-family="Inter, sans-serif"
									font-size="7.5"
									fill="#4A4540"
									text-anchor="middle"
									opacity=".8"
								>the browser only reads finished editions; the API stays on the private network</text>
							</svg>
							<div class="demo-caption">Fig. 1 — How the app works: sources flow in, an edition flows out.</div>
						</div>
						<div class="demo-body">
							<p>
								In a quiet corner of the internet, a small tool has begun doing what many have tried and failed to do:
								replace the endless scroll with something that actually ends. The Daily Tea composes a finite, personal
								newspaper from sources you own, and it stops when it is done.
							</p>
							<p>
								Every issue is arranged from plain JSON you write yourself — which sources to trust, when the edition runs,
								how the columns lay out. Nothing is inferred at display time; the reasons for every choice are stored with
								the edition and can be read back.
							</p>
							<p>
								It runs on a machine you already have. A plain Postgres database, its own login, no required third-party
								service. The hosted vendors sit behind interfaces, so leaving is a copy, not a migration.
							</p>
							<p>
								Early users describe it as "the opposite of doomscrolling" — a finite, warm, and surprisingly personal way to
								start the day.
							</p>
						</div>
						<div class="demo-quote">"An edition has an end, and it says so."</div>
					</div>
					<div>
						<div class="demo-colhead">Inside the Machine</div>
						<div class="demo-headline-sm">How Your Edition Gets Made</div>
						<div class="demo-body">
							<p>
								Before the run you set, each source fetches its items through a small plugin that may only touch the world
								through the SDK. What comes back is scored by the rankers you named in your JSON.
							</p>
							<p>
								A ranker does not just pick — it explains. Every kept item carries a structured reason, and every dropped one
								carries a code, so the ledger on the front page is not a guess but a record.
							</p>
							<p>
								Compose lays the survivors into your layout, stamps the edition, and appends it to the archive. Editions are
								never edited after the fact; a correction is a new edition, dated and signed.
							</p>
						</div>
						<div class="demo-headline-sm">Self-Hosters Rejoice</div>
						<div class="demo-body">
							<p>
								One container, one Postgres, no external calls required. The browser talks to the front page; the API stays
								on the private network.
							</p>
						</div>
						<div class="demo-box">
							<h4>The Six Principles</h4>
							<ul>
								<li>1. Finite — an edition has an end</li>
								<li>2. Transparent — every omission explained</li>
								<li>3. User-configured — your JSON, your paper</li>
								<li>4. Fail small — one bad source, one small slot</li>
								<li>5. Self-hostable — no lock-in</li>
								<li>6. Lean — few dependencies</li>
							</ul>
						</div>
						<div class="demo-headline-sm">Plugin Corner: New Sources, No Rewrites</div>
						<div class="demo-body">
							<p>
								Adding a source is additive: a folder, an interface, and a line in your JSON. The pipeline does not change
								shape to fit it.
							</p>
						</div>
					</div>
					<div class="demo-gutter"></div>
					<div>
						<div class="demo-colhead">Weather &amp; Wire</div>
						<p class="demo-weather">
							<b>Weather</b> — 72° and calm · 100% chance of composure · a steady morning. No live updates; the forecast ends at
							midnight.
						</p>
						<div class="demo-headline-sm">Area Woman Replaces Doomscrolling With Tea</div>
						<div class="demo-body">
							<p>She reports feeling "measurably calmer." A second cup is expected.</p>
						</div>
						<div class="demo-headline-sm">Opinion: Why Finite Feeds Are the Future</div>
						<div class="demo-body">
							<p>
								Feeds that never end train you to never stop. A paper that closes at the bottom of the last column does the
								opposite: it hands the afternoon back.
							</p>
						</div>
					</div>
					<div>
						<div class="demo-headline-sm">Letters: A Reader Asks About the Infinite Scroll</div>
						<div class="demo-body">
							<p>
								Dear Tea, I scrolled for nine hours last night and saw nothing. — R. D. We recommend the paper on your desk.
								It ends on purpose.
							</p>
						</div>
						<div class="demo-headline-sm">The Quiet Joy of a Paper That Stops</div>
						<div class="demo-body">
							<p>On ritual, restraint, and the morning cup. The last item is the best part.</p>
						</div>
						<div class="demo-box">
							<h4>Classifieds</h4>
							<ul>
								<li>Your attention — wanted, in finite doses.</li>
								<li>Infinite scroll, part 47 — lost, never found.</li>
								<li>Live widgets — for sale, not included.</li>
							</ul>
						</div>
					</div>
					<div class="demo-ledger">
						<div class="demo-colhead">The Transparency Ledger</div>
						<p class="demo-ledger-note">
							Every item answers "why am I here?" — the answer is stored data, not a display-time guess.
						</p>
							<table>
								<tbody>
									<tr>
								<th>Item</th>
								<th>Why it's here</th>
								<th>Why it was left out</th>
							</tr>
							<tr>
								<td>Local Developer Builds Newspaper That Reads Itself</td>
								<td><span class="demo-code">ranker: signal.freshness</span></td>
								<td>—</td>
							</tr>
							<tr>
								<td>Area Woman Replaces Doomscrolling With Tea</td>
								<td><span class="demo-code">ranker: reader.interest</span></td>
								<td>—</td>
							</tr>
							<tr>
								<td>Quarterly Framework Benchmark</td>
								<td>—</td>
								<td><span class="demo-code">reason: off-topic</span></td>
							</tr>
							<tr>
								<td>Infinite Scroll, Part 47</td>
								<td>—</td>
								<td><span class="demo-code">reason: against-principles</span></td>
									</tr>
									</tbody>
							</table>
					</div>
				</div>
			</div>
		</div>

		<div class="coffee-ring" aria-hidden="true"></div>

		<div class="stage" style={STAGE_STYLE}>
			<div class="stack" bind:this={stackEl}>
				{#each [0, 1, 2, 3, 4] as slot (slot)}
					<div class="auth-sheet" data-slot={slot}>
						{#if slot === 0}
							<div class="card {night ? 'night-ed' : ''}">
								<div class="stamp">Est. 2026</div>
								<div class="brand">
									<span class="mark">
										<svg><use href="#brand-mark" /></svg>
										<svg class="steam" viewBox="0 0 120 120" aria-hidden="true">
											<path d="M49 24Q53 18 49 12" />
											<path d="M60 22Q64 16 60 10" />
											<path d="M71 24Q75 18 71 12" />
										</svg>
									</span>
									<div class="brand-text">
										The Daily Tea
										<small>Your <span class="mast-strike">morning</span> edition</small>
									</div>
								</div>
								<h2 class="heading">{register ? 'New Reader' : 'Log In'}</h2>
								<p class="subheading">
									{register
										? "Tell us who you are and we'll bind you your first edition."
										: 'Your paper is waiting. Pour yourself a cup and settle in.'}
								</p>

								<form
									method="POST"
									action={register ? '/register' : '/login'}
									class="auth-form"
									use:enhance={() => {
										busy = true;
										return async ({ update }) => {
											await update({ reset: false });
											busy = false;
										};
									}}
								>
									{#if register}
										<label class="field {fieldErr('username') ? 'err' : ''}">
											<span>Username</span>
											<input
												type="text"
												name="username"
												autocomplete="username"
												autocapitalize="none"
												required
												minlength="3"
												pattern="[A-Za-z0-9_]+"
												placeholder="ada"
												aria-invalid={field === 'username' || undefined}
												value={form.values?.username ?? ''}
											/>
											<small class="note" role="alert">{fieldErr('username') ? message : ''}</small>
										</label>
									{:else}
										<label class="field">
											<span>Username</span>
											<input
												type="text"
												name="username"
												autocomplete="username"
												autocapitalize="none"
												required
												placeholder="ada"
												value={form.values?.username ?? ''}
											/>
										</label>
									{/if}

									<label class="field {fieldErr('password') ? 'err' : ''}">
										<span>Password</span>
										<span class="pw">
											<input
												type={peek ? 'text' : 'password'}
												name="password"
												autocomplete={register ? 'new-password' : 'current-password'}
												required
												{...(!register ? {} : { minlength: 12 })}
												placeholder="••••••••"
												aria-invalid={fieldErr('password') || undefined}
											/>
											<button
												class="peek"
												type="button"
												aria-pressed={peek}
												aria-label={peek ? 'Hide password' : 'Show password'}
												onclick={() => (peek = !peek)}
											>{peek ? 'Hide' : 'Peek'}</button>
										</span>
										<small class="note" role="alert">{fieldErr('password') ? message : ''}</small>
									</label>

									{#if register}
										<label class="field {fieldErr('email') ? 'err' : ''}">
											<span>Email (optional)</span>
											<input
												type="email"
												name="email"
												autocomplete="email"
												placeholder="you@example.com"
												aria-invalid={field === 'email' || undefined}
												value={form.values?.email ?? ''}
											/>
											<small class="note" role="alert">{fieldErr('email') ? message : ''}</small>
										</label>

										<label class="field {fieldErr('timezone') ? 'err' : ''}">
											<span>Timezone</span>
											<select
												name="timezone"
												bind:value={timezone}
												aria-invalid={field === 'timezone' || undefined}
											>
												<option value="">Instance default</option>
												{#each zones as zone (zone)}
													<option value={zone}>{zone.replaceAll('_', ' ')}</option>
												{/each}
											</select>
											<small class="note" role="alert">
												{fieldErr('timezone') ? message : 'Your papers are scheduled in this timezone.'}
											</small>
										</label>
									{/if}

									{#if formNote}
										<small class="note form-note" role="alert">{message}</small>
									{/if}

									<button class="btn" type="submit" disabled={busy}>
										{busy ? 'Steeping…' : register ? 'Bind my copy' : 'Pour me a cup'}
										<svg
											viewBox="0 0 24 24"
											fill="none"
											stroke="currentColor"
											stroke-width="2.5"
											stroke-linecap="round"
											stroke-linejoin="round"
											aria-hidden="true"
										>
											<path d="M5 12h14M13 6l6 6-6 6" />
										</svg>
									</button>
								</form>
							</div>
						{:else}
							<div class="card back" aria-hidden="true"></div>
						{/if}
					</div>
				{/each}
			</div>

		<nav class="tabs" role="group" aria-label="Sign in or sign up">
				<a href="/login" aria-current={mode === 'login' ? 'page' : undefined} onclick={(e) => pick(e, 'login')}>Sign in</a>
				<a
						href="/register"
						aria-current={mode === 'register' ? 'page' : undefined}
						onclick={(e) => pick(e, 'register')}
					>Sign up</a>
		</nav>
		</div>
	</div>
</div>

<style>
	.auth-scene {
		/* Final mockup: v3 with everything locked. */
		--paper: #fbf9f4;
		--paper-deep: #efe9dd;
		--paper-edge: #e8e2d6;
		--paper-edge-2: #d9d2c5;
		--ink: #1a1817;
		--ink-2: #4a4540;
		--ink-3: #6b645c;
		--rule: #d9d2c5;
		--tea: #8e5f2e;
		--coffee: #3e2413;
		--serif: 'Source Serif 4', Georgia, serif;
		--display: 'Playfair Display', Georgia, serif;
		--ui: 'Inter', system-ui, sans-serif;
		--radius: 14px;
		--paper-tex: url('/textures/newspaper.jpg');
		--grain: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .32 0 0 0 0 .2 0 0 0 0 .1 0 0 0 .7 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");

		min-height: 100vh;
		background: var(--paper-deep);
		color: var(--ink);
		font-family: var(--serif);
		-webkit-font-smoothing: antialiased;
		overflow-x: hidden;
	}

	.paper-texture {
		position: fixed;
		inset: 0;
		pointer-events: none;
		z-index: 1000;
		opacity: 0.05;
		mix-blend-mode: multiply;
		background: var(--grain) 0 0 / 240px 240px repeat;
	}

	.vignette {
		position: fixed;
		inset: 0;
		pointer-events: none;
		z-index: 999;
		background: radial-gradient(ellipse at 50% 40%, transparent 55%, rgba(74, 44, 26, 0.08) 100%);
	}

	/* Light engine: two full-viewport canvases over the scene. Shade multiplies
	   the room darker; glow screens warm light (sun wash, lamp pool) back on top. */
	.shade,
	.glow {
		position: fixed;
		inset: 0;
		width: 100vw;
		height: 100vh;
		pointer-events: none;
		z-index: 40;
	}

	.shade {
		mix-blend-mode: multiply;
	}

	.glow {
		mix-blend-mode: screen;
		z-index: 41;
	}

	.scene {
		position: relative;
		min-height: 100vh;
		padding: 40px;
		display: flex;
		align-items: center;
		justify-content: center;
		overflow: hidden;
	}

	/* The blurred finished paper behind the card. */
	.demo {
		position: absolute;
		inset: 40px;
		background: var(--paper);
		border-radius: 4px;
		box-shadow: 0 20px 60px rgba(74, 44, 26, 0.12);
		overflow: hidden;
		filter: blur(1.2px) saturate(0.75);
		opacity: 0.8;
		pointer-events: none;
	}

	.demo::after {
		content: '';
		position: absolute;
		top: 0;
		bottom: 0;
		left: 50%;
		width: 26px;
		margin-left: -13px;
		background: linear-gradient(90deg, transparent, rgba(74, 44, 26, 0.14) 45%, rgba(255, 255, 255, 0.35) 55%, transparent);
	}

	.demo-inner {
		padding: 28px 36px 32px;
	}

	.demo-masthead {
		font-family: var(--display);
		font-weight: 900;
		font-size: 72px;
		letter-spacing: -0.02em;
		text-align: center;
		line-height: 1;
		color: var(--ink);
		border-bottom: 3px double var(--ink);
		padding-bottom: 12px;
	}

	.demo-sub {
		display: flex;
		justify-content: space-between;
		font-family: var(--ui);
		font-size: 10px;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		color: var(--ink-2);
		padding: 8px 0 14px;
		border-bottom: 1px solid var(--rule);
	}

	.demo-grid {
		display: grid;
		grid-template-columns: 1fr 1fr 1.4rem 1fr 1fr;
		gap: 20px;
		margin-top: 16px;
	}

	.demo-headline {
		font-family: var(--display);
		font-size: 30px;
		font-weight: 700;
		line-height: 1.1;
		margin-bottom: 8px;
	}

	.demo-headline-sm {
		font-family: var(--display);
		font-size: 17px;
		font-weight: 700;
		line-height: 1.2;
		margin-bottom: 6px;
		padding-top: 6px;
		border-top: 1px solid var(--rule);
	}

	.demo-kicker {
		font-family: var(--ui);
		font-size: 8px;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--tea);
		margin-bottom: 5px;
	}

	.demo-figure {
		margin: 8px 0 10px;
	}

	.demo-figure svg {
		display: block;
		width: 100%;
		height: auto;
		color: var(--coffee);
	}

	.demo-caption {
		font-family: var(--ui);
		font-size: 8.5px;
		color: var(--ink-3);
		margin-top: 4px;
		letter-spacing: 0.04em;
	}

	.demo-quote {
		font-family: var(--display);
		font-style: italic;
		font-size: 14px;
		line-height: 1.3;
		color: var(--ink-2);
		border-top: 1px solid var(--rule);
		border-bottom: 1px solid var(--rule);
		padding: 6px 0;
		margin: 10px 0;
	}

	.demo-colhead {
		font-family: var(--ui);
		font-size: 9px;
		font-weight: 600;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--ink);
		border-bottom: 2px solid var(--ink);
		padding-bottom: 3px;
		margin-bottom: 8px;
	}

	.demo-gutter {
		min-width: 0;
	}

	.demo-body {
		font-size: 11px;
		line-height: 1.45;
		color: var(--ink-2);
	}

	.demo-body p + p {
		margin-top: 5px;
	}

	.demo-weather {
		font-size: 11px;
		line-height: 1.45;
		color: var(--ink-2);
		border-bottom: 1px solid var(--rule);
		padding-bottom: 6px;
		margin-bottom: 8px;
	}

	.demo-weather b {
		color: var(--ink);
	}

	.demo-box {
		border: 1px solid var(--rule);
		padding: 6px 8px;
		margin-bottom: 8px;
		background: rgba(233, 223, 201, 0.35);
	}

	.demo-box h4 {
		font-family: var(--ui);
		font-size: 8.5px;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--ink-3);
		margin-bottom: 5px;
	}

	.demo-box ul {
		list-style: none;
		font-size: 10.5px;
		line-height: 1.5;
		color: var(--ink-2);
	}

	.demo-ledger {
		grid-column: 1 / -1;
		margin-top: 8px;
	}

	.demo-ledger-note {
		font-size: 11px;
		font-style: italic;
		color: var(--ink-2);
		margin-bottom: 6px;
	}

	.demo-ledger table {
		width: 100%;
		border-collapse: collapse;
		font-size: 10.5px;
		color: var(--ink-2);
	}

	.demo-ledger th {
		font-family: var(--ui);
		font-size: 8px;
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--ink-3);
		text-align: left;
		padding: 4px 8px;
		border-bottom: 1px solid var(--ink);
	}

	.demo-ledger td {
		padding: 4px 8px;
		border-bottom: 1px solid var(--rule);
	}

	.demo-code {
		font-family: var(--ui);
		font-size: 9.5px;
		color: var(--coffee);
		background: rgba(142, 95, 46, 0.08);
		padding: 1px 4px;
		border: 1px solid rgba(142, 95, 46, 0.25);
		border-radius: 3px;
	}

	.coffee-ring {
		position: absolute;
		width: 190px;
		height: 178px;
		left: calc(50% + 150px);
		top: calc(50% + 70px);
		z-index: 2;
		pointer-events: none;
		mix-blend-mode: multiply;
		transform: rotate(-12deg);
		border-radius: 52% 48% 50% 50% / 50% 52% 48% 50%;
		border: 3px solid rgba(146, 88, 34, 0.32);
		background: radial-gradient(
			circle,
			rgba(170, 110, 45, 0.1) 0,
			rgba(170, 110, 45, 0.06) 60%,
			rgba(170, 110, 45, 0.02) 100%
		);
		box-shadow:
			inset 0 0 14px rgba(120, 70, 25, 0.22),
			inset 0 -6px 10px rgba(120, 70, 25, 0.16);
		filter: url(#wobble);
	}

	.coffee-ring::before {
		content: '';
		position: absolute;
		inset: -26px 30px 40px -34px;
		border-radius: 50%;
		border: 2px solid rgba(146, 88, 34, 0.16);
		border-right-color: transparent;
		border-bottom-color: transparent;
		transform: rotate(18deg);
	}

	.coffee-ring::after {
		content: '';
		position: absolute;
		right: 20px;
		bottom: -34px;
		width: 9px;
		height: 9px;
		border-radius: 50%;
		background: rgba(146, 88, 34, 0.28);
		box-shadow:
			-30px 14px 0 -2px rgba(146, 88, 34, 0.2),
			14px 18px 0 -3px rgba(146, 88, 34, 0.18);
	}

	/* Stage & sheets */
	.stage {
		position: relative;
		z-index: 10;
		width: 500px;
		height: 580px;
		transform: rotate(-1.6deg);
	}

	.stack {
		position: absolute;
		inset: 0;
	}

	.auth-sheet {
		position: absolute;
		inset: 0;
		transition: transform 0.75s cubic-bezier(0.22, 1, 0.36, 1);
	}

	.auth-sheet[data-slot='0'] {
		transform: translate(0px, 0px) rotate(0deg);
		z-index: 10;
		pointer-events: auto;
	}

	.auth-sheet[data-slot='1'] {
		transform: translate(6px, 6px) rotate(0.35deg);
		z-index: 9;
	}

	.auth-sheet[data-slot='2'] {
		transform: translate(11px, 11px) rotate(0.7deg);
		z-index: 8;
	}

	.auth-sheet[data-slot='3'] {
		transform: translate(15px, 15px) rotate(1.05deg);
		z-index: 7;
	}

	.auth-sheet[data-slot='4'] {
		transform: translate(18px, 18px) rotate(1.4deg);
		z-index: 6;
	}

	.auth-sheet:not([data-slot='0'])::after {
		content: '';
		position: absolute;
		top: 8px;
		bottom: 8px;
		right: -3px;
		width: 3px;
		background: linear-gradient(180deg, var(--paper-edge), var(--paper-edge-2));
		border-top-right-radius: var(--radius);
		border-bottom-right-radius: var(--radius);
		opacity: 0.7;
		pointer-events: none;
		z-index: 1;
	}

	/* Card: paper is layered. ::before = the sheet (colour, edge, shadow),
	   ::after = grain + fibres. Text sits between, so ink "sinks" into the paper. */
	.card {
		position: absolute;
		inset: 0;
		padding: 48px 44px 40px;
		display: flex;
		flex-direction: column;
		isolation: isolate;
		border-radius: var(--radius);
	}

	.card::before {
		content: '';
		position: absolute;
		inset: 0;
		z-index: -1;
		border-radius: var(--radius);
		background: var(--card-bg, var(--paper));
		border: 1px solid var(--paper-edge);
		box-shadow: var(
			--sheet-shadow,
			0 1px 0 rgba(255, 255, 255, 0.85) inset,
				0 2px 6px rgba(74, 44, 26, 0.08),
				0 24px 48px rgba(74, 44, 26, 0.16)
		);
		filter: var(--edge-filter, none);
	}

	.card::after {
		content: '';
		position: absolute;
		inset: var(--grain-inset, 0);
		border-radius: inherit;
		pointer-events: none;
		/* Lit fibre bump for the light engine, over a photograph of real
		   newspaper stock for the tooth. */
		background-image: var(--fibers), var(--paper-tex);
		background-size:
			100% 100%,
			740px 493px;
		background-repeat:
			no-repeat,
			repeat;
		mix-blend-mode: multiply;
		opacity: var(--grain-o, 0.3);
	}

	.stamp {
		position: absolute;
		top: 18px;
		right: 18px;
		font-family: var(--ui);
		font-size: 9px;
		letter-spacing: 0.15em;
		text-transform: uppercase;
		color: var(--tea);
		border: 1px solid var(--tea);
		border-radius: 3px;
		padding: 3px 7px;
		opacity: 0.65;
		transform: rotate(3deg);
	}

	.brand {
		display: flex;
		align-items: center;
		gap: 14px;
		margin-bottom: 26px;
	}

	.brand svg {
		width: 44px;
		height: 44px;
		color: var(--coffee);
		flex-shrink: 0;
	}

	.brand-text {
		font-family: var(--display);
		font-size: 20px;
		font-weight: 900;
		letter-spacing: -0.01em;
		line-height: 1;
		color: var(--ink);
	}

	.brand-text small {
		display: block;
		font-family: var(--ui);
		font-size: 8.5px;
		font-weight: 500;
		letter-spacing: 0.2em;
		text-transform: uppercase;
		color: var(--ink-3);
		margin-top: 5px;
	}

	/* Night edition: red pen scratches out the printed morning. */
	.mast-strike {
		position: relative;
	}

	.mast-strike::before,
	.mast-strike::after {
		content: '';
		position: absolute;
		background: #c22b1f;
		opacity: 0;
		transition: opacity 0.7s;
	}

	.mast-strike::before {
		left: -6%;
		right: -4%;
		top: 36%;
		height: 2px;
		transform: rotate(-2.5deg);
	}

	.mast-strike::after {
		left: -3%;
		right: -8%;
		top: 56%;
		height: 1.5px;
		transform: rotate(-1.7deg);
	}

	.night-ed .mast-strike::before {
		opacity: 0.95;
	}

	.night-ed .mast-strike::after {
		opacity: 0.6;
	}

	.heading {
		font-family: var(--display);
		font-size: 32px;
		font-weight: 700;
		line-height: 1.05;
		letter-spacing: -0.01em;
		color: var(--ink);
		margin-bottom: 8px;
	}

	.subheading {
		font-family: var(--serif);
		font-size: 14.5px;
		font-style: italic;
		color: var(--ink-2);
		line-height: 1.5;
		margin-bottom: 20px;
	}

	.auth-form {
		display: flex;
		flex-direction: column;
		flex: 1;
	}

	.field {
		display: block;
		margin-bottom: 16px;
	}

	.field > span:first-child {
		display: block;
		font-family: var(--ui);
		font-size: 10px;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
		color: var(--ink-3);
		margin-bottom: 5px;
	}

	.field input,
	.field select {
		display: block;
		width: 100%;
		background: transparent;
		border: 0;
		border-bottom: 1px solid var(--ink-3);
		padding: 3px 0 6px;
		font-family: var(--serif);
		font-size: 16px;
		color: var(--ink);
		outline: none;
		transition: border-color 0.2s ease;
	}

	.field select {
		padding: 3px 0 6px;
	}

	.field input:focus,
	.field select:focus {
		border-bottom-color: var(--tea);
	}

	.field input:focus-visible,
	.field select:focus-visible {
		border-bottom-width: 2px;
		padding-bottom: 5px;
	}

	.field input::placeholder {
		color: var(--ink-3);
		font-style: italic;
		font-size: 15px;
	}

	.field.err input {
		border-bottom-color: #b3322b;
		background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='4'%3E%3Cpath d='M0 2q3-3 6 0t6 0' fill='none' stroke='%23B3322B' stroke-width='1' opacity='.7'/%3E%3C/svg%3E")
			repeat-x bottom;
	}

	.btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 10px;
		width: 100%;
		background: var(--coffee);
		color: var(--paper);
		border: 0;
		padding: 14px 24px;
		font-family: var(--ui);
		font-size: 11.5px;
		font-weight: 600;
		letter-spacing: 0.24em;
		text-transform: uppercase;
		cursor: pointer;
		transition: background 0.2s ease;
		margin-top: 10px;
		border-radius: 6px;
	}

	.btn:hover:not(:disabled) {
		background: var(--tea);
	}

	.btn:disabled {
		opacity: 0.7;
		cursor: wait;
	}

	.btn:focus-visible {
		outline: 2px solid var(--tea);
		outline-offset: 3px;
	}

	.btn svg {
		width: 14px;
		height: 14px;
	}

	/* The side tabs are the sign-in/sign-up switch: real links, so the page
	   works without JavaScript and each mode has its own URL. */
	.tabs {
		display: flex;
		position: absolute;
		right: -27px;
		top: 70px;
		z-index: 20;
		flex-direction: column;
		gap: 6px;
	}

	.tabs a {
		writing-mode: vertical-rl;
		font: 600 10px var(--ui);
		letter-spacing: 0.18em;
		text-transform: uppercase;
		padding: 14px 7px;
		border: 1px solid var(--paper-edge-2);
		border-left: 0;
		border-radius: 0 8px 8px 0;
		background: #e9dfc9;
		color: var(--ink-2);
		text-decoration: none;
		cursor: pointer;
		box-shadow: 2px 3px 6px rgba(60, 40, 20, 0.15);
		transition: transform 0.2s;
	}

	.tabs a[aria-current='page'] {
		background: var(--coffee);
		color: #fbf9f4;
		transform: translateX(4px);
	}

	.tabs a:focus-visible {
		outline: 2px solid var(--tea);
		outline-offset: 2px;
	}

	/* Steam: three wisps rise and fade over the cup */
	.mark {
		position: relative;
		width: 44px;
		height: 44px;
		flex-shrink: 0;
	}

	.mark svg {
		position: absolute;
		left: 0;
		top: 0;
	}

	.steam path {
		fill: none;
		stroke: currentColor;
		stroke-width: 2.4;
		stroke-linecap: round;
		opacity: 0;
		transform-box: fill-box;
		animation: steam 3.6s ease-in-out infinite;
	}

	.steam path:nth-child(2) {
		animation-delay: 1.2s;
		animation-duration: 4.2s;
	}

	.steam path:nth-child(3) {
		animation-delay: 2.3s;
	}

	@keyframes steam {
		0% {
			opacity: 0;
			transform: translate(0, 7px) scaleY(0.7);
		}
		35% {
			opacity: 0.6;
		}
		70% {
			opacity: 0.25;
			transform: translate(3px, -4px) scaleY(1.1);
		}
		100% {
			opacity: 0;
			transform: translate(-2px, -11px) scaleY(1.2);
		}
	}

	/* Show password + marginalia errors */
	.pw {
		position: relative;
		display: block;
	}

	.pw input {
		padding-right: 52px;
	}

	.peek {
		position: absolute;
		right: 0;
		bottom: 6px;
		background: none;
		border: 0;
		cursor: pointer;
		padding: 4px 2px;
		font: 600 10px var(--ui);
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--ink-3);
	}

	.peek:hover {
		color: var(--tea);
	}

	.peek:focus-visible {
		outline: 2px solid var(--tea);
		outline-offset: 2px;
	}

	.note {
		display: block;
		font-family: 'Caveat', cursive;
		font-size: 19px;
		line-height: 1.05;
		color: #b3322b;
		transform: rotate(-1.4deg);
		transform-origin: left;
		max-height: 0;
		opacity: 0;
		overflow: hidden;
		margin-left: 4px;
		transition:
			max-height 0.3s,
			opacity 0.3s,
			margin 0.3s;
	}

	.field.err .note {
		max-height: 44px;
		opacity: 1;
		margin-top: 4px;
	}

	/* The form-level note is not inside a field, so it stays shown. */
	.form-note {
		max-height: 60px;
		opacity: 1;
		margin-top: 8px;
	}

	@media (prefers-reduced-motion: reduce) {
		.auth-sheet {
			transition: none;
		}
	}

	@media (max-width: 640px) {
		.stage {
			width: 100%;
			max-width: 420px;
			height: 600px;
		}

		.card {
			padding: 40px 28px 32px;
		}

		.demo-masthead {
			font-size: 44px;
		}

		.demo-grid {
			grid-template-columns: 1fr;
		}

		.scene {
			padding: 20px;
		}

		.demo {
			inset: 20px;
		}
	}
</style>
