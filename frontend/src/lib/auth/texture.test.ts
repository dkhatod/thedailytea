import { existsSync } from 'node:fs';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

/**
 * The card's paper texture is a real photograph of newspaper stock, served
 * from static/. Guard the asset and the reference so the texture cannot 404
 * silently (a missing URL would just render a flatter card).
 */
describe('the card texture asset', () => {
	const root = resolve(__dirname, '../../..');

	it('ships the texture in static/', () => {
		expect(existsSync(resolve(root, 'static/textures/newspaper.jpg'))).toBe(true);
	});

	it('is referenced by the scene', () => {
		const scene = readFileSync(resolve(root, 'src/lib/auth/AuthScene.svelte'), 'utf8');
		expect(scene).toContain('/textures/newspaper.jpg');
	});
});
