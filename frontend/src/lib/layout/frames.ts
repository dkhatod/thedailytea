export interface FrameRule {
	frameId: string;
	minWidthPx: number;
}

export type FrameSelection = readonly FrameRule[];

export const PRINT_FRAME_ID = 'a4';

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function validSelection(
	selection: FrameSelection | null | undefined
): FrameSelection | null {
	if (!selection || selection.length === 0) return null;
	const ids = new Set<string>();
	const thresholds = new Set<number>();
	let bases = 0;
	for (const rule of selection) {
		if (!rule || typeof rule.frameId !== 'string' || rule.frameId === '') return null;
		if (
			typeof rule.minWidthPx !== 'number' ||
			!Number.isInteger(rule.minWidthPx) ||
			rule.minWidthPx < 0
		) {
			return null;
		}
		if (ids.has(rule.frameId) || thresholds.has(rule.minWidthPx)) return null;
		ids.add(rule.frameId);
		thresholds.add(rule.minWidthPx);
		if (rule.minWidthPx === 0) bases += 1;
	}
	if (bases !== 1) return null;
	return [...selection].sort((a, b) => a.minWidthPx - b.minWidthPx);
}

export function frameSelectionFrom(frozen: unknown): FrameSelection | null {
	if (!isRecord(frozen) || !Array.isArray(frozen.frames)) return null;
	const rules: FrameRule[] = [];
	for (const raw of frozen.frames) {
		if (!isRecord(raw)) return null;
		if (typeof raw.frame_id !== 'string' || typeof raw.min_width_px !== 'number') return null;
		rules.push({ frameId: raw.frame_id, minWidthPx: raw.min_width_px });
	}
	return validSelection(rules) ? rules : null;
}

export function frameForWidth(
	selection: FrameSelection | null | undefined,
	width: number
): FrameRule | null {
	const ordered = validSelection(selection);
	if (!ordered || !Number.isFinite(width) || width <= 0) return null;
	let chosen: FrameRule | null = null;
	for (const rule of ordered) {
		if (rule.minWidthPx <= width) chosen = rule;
	}
	return chosen;
}

export function planUrlForFrame(planUrl: string, frameId: string): string {
	return planUrl.replace(/[^/]+$/, encodeURIComponent(frameId));
}
