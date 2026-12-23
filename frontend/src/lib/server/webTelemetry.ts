import { appendFile } from 'node:fs/promises';
import { join } from 'node:path';

/**
 * One web-tier request span, written as JSONL beside the API's and worker's DuckDB
 * segments in the private telemetry dir (TDT_TELEMETRY_DIR; default
 * harness-local/performance). Only the route *template*, method, status, outcome
 * and wall time are recorded: never content, titles, or URL parameters.
 */
export type WebSpan = {
	route: string;
	method: string;
	duration_ms: number;
	outcome: 'ok' | 'error';
	status: number;
};

const UNMATCHED_ROUTE = '/{unmatched}';

export const TELEMETRY_TRUE_TOKENS = ['1', 'true', 't', 'yes', 'y', 'on'];
export const TELEMETRY_FALSE_TOKENS = ['0', 'false', 'f', 'no', 'n', 'off'];
export const TELEMETRY_PROFILE_DEFAULTS: Record<string, boolean> = {
	development: true,
	test: true,
	production: false
};

function telemetryEnabled(): boolean {
	const raw = process.env.TDT_LOCAL_TELEMETRY ?? process.env.TDT_TELEMETRY;
	if (raw !== undefined) {
		const token = raw.toLowerCase();
		if (TELEMETRY_TRUE_TOKENS.includes(token)) return true;
		if (TELEMETRY_FALSE_TOKENS.includes(token)) return false;
	}
	const profile = process.env.ENVIRONMENT ?? 'development';
	return TELEMETRY_PROFILE_DEFAULTS[profile] === true;
}

/** The telemetry directory, or empty when the master switch is off. */
function telemetryDir(): string {
	if (!telemetryEnabled()) return '';
	const configured = process.env.TDT_TELEMETRY_DIR;
	if (configured !== undefined) return configured.trim();
	// dev and adapter-node both run with cwd=frontend; the repo root is one level up.
	return join(process.cwd(), '..', 'harness-local', 'performance');
}

/** A SvelteKit route id is already a template; unmatched requests share one shape. */
export function routeTemplate(routeId: string | null | undefined): string {
	return typeof routeId === 'string' && routeId.startsWith('/') ? routeId : UNMATCHED_ROUTE;
}

/** Append one span; telemetry failure must never fail the reader's request. */
export async function recordWebSpan(span: WebSpan): Promise<void> {
	const dir = telemetryDir();
	if (!dir) return;
	try {
		const line = `${JSON.stringify({ unix_ms: Date.now(), ...span })}\n`;
		await appendFile(join(dir, 'web_spans.jsonl'), line, 'utf8');
	} catch {
		// A missing or read-only telemetry dir is a dropped span, not a failed open.
	}
}

