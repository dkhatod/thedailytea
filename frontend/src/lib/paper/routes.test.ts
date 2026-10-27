import { describe, expect, it } from 'vitest';
import { readerBase, readerPath, settingsPath, sourceSettingsPath } from './routes';

const PAPER = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

describe('readerPath', () => {
	it('builds the reader URL from the paper id and the edition number', () => {
		expect(readerPath(PAPER, 7)).toBe(`/papers/${PAPER}/editions/7`);
	});
});

describe('readerBase', () => {
	it('is the paper reader root that edition numbers hang off', () => {
		expect(readerBase(PAPER)).toBe(`/papers/${PAPER}/editions`);
	});
});

describe('settingsPath', () => {
	it('is the paper settings page', () => {
		expect(settingsPath(PAPER)).toBe(`/papers/${PAPER}/settings`);
	});
});

describe('sourceSettingsPath', () => {
	it('escapes the id and points at the sources route', () => {
		expect(sourceSettingsPath('a/b')).toBe('/sources?settings=a%2Fb');
	});
});
