/** Plain statements about the draft. No component state lives here (ADR-0126). */
import { summarizeDays } from '../paper/schedule';
import type { LibrarySource, MemoryReport, SourceChange, Treatment } from './types';

export const TREATMENTS: { value: Treatment; label: string }[] = [
	{ value: null, label: 'Paper decides' },
	{ value: 'always_feature', label: 'Always feature' },
	{ value: 'list_only', label: 'List only' }
];

export function treatmentLabel(value: Treatment): string {
	return TREATMENTS.find((choice) => choice.value === value)?.label ?? 'Paper decides';
}

/** "Weekdays · 07:00". A minute budget is not stored on the paper. */
export function arrivalLine(days: readonly number[], time: string): string {
	return `${summarizeDays(days)} · ${time}`;
}

/** How many source rows this draft will write. A removal counts once. */
export function changeCount(changes: Record<string, SourceChange>, daysChanged: boolean, timeChanged: boolean): number {
	const sourceChanges = Object.values(changes).filter(
		(change) => change.desk !== undefined || change.treatment !== undefined ||
			change.muted !== undefined || change.remove === true
	).length;
	return sourceChanges + (daysChanged ? 1 : 0) + (timeChanged ? 1 : 0);
}

/** The receipt names only values that are written, never a drawing. */
export function receipt(changes: Record<string, SourceChange>, days: number[], time: string): string[] {
	const lines: string[] = [`Arrival: ${arrivalLine(days, time)}`];
	for (const [id, change] of Object.entries(changes)) {
		if (change.remove) { lines.push(`${id}: removed from this paper`); continue; }
		const written: string[] = [];
		if (change.desk !== undefined) written.push(`desk ${change.desk ?? 'automatic'}`);
		if (change.treatment !== undefined) written.push(`treatment ${treatmentLabel(change.treatment)}`);
		if (change.muted !== undefined) written.push(change.muted ? 'muted' : 'unmuted');
		if (written.length) lines.push(`${id}: ${written.join(', ')}`);
	}
	return lines;
}

/** "This paper remembers 41 stories from its last 14 editions. You opened 6." */
export function memoryLine(memory: MemoryReport): string {
	const stories = memory.placed === 1 ? 'story' : 'stories';
	const editions = memory.editions === 1 ? 'edition' : 'editions';
	return `This paper remembers ${memory.placed} ${stories} from its last ${memory.editions} ${editions}. You opened ${memory.opened}.`;
}

/** Sources with a stated desk, or every source when no desk filter is set. */
export function withDesk(sources: readonly LibrarySource[], desk: string | null): LibrarySource[] {
	return sources.filter((source) => desk === null || source.desk === desk);
}
