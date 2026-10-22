<script lang="ts">
	/**
	 * The blurred finished newspaper behind the auth card, plus the fixed
	 * paper grain, vignette, and coffee ring. Pure decoration: aria-hidden,
	 * pointer-events: none, no logic of its own. `editionDate` is the client-
	 * detected date the masthead carries; empty until the client fills it.
	 */
	let { editionDate }: { editionDate: string } = $props();
</script>

<div class="paper-texture" aria-hidden="true"></div>

<div class="vignette" aria-hidden="true"></div>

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

<style>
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

	@media (max-width: 640px) {
		.demo-masthead {
			font-size: 44px;
		}

		.demo-grid {
			grid-template-columns: 1fr;
		}

		.demo {
			inset: 20px;
		}
	}
</style>
