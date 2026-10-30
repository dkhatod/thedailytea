import { describe, expect, it } from 'vitest';

import { asStudyNote, editSources, patchFromStudy, tagsOf } from './adapter';
import type { NoteDraft } from './syncQueue';

function draft(properties: Record<string, unknown>[] = []): NoteDraft {
	return {
		key: 'k1',
		id: 'server-1',
		title: 'Attention needs an ending',
		body: 'Body.',
		properties,
		pending: false,
		error: null
	};
}

const TAGS = { id: 'tags', name: 'tags', type: 'list', value: 'attention, design' };
const STATUS = { id: 'p2', name: 'Status', type: 'text', value: 'seedling' };

describe('the study adapter', () => {
	it('keeps the local navigation key and exposes only a persisted identity for links', () => {
		const saved = asStudyNote(draft(), null);
		expect(saved.id).toBe('k1');
		expect(saved.linkId).toBe('server-1');
		const pending = asStudyNote({ ...draft(), id: null, pending: true }, null);
		expect(pending.id).toBe('k1');
		expect(pending.linkId).toBeNull();
	});

	it('reads tags out of the property that carries them', () => {
		expect(tagsOf([TAGS, STATUS])).toEqual(['attention', 'design']);
		expect(tagsOf([STATUS])).toEqual([]);
	});

	it('keeps tags out of the properties editor, which has its own token field', () => {
		const study = asStudyNote(draft([TAGS, STATUS]), null);

		// Shown once, as tokens.
		expect(study.tags).toEqual(['attention', 'design']);
		expect(study.properties?.map((property) => property.name)).toEqual(['Status']);
	});

	it('puts the tags back when only a property changed', () => {
		const patch = patchFromStudy(
			{ properties: [{ id: 'p3', name: 'Mood', type: 'text', value: 'curious' }] },
			[TAGS, STATUS]
		);

		const names = (patch.properties ?? []).map((property) => property.name);
		expect(names).toContain('Mood');
		expect(names).toContain('tags');
		expect(tagsOf(patch.properties ?? [])).toEqual(['attention', 'design']);
	});

	it('keeps the other properties when only the tags changed', () => {
		const patch = patchFromStudy({ tags: ['attention'] }, [TAGS, STATUS]);

		const names = (patch.properties ?? []).map((property) => property.name);
		expect(names).toContain('Status');
		expect(tagsOf(patch.properties ?? [])).toEqual(['attention']);
	});

	it('drops the tags record when every tag is removed', () => {
		const patch = patchFromStudy({ tags: [] }, [TAGS, STATUS]);

		expect((patch.properties ?? []).map((property) => property.name)).toEqual(['Status']);
	});

	it('takes sources from what the note keeps', () => {
		const study = asStudyNote(draft([]), {
			marks: [],
			sources: [{ itemId: 'i1', itemTitle: 'Town approves Main Street', itemUrl: null }],
			aside: []
		});

		expect(study.sources).toEqual(['Town approves Main Street']);
	});
});

describe('editing the one Sources list', () => {
	const attached = [{ itemId: 'i1', itemTitle: 'Town approves Main Street', itemUrl: null }];

	it('detaches a real attachment instead of writing its title into the property', () => {
		const { release, properties } = editSources([], attached, ['Town approves Main Street'], []);
		expect(release).toEqual(['i1']);
		expect(properties).toEqual([]);
	});

	it('carries a typed title the catalog does not have as a list property', () => {
		const { release, properties } = editSources(['A book I am reading'], [], [], []);
		expect(release).toEqual([]);
		expect(properties).toEqual([
			{ id: 'sources', name: 'sources', type: 'list', value: 'A book I am reading' }
		]);
	});

	it('keeps attachments out of the carried property', () => {
		const { release, properties } = editSources(
			['Town approves Main Street', 'A book I am reading'],
			attached,
			['Town approves Main Street'],
			[]
		);
		expect(release).toEqual([]);
		// Only the typed title is carried; the attachment stands on its own row.
		expect(properties).toEqual([
			{ id: 'sources', name: 'sources', type: 'list', value: 'A book I am reading' }
		]);
	});
});
