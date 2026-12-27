import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

function source(relative: string): string {
	return readFileSync(new URL(relative, import.meta.url), 'utf8');
}

describe('the first frame is the paper, not a dark desk (read-path-1)', () => {
	const layout = source('../../routes/layout.css');
	const fallback = source('./ReaderFallback.svelte');

	it('does not hide the server-rendered edition from JavaScript readers', () => {
		expect(layout).not.toMatch(/html\[data-js\]\s+\.edition-fallback\s*>\s*\*/);
		expect(layout).not.toMatch(/html\[data-js\]\s+\.edition-fallback\s*\{[^}]*background/);
		expect(fallback).toContain('class="edition-fallback"');
	});
});

describe('off-screen curated sheets skip style, layout and paint (read-path-1)', () => {
	const layout = source('../../routes/layout.css');
	const sheet = source('./Sheet.svelte');

	it('gives .curated-sheet content-visibility and an intrinsic size', () => {
		const block = layout.match(/\.curated-sheet\s*\{[^}]*\}/);
		expect(block).not.toBeNull();
		expect(block![0]).toContain('content-visibility: auto');
		expect(block![0]).toContain('contain-intrinsic-size');
	});

	it('keeps the reading spread ready and print visible', () => {
		expect(layout).toMatch(/\.curated-sheet\.is-ready\s*\{[^}]*content-visibility:\s*visible/);
		expect(layout).toMatch(/@media print\s*\{[^}]*\.curated-sheet\s*\{[^}]*content-visibility:\s*visible/);
		expect(sheet).toContain('class:is-ready={ready}');
	});

	it('fades a curated sheet in and out from the base class', () => {
		const block = layout.match(/\.curated-sheet\s*\{([^}]*)\}/);
		expect(block).not.toBeNull();
		expect(block![1]).toMatch(/transition:\s*opacity var\(--motion-fade\) var\(--motion-ease\)/);
		expect(layout).toMatch(/\.curated-sheet\.is-off\s*\{[^}]*opacity:\s*0/);
		expect(layout).not.toMatch(/\.curated-sheet\.is-off\s*\{[^}]*transition:/);
	});
});
