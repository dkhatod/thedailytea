/** The flat no-JS form names become one change per source (ADR-0126). */
import { DESKS } from './desks';
import type { SourceChange, Treatment } from './types';

const TREATMENT_VALUES: Record<string, Treatment> = {
	auto: null,
	always: 'always_feature',
	list: 'list_only'
};

export function changesFrom(form: FormData): Record<string, SourceChange> {
	const changes: Record<string, SourceChange> = {};
	for (const [key, entry] of form) {
		const raw = typeof entry === 'string' ? entry : '';
		const [kind, ...rest] = key.split(':');
		const id = rest.join(':');
		if (!id || (kind !== 'desk' && kind !== 'treatment' && kind !== 'remove')) continue;
		if (kind === 'desk') {
			if (raw !== 'auto' && raw !== '' && !DESKS.some((desk) => desk.id === raw)) continue;
			(changes[id] ??= {}).desk = raw === 'auto' || raw === '' ? null : raw;
		} else if (kind === 'treatment') {
			if (!(raw in TREATMENT_VALUES)) continue;
			(changes[id] ??= {}).treatment = TREATMENT_VALUES[raw];
		} else if (raw === 'on') {
			(changes[id] ??= {}).remove = true;
		}
	}
	return changes;
}
