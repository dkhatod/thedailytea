/** The study reader and backlinks use the same existing link syntax. */
import { sameTitle } from './model';

type NamedNote = { id: string; title: string };

export function inlineParts(text: string): string[] {
	return text.split(/(\[\[[^\]\n]+\]\]|\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`)/g);
}

export function resolveNoteLink<T extends NamedNote>(link: string, notes: T[]): T | undefined {
	const target = link.slice(2, -2).split('|')[0].trim();
	if (target.startsWith('id:')) return notes.find(note => note.id === target.slice(3));
	const matches = notes.filter(note => sameTitle(note.title, target));
	return matches.length === 1 ? matches[0] : undefined;
}

export function backlinks<T extends NamedNote & { body: string }>(notes: T[], targetId: string): T[] {
	// ponytail: scan loaded notes; share a lookup index only if profiling warrants it.
	return notes.filter(note => note.id !== targetId && inlineParts(note.body).some(
		part => part.startsWith('[[') && resolveNoteLink(part, notes)?.id === targetId
	));
}
