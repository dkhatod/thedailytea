/**
 * Settings speaks the app's visual language (ADR-0043 §Design).
 *
 * A component that invents its own cream, or sets `system-ui`, is the bug this
 * guards: the surface stops matching the product one literal at a time, and no
 * other test notices because it still renders. Checked as source text because
 * the fault is a value written in a stylesheet, not a behaviour.
 */
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const DIR = join(process.cwd(), 'src/lib/settings');

/** Colours that carry meaning (health, errors) rather than identity. */
const SEMANTIC = new Set(['#54713f', '#9a670e', '#a03228']);

function files(): string[] {
	return readdirSync(DIR).filter((name) => name.endsWith('.svelte'));
}

describe('the settings design system', () => {
	it('sets no system-ui font stack', () => {
		const offenders = files().filter((name) =>
			readFileSync(join(DIR, name), 'utf8').includes('system-ui')
		);
		expect(offenders).toEqual([]);
	});

	it('sets no colour of its own', () => {
		const offenders: { file: string; colour: string }[] = [];
		for (const name of files()) {
			const text = readFileSync(join(DIR, name), 'utf8');
			for (const match of text.matchAll(/#[0-9a-fA-F]{6}\b/g)) {
				if (!SEMANTIC.has(match[0].toLowerCase())) offenders.push({ file: name, colour: match[0] });
			}
		}
		expect(offenders).toEqual([]);
	});

	it('keeps workspace tools on the shared light proofing palette', () => {
		const tokens = readFileSync(join(DIR, 'desk', 'tokens.css'), 'utf8');
		// The sheet maps the app's paper once, so one hex has one owner (RULE-010).
		expect(tokens).toContain('--pp-paper: var(--paper-sheet)');
		expect(tokens).toContain('--pp-ink: var(--paper-ink)');
		// The tools restate only what differs, so the two mappings cannot drift.
		const bar = readFileSync(join(DIR, 'desk', 'workbar.css'), 'utf8');
		const tools = bar.match(/\.workbar,[^{]*\{([^}]+)\}/)?.[1] ?? '';
		expect(tools).toContain('--pp-deep: var(--paper-ground)');
		expect(tools).not.toContain('--pp-paper');
		const utility = bar.match(/\.utility-panel \{([^}]+)\}/)?.[1] ?? '';
		expect(utility).toContain('background: var(--pp-paper)');
	});

	it('uses the approved desk study palette without recoloring the app', () => {
		const palette = readFileSync(join(DIR, 'desk', 'tokens.css'), 'utf8');
		expect(palette).toContain('.settings-sheet');
		expect(palette).toMatch(/--desk-stage:\s*#d4d0c1/);
		expect(palette).toMatch(/--desk-rail:\s*#eeeade/);
		expect(palette).toMatch(/--desk-folio:\s*#f9f7ed/);
		expect(palette).toMatch(/--desk-action:\s*#303b32/);
	});

	it('reads its ground and ink from the app tokens', () => {
		const card = readFileSync(join(DIR, 'SourceSettingsCard.svelte'), 'utf8');
		expect(card).toContain('var(--pp-paper)');
		expect(card).toContain('var(--pp-ink)');
		expect(card).toContain('var(--font-ui)');
	});
});
