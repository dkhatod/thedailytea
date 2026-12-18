/**
 * Hash-bound artifact for the curated review station.
 *
 * `prepare` runs OUTSIDE Playwright: it composes once with the owner's command,
 * records the exact inputs and the 27 outputs, and installs the result in a
 * scratch directory. The station's `beforeAll` only calls `validateArtifact`:
 * it recomputes the input digest, checks the output manifest against it, and
 * verifies every generated file. A stale or corrupt artifact is refused; it is
 * never regenerated inside a test hook.
 */

import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import {
	existsSync,
	mkdirSync,
	readFileSync,
	readdirSync,
	renameSync,
	rmSync,
	writeFileSync
} from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { REPO } from '../curated/fixture-tools.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SCRATCH = path.join(REPO, 'harness-local', 'tmp', 'curated');

export const ARTIFACT_DIR = path.join(SCRATCH, 'review-artifact');
export const INPUT_MANIFEST = path.join(SCRATCH, 'review-artifact.input.json');
export const OUTPUT_MANIFEST = path.join(SCRATCH, 'review-artifact.output.json');

const INPUT_SCHEMA = 'curated-review-input/1';
const OUTPUT_SCHEMA = 'curated-review-output/1';
const EXPECTED_BUNDLES = 26;
const EXPECTED_FILES = 27;
const INDEX_NAME = 'review-index.json';

export function sha256(bytes) {
	return createHash('sha256').update(bytes).digest('hex');
}

export function serialize(document) {
	return `${JSON.stringify(document, null, 2)}\n`;
}

function group(paths) {
	const files = [...new Set(paths)].sort();
	const digest = createHash('sha256');
	let bytes = 0;
	for (const rel of files) {
		const data = readFileSync(path.join(REPO, rel));
		bytes += data.length;
		digest.update(`${rel}\0${sha256(data)}\n`);
	}
	return { files: files.length, bytes, paths: files, sha256: digest.digest('hex') };
}

function filesUnder(relDir, { optional = false } = {}) {
	const root = path.join(REPO, relDir);
	if (!existsSync(root)) {
		if (optional) return { files: 0, bytes: 0, paths: [], sha256: 'absent' };
		throw new Error(`required input directory is missing: ${relDir}`);
	}
	const found = [];
	const walk = (dir) => {
		for (const entry of readdirSync(dir, { withFileTypes: true })) {
			const abs = path.join(dir, entry.name);
			if (entry.isDirectory()) {
				if (entry.name !== '__pycache__' && entry.name !== 'node_modules') walk(abs);
				continue;
			}
			if (!entry.isFile() || entry.name.endsWith('.pyc') || entry.name === '.DS_Store') continue;
			found.push(path.relative(REPO, abs).split(path.sep).join('/'));
		}
	};
	walk(root);
	return group(found);
}

export function buildInputManifest() {
	return {
		schema: INPUT_SCHEMA,
		groups: {
			corpus: {
				real: filesUnder('harness-local/corpus/real'),
				refetched: filesUnder('harness-local/corpus/refetched'),
				measured: filesUnder('harness-local/corpus/measured', { optional: true }),
				answer_key: filesUnder('harness-local/answer-key', { optional: true })
			},
			style: filesUnder('backend/app/curated/styles'),
			product: filesUnder('backend/app/curated'),
			fixtures: filesUnder('backend/tests/curated_fixture'),
			contract: group([
				'backend/app/curated/probes/review.py',
				'pyproject.toml',
				'uv.lock',
				'frontend/package.json',
				'frontend/tests/curated-review.e2e.ts',
				'frontend/tests/curated/fixture-tools.mjs'
			])
		}
	};
}

function buildOutputManifest(dir, inputBytes) {
	const paths = readdirSync(dir, { withFileTypes: true })
		.filter((entry) => entry.isFile())
		.map((entry) => entry.name)
		.sort();
	if (paths.length !== EXPECTED_FILES) {
		throw new Error(`the builder wrote ${paths.length} files, expected ${EXPECTED_FILES}`);
	}
	const files = paths.map((name) => {
		const bytes = readFileSync(path.join(dir, name));
		JSON.parse(bytes.toString('utf8'));
		return { path: name, bytes: bytes.length, sha256: sha256(bytes), json_valid: true };
	});
	const index = JSON.parse(readFileSync(path.join(dir, INDEX_NAME), 'utf8'));
	if (index.editions?.length !== EXPECTED_BUNDLES) {
		throw new Error(`the index lists ${index.editions?.length} editions, expected ${EXPECTED_BUNDLES}`);
	}
	return {
		schema: OUTPUT_SCHEMA,
		valid: true,
		generated_at: new Date().toISOString(),
		input_manifest_sha256: sha256(inputBytes),
		expected_bundles: EXPECTED_BUNDLES,
		expected_files_with_index: EXPECTED_FILES,
		private_editions: index.editions.filter((entry) => entry.private).length,
		files
	};
}

/**
 * Refuse a stale input binding, a corrupt manifest, or any changed output file.
 * Returns the certified output manifest and both digests; it writes nothing.
 */
