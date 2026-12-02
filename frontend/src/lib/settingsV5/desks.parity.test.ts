import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { DESKS } from './desks';

const STYLE = fileURLToPath(
	new URL('../../../../backend/app/curated/styles/magazine/desks.json', import.meta.url)
);
const style = JSON.parse(readFileSync(STYLE, 'utf8')) as {
	desks: { id: string; name: string; format: string }[];
};

describe('the settings section mirror', () => {
	it('names exactly the style desks in style order', () => {
		expect(DESKS.map((desk) => [desk.id, desk.name, desk.format])).toEqual(
			style.desks.map((desk) => [desk.id, desk.name, desk.format])
		);
	});
});
