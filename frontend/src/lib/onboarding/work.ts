/**
 * The preparing scene's truth: what the worker is doing right now.
 *
 * The job exposes only a state (`pending | running | succeeded | failed | dead`),
 * so there is no percentage to print. What the worker does write, per source and
 * as it goes, is a `source_runs` row: `running` the moment it starts, then
 * `ok`, `partial` or `failed`. The frontend already reads that row through
 * `GET /v1/profiles/{id}/sources`, so the tea can follow the work without a new
 * endpoint, column or job field.
 *
 * Two rules:
 *
 * - **A printed number is a count, never an estimate.** The scene says "3 of 6
 *   sources" because that is what it knows. When the count runs out — the worker
 *   is composing — the scene says so and the rule goes indeterminate.
 * - **The cup never lands on its own.** Fetching fills toward a rim it does not
 *   reach; only the finished edition pours the last of it.
 */

export type WorkStage = 'queued' | 'fetching' | 'composing' | 'ready';

/** The fields of `SourceOut` the pour needs (see openapi.json). */
export interface SourceRun {
	last_run_status: string | null;
	last_run_at: string | null;
}

/** A run that is over, whatever its verdict. */
const FINISHED = new Set(['ok', 'partial', 'failed']);

export interface Work {
	stage: WorkStage;
	/** Sources whose run is over. */
	done: number;
	/** Sources the paper will fetch. */
	total: number;
	/** Where the tea aims, 0..1. */
	target: number;
	/** The sheet's serif line: one calm sentence for the whole pass. */
	headline: string;
	/** The small-caps line under it: the truthful count, or the stage. */
	detail: string;
	/** A real fraction for the rule, or null while the work is indeterminate. */
	fraction: number | null;
}

/** The level a queued job holds: present, but plainly nothing has started. */
const QUEUED = 0.04;
/** Fetching spans this band; composing starts above it and creeps below the rim. */
const FETCH_FROM = 0.1;
const FETCH_TO = 0.62;
const COMPOSING = 0.68;
/** The cup is not served until the edition exists; the scene caps before 1. */
export const RIM_CAP = 0.94;
/**
 * How fast the tea creeps above what the count proves, per second. The worker's
 * count moves in whole sources and stops when it composes; the pour must keep
 * breathing through both, or the scene looks stalled while it is not.
 */
const CREEP = 0.0035;

const HEADLINE = 'Steeping your first paper';
const READY = 'Your paper is ready.';

function counted(n: number): string {
	return `${n} ${n === 1 ? 'source' : 'sources'}`;
}

/**
 * The work for a job state and the paper's sources. `sources` is the paper's
 * linked sources with their latest run; a source fetched by an earlier attempt
 * counts as done, because the pool already holds that reading. `null` means the
 * count itself is unavailable: the scene goes indeterminate rather than print a
 * number it cannot stand behind.
 */
export function workFor(status: string, sources: readonly SourceRun[] | null): Work {
	const total = sources?.length ?? 0;
	const done = (sources ?? []).filter(
		(source) => source.last_run_status !== null && FINISHED.has(source.last_run_status)
	).length;

	if (status === 'succeeded') {
		return {
			stage: 'ready',
			done: total,
			total,
			target: 1,
			headline: READY,
			detail: 'Opening your first edition',
			fraction: 1
		};
	}

	if (status === 'pending') {
		return {
			stage: 'queued',
			done,
			total,
			target: QUEUED,
			headline: HEADLINE,
			detail: 'Queued for a worker',
			fraction: 0
		};
	}

	// A running job fetches first, then composes. The switch is the count, not a
	// guess: every source has a finished run once fetching is over.
	if (total > 0 && done < total) {
		const fraction = done / total;
		return {
			stage: 'fetching',
			done,
			total,
			target: FETCH_FROM + (FETCH_TO - FETCH_FROM) * fraction,
			headline: HEADLINE,
			detail: `Fetching ${done} of ${counted(total)}`,
			fraction
		};
	}

	return {
		stage: 'composing',
		done,
		total,
		target: COMPOSING,
		headline: HEADLINE,
		// Sources unknown (for example the list failed to load): say only what is
		// true — the worker is working — and let the rule go indeterminate.
		detail: sources === null ? 'Working' : 'Composing the page',
		fraction: null
	};
}

/**
 * Where the pour aims this frame. The count is a floor, the creep fills the wait,
 * and the level never recedes: a notch can only raise the tea. Only a finished
 * edition reaches the rim, which is why the cap sits under 1.
 */
export function aimFor(work: Work, level: number, elapsedS: number): number {
	if (work.stage === 'ready') return 1;
	const climbed = work.target + CREEP * Math.max(0, elapsedS);
	return Math.min(RIM_CAP, Math.max(level, climbed));
}

/** What the route's data says the preparing scene should show. */
export interface SceneData {
	phase: 'steeping' | 'ready';
	work: Work;
	/** The reader's path; present on `ready` so the scene can open it. */
	target: string | null;
}

/**
 * The scene for a job that is being watched. Every route that builds an edition
 * — setup and the paper controls — returns this same shape, so one scene, one
 * rule: pour while the job runs, land when it succeeds and open the edition.
 */
export function sceneFor(
	jobStatus: string | null,
	sources: readonly SourceRun[] | null,
	readerPath: string | null
): SceneData | null {
	if (jobStatus === null) return null;
	if (jobStatus === 'pending' || jobStatus === 'running') {
		return { phase: 'steeping', work: workFor(jobStatus, sources), target: null };
	}
	if (jobStatus === 'succeeded' && readerPath) {
		return { phase: 'ready', work: workFor('succeeded', null), target: readerPath };
	}
	return null;
}

/**
 * Read the scene from a route's data. The building routes put a `reveal` on
 * their data; every other route returns null, which is how the scene leaves.
 */
export function sceneFrom(data: unknown): SceneData | null {
	if (!data || typeof data !== 'object') return null;
	const reveal = (data as { reveal?: unknown }).reveal;
	if (!reveal || typeof reveal !== 'object') return null;
	const scene = reveal as Partial<SceneData>;
	if (scene.phase !== 'steeping' && scene.phase !== 'ready') return null;
	if (!scene.work || typeof scene.work !== 'object') return null;
	return {
		phase: scene.phase,
		work: scene.work as Work,
		target: typeof scene.target === 'string' ? scene.target : null
	};
}
