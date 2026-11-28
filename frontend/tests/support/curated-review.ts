import { spawn, type ChildProcess } from 'node:child_process';
import { closeSync, copyFileSync, mkdirSync, openSync, readFileSync, rmSync } from 'node:fs';
import path from 'node:path';
import { FRONTEND, writeJson } from '../curated/fixture-tools.mjs';
import { validateArtifact } from './curated-review-artifact.mjs';

/**
 * The curated review station's scratch rig, shared by the station spec's
 * composed and empty call sites. Inputs are copied and frozen here: the helper
 * owns the scratch directory, the dev server and its log, and `stop()` releases
 * all three. A failed start cleans up before it throws.
 *
 * The composed site reads a hash-bound artifact prepared OUTSIDE Playwright.
 * Validation is read-only and quick; this helper never invokes the composer.
 * Readiness is a loopback fetch with a 60 s ceiling per server; no external
 * network read is made.
 */

export interface Bundle {
	schema_version: string;
	edition_id: string;
	label: string;
	kind: string;
	reason_text: Record<string, { says: string; control: string }>;
	frames: Array<{
		frame: { frame_id: string };
		plan: { pages: Array<{ n: number; primitives: Array<{ item_id?: string | null }> }> } | null;
		refusal: string | null;
	}>;
	editorial: { features: Array<{ item_id: string; reasons: Array<{ code: string }> }> };
	items: Record<string, { title: string }>;
}

export interface ReviewStationOptions {
	/** Scratch directory the helper creates, fills and removes. */
	readonly dir: string;
	readonly port: number;
	readonly logPath: string;
	/** Loopback route that proves the dev server is answering. */
	readonly readyPath: string;
	/** A prepared, hash-bound artifact. No composition happens without one. */
	readonly artifact?: {
		readonly dir: string;
		readonly inputManifestPath: string;
		readonly outputManifestPath: string;
	};
	/** When present, copy the certified bundles and inject this refusal. */
	readonly refusal?: {
		readonly editionId: string;
		readonly reason: string;
	};
}

export interface ReviewStation {
	readonly baseUrl: string;
	readonly bundles: ReadonlyMap<string, Bundle>;
	/** Idempotent: kill the server, close the log, remove the scratch directory. */
	stop(): void;
}

type FrozenOptions = Readonly<{
	dir: string;
	port: number;
	logPath: string;
	readyPath: string;
	artifact?: Readonly<{ dir: string; inputManifestPath: string; outputManifestPath: string }>;
	refusal?: Readonly<{ editionId: string; reason: string }>;
}>;

function freeze(input: ReviewStationOptions): FrozenOptions {
	return Object.freeze({
		dir: input.dir,
		port: input.port,
		logPath: input.logPath,
		readyPath: input.readyPath,
		artifact: input.artifact
			? Object.freeze({
					dir: input.artifact.dir,
					inputManifestPath: input.artifact.inputManifestPath,
					outputManifestPath: input.artifact.outputManifestPath
				})
			: undefined,
		refusal: input.refusal
			? Object.freeze({ editionId: input.refusal.editionId, reason: input.refusal.reason })
			: undefined
	});
}

interface ReviewIndex {
	editions: Array<Record<string, unknown>>;
}

/** Validate the prepared artifact, copy its 27 files, add the refusal no fixture makes. */
function useArtifact(options: FrozenOptions): Map<string, Bundle> {
	const artifact = options.artifact;
	if (!artifact) throw new Error('curated review needs a prepared artifact; it does not compose in beforeAll');
	const checked = validateArtifact({ ...artifact });
	for (const row of checked.output.files) {
		copyFileSync(path.join(artifact.dir, row.path), path.join(options.dir, row.path));
	}

	const index = JSON.parse(readFileSync(path.join(options.dir, 'review-index.json'), 'utf8')) as ReviewIndex;
	const bundles = new Map<string, Bundle>();
	for (const entry of index.editions) {
		const id = entry.edition_id as string;
		bundles.set(
			id,
			JSON.parse(readFileSync(path.join(options.dir, `${id}.json`), 'utf8')) as Bundle
		);
	}

	const refusal = options.refusal;
	if (!refusal) return bundles;
	const sample = [...bundles.values()][0];
	const refused: Bundle = structuredClone(sample);
	refused.edition_id = refusal.editionId;
	refused.label = 'A refused day';
	refused.frames = refused.frames.map((frame) => ({ ...frame, plan: null, refusal: refusal.reason }));
	writeJson(path.join(options.dir, `${refusal.editionId}.json`), refused);
	index.editions.push({
		...index.editions[0],
		edition_id: refusal.editionId,
		label: refused.label,
		private: false,
		kind: 'fixture',
		pages: Object.fromEntries(refused.frames.map((frame) => [frame.frame.frame_id, null])),
		refusal: refusal.reason,
		badness: null,
		findings: 0
	});
	writeJson(path.join(options.dir, 'review-index.json'), index);
	return bundles;
}

async function start(options: FrozenOptions): Promise<{ baseUrl: string; child: ChildProcess; log: number }> {
	const baseUrl = `http://127.0.0.1:${options.port}`;
	const log = openSync(options.logPath, 'w');
	let child: ChildProcess | undefined;
	try {
		child = spawn(
			process.execPath,
			[
				'node_modules/vite/bin/vite.js',
				'dev',
				'--host',
				'127.0.0.1',
				'--port',
				String(options.port),
				'--strictPort'
			],
			{
				cwd: FRONTEND,
				env: { ...process.env, CURATED_FIXTURE_DIR: options.dir },
				stdio: ['ignore', log, log]
			}
		);
		const deadline = Date.now() + 60_000;
		for (;;) {
			if (Date.now() > deadline) throw new Error(`dev server did not answer on ${baseUrl}`);
			try {
				const response = await fetch(`${baseUrl}${options.readyPath}`);
				if (response.ok) return { baseUrl, child, log };
			} catch {
				// Not listening yet.
			}
			await new Promise((resolve) => setTimeout(resolve, 250));
		}
	} catch (error) {
		child?.kill();
		closeSync(log);
		rmSync(options.dir, { recursive: true, force: true });
		throw error;
	}
}

export async function prepareReviewStation(input: ReviewStationOptions): Promise<ReviewStation> {
	const options = freeze(input);
	rmSync(options.dir, { recursive: true, force: true });
	mkdirSync(options.dir, { recursive: true });

	let bundles: Map<string, Bundle>;
	try {
		bundles = options.artifact ? useArtifact(options) : new Map<string, Bundle>();
	} catch (error) {
		rmSync(options.dir, { recursive: true, force: true });
		throw error;
	}
	const { baseUrl, child, log } = await start(options);
	let stopped = false;
	return {
		baseUrl,
		bundles,
		stop() {
			if (stopped) return;
			stopped = true;
			child.kill();
			closeSync(log);
			rmSync(options.dir, { recursive: true, force: true });
		}
	};
}
