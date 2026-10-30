/** The study reader and backlinks use the same existing link syntax. */
import { sameTitle } from './model';

type NamedNote = { id: string; linkId?: string | null; title: string };

/** Aliases containing syntax delimiters cannot be represented faithfully. */
export function noteLink(id: string, title: string): string {
	const alias = title && title.trim() === title && !/[|\]\r\n]/.test(title) ? `|${title}` : '';
	return `[[id:${id}${alias}]]`;
}

export function inlineParts(text: string): string[] {
	return text.split(/(\[\[[^\]\n]+\]\]|\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`)/g);
}

export function resolveNoteLink<T extends NamedNote>(link: string, notes: T[]): T | undefined {
	const target = link.slice(2, -2).split('|')[0].trim();
	if (target.startsWith('id:')) return notes.find(note => (note.linkId === undefined ? note.id : note.linkId) === target.slice(3));
	const matches = notes.filter(note => sameTitle(note.title, target));
	return matches.length === 1 ? matches[0] : undefined;
}

export function backlinks<T extends NamedNote & { body: string }>(notes: T[], targetId: string): T[] {
	// ponytail: scan loaded notes; share a lookup index only if profiling warrants it.
	return notes.filter(note => note.id !== targetId && inlineParts(note.body).some(
		part => part.startsWith('[[') && resolveNoteLink(part, notes)?.id === targetId
	));
}

/** The parts of a `[[…]]` token that a collapsed link hides. */
export interface LinkCollapse {
	/** First character of the token. */
	start: number;
	/** First character of the visible label. */
	labelStart: number;
	/** One past the last character of the visible label. */
	labelEnd: number;
	/** One past the last character of the token. */
	end: number;
}

/**
 * Which links to collapse to their label, and where the label sits.
 *
 * A link the selection touches keeps its raw source, so the reader can edit the
 * target; every other link shows only its label, like the live preview does for
 * `**bold**`. This is presentation only — the document keeps the full token.
 */
export function collapsibleLinks(text: string, from: number, to: number): LinkCollapse[] {
	const links: LinkCollapse[] = [];
	const pattern = /\[\[[^\]\n]+\]\]/g;
	for (let match = pattern.exec(text); match; match = pattern.exec(text)) {
		const start = match.index;
		const end = start + match[0].length;
		if (from <= end && to >= start) continue;
		const inner = match[0].slice(2, -2);
		const bar = inner.indexOf('|');
		// Hide the `[[` and, when present, the `id:<uuid>|` target before the label.
		const labelStart = bar >= 0 ? start + 2 + bar + 1 : start + 2;
		links.push({ start, labelStart, labelEnd: end - 2, end });
	}
	return links;
}
