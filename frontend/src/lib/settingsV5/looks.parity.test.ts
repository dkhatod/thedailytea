import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { LOOKS } from './looks';

const read = (path: string) =>
	JSON.parse(readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8')) as Record<string, unknown>;

const rows = (read('../../../../backend/app/curated/styles/magazine/looks.json') as {
	looks: Record<string, string | number>[];
}).looks;
const tokens = read('../../../../backend/app/curated/styles/magazine/tokens.json');

function resolve(value: unknown): string {
	if (typeof value !== 'string') return String(value);
	const match = /^\{colour\.look\.([a-z_]+)\.([a-z_]+)\}$/.exec(value);
	if (!match) return value;
	const colour = tokens.colour as Record<string, Record<string, Record<string, string>>>;
	return colour.look[match[1]][match[2]];
}

describe('the Look gallery mirror', () => {
	it('names and draws exactly the style Looks', () => {
		expect(
			LOOKS.map((look) => [
				look.id, look.name, look.group, look.sentence, look.lead, look.weight,
				look.stock, look.ink, look.accent, look.second
			])
		).toEqual(
			rows.map((row) => [
				row.look_id, row.name, row.group, row.sentence, row.lead, row.weight,
				resolve(row.stock), resolve(row.ink), resolve(row.accent), resolve(row.second)
			])
		);
	});
});