export function validateArtifact({
	dir = ARTIFACT_DIR,
	inputManifestPath = INPUT_MANIFEST,
	outputManifestPath = OUTPUT_MANIFEST
} = {}) {
	if (!existsSync(outputManifestPath)) {
		throw new Error(
			`curated review artifact is missing: ${outputManifestPath}. Link harness-local/tmp/curated before the full gate (harness-local/agent-workflow/scratch/e2e-baseline/GATE-ENV.md).`
		);
	}
	const outputBytes = readFileSync(outputManifestPath);
	const output = JSON.parse(outputBytes.toString('utf8'));
	if (output.schema !== OUTPUT_SCHEMA || output.valid !== true) {
		throw new Error('the review artifact manifest is not valid');
	}
	if (output.expected_bundles !== EXPECTED_BUNDLES || output.expected_files_with_index !== EXPECTED_FILES) {
		throw new Error('the manifest does not certify 26 bundles and 27 files');
	}

	const currentBytes = serialize(buildInputManifest());
	const inputDigest = sha256(currentBytes);
	if (output.input_manifest_sha256 !== inputDigest) {
		throw new Error(
			`review artifact is stale: current inputs ${inputDigest}, artifact ${output.input_manifest_sha256}`
		);
	}
	const recordedInput = readFileSync(inputManifestPath);
	const recordedDigest = sha256(recordedInput);
	if (recordedDigest !== inputDigest) {
		throw new Error(
			`review input manifest is stale: current inputs ${inputDigest}, recorded ${recordedDigest}`
		);
	}

	const rows = output.files ?? [];
	if (rows.length !== EXPECTED_FILES) throw new Error(`expected 27 files, got ${rows.length}`);
	const names = new Set();
	for (const row of rows) {
		if (row.path !== path.basename(row.path) || names.has(row.path)) {
			throw new Error(`unsafe or duplicate artifact path: ${row.path}`);
		}
		names.add(row.path);
		const file = path.join(dir, row.path);
		if (!existsSync(file)) throw new Error(`prepared file is missing: ${row.path}`);
		const bytes = readFileSync(file);
		if (bytes.length !== row.bytes || sha256(bytes) !== row.sha256) {
			throw new Error(`prepared file hash mismatch: ${row.path}`);
		}
		if (row.json_valid !== true) throw new Error(`manifest does not certify JSON: ${row.path}`);
		JSON.parse(bytes.toString('utf8'));
	}
	if (!names.has(INDEX_NAME)) throw new Error('review index is missing from the manifest');
	const index = JSON.parse(readFileSync(path.join(dir, INDEX_NAME), 'utf8'));
	const listed = (index.editions ?? []).map((entry) => `${entry.edition_id}.json`);
	if (listed.length !== EXPECTED_BUNDLES || new Set(listed).size !== EXPECTED_BUNDLES) {
		throw new Error('the prepared index does not list 26 unique editions');
	}
	if (listed.some((name) => !names.has(name))) {
		throw new Error('the prepared index and the output manifest disagree');
	}
	return { output, inputDigest, outputDigest: sha256(outputBytes) };
}

export function prepareArtifact() {
	const started = Date.now();
	const inputBytes = serialize(buildInputManifest());
	const staging = `${ARTIFACT_DIR}.staging`;
	rmSync(staging, { recursive: true, force: true });
	mkdirSync(staging, { recursive: true });
	try {
		execFileSync('uv', ['run', 'python', '-m', 'app.curated.probes.review', '--out', staging], {
			cwd: REPO,
			stdio: 'inherit'
		});
		const output = buildOutputManifest(staging, inputBytes);
		mkdirSync(SCRATCH, { recursive: true });
		rmSync(ARTIFACT_DIR, { recursive: true, force: true });
		renameSync(staging, ARTIFACT_DIR);
		writeFileSync(`${INPUT_MANIFEST}.staging`, inputBytes);
		writeFileSync(`${OUTPUT_MANIFEST}.staging`, serialize(output));
		renameSync(`${INPUT_MANIFEST}.staging`, INPUT_MANIFEST);
		renameSync(`${OUTPUT_MANIFEST}.staging`, OUTPUT_MANIFEST);
	} catch (error) {
		rmSync(staging, { recursive: true, force: true });
		throw error;
	}
	const checked = validateArtifact();
	return {
		files: checked.output.files.length,
		bundles: checked.output.expected_bundles,
		private_editions: checked.output.private_editions,
		input_digest: checked.inputDigest,
		output_manifest_digest: checked.outputDigest,
		seconds: Math.round((Date.now() - started) / 100) / 10
	};
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
	if (process.argv[2] !== 'prepare') {
		process.stderr.write('usage: node curated-review-artifact.mjs prepare\n');
		process.exitCode = 2;
	} else {
		try {
			process.stdout.write(`${serialize(prepareArtifact())}\n`);
		} catch (error) {
			process.stderr.write(`ARTIFACT PREPARATION FAILED: ${error.message}\n`);
			process.exitCode = 1;
		}
	}
}
