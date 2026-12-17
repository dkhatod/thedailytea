import { performance } from 'node:perf_hooks';
import type { Handle } from '@sveltejs/kit/hooks';
import { recordWebSpan, routeTemplate } from '#lib/server/webTelemetry.js';

/**
 * The web-tier span for the open-edition eval row: route template, ms and outcome
 * into TDT_TELEMETRY_DIR/web_spans.jsonl. No content and no URL parameters.
 */
export const handle: Handle = async ({ event, resolve }) => {
	const started = performance.now();
	let status = 0;
	try {
		const response = await resolve(event);
		status = response.status;
		return response;
	} finally {
		await recordWebSpan({
			route: routeTemplate(event.route.id),
			method: event.request.method,
			duration_ms: Math.max(0, performance.now() - started),
			outcome: status > 0 && status < 400 ? 'ok' : 'error',
			status
		});
	}
};

