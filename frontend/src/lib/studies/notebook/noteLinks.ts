/** The study reader and backlinks use the same existing link syntax. */
import { normalise, sameTitle } from './model';

type NamedNote = { id: string; linkId?: string | null; title: string };

/** A link as the document stores it. Title-first, like Obsidian, so the source reads
 *  `[[A stopping point]]` rather than an id nobody can read. Fall back to the id form
 *  only when the title cannot be expressed (delimiters, padding) or is not unique, so
 *  the link stays resolvable. */
export function noteLink(id: string, title: string, notes?: readonly { title: string }[]): string {
	const representable = title && title.trim() === title && !/[|\]\r\n]/.test(title);
	if (!representable) return `[[id:${id}]]`;
	const shared = notes ? notes.filter(note => sameTitle(note.title, title)).length > 1 : false;
	return shared ? `[[id:${id}|${title}]]` : `[[${title}]]`;
}

/** Point links that named `oldTarget` at `newTarget`, keeping any alias. A rename
 *  keeps its inbound links, like Obsidian. Raw id links are left alone — they never
 *  depend on a title. */
export function retargetLinks(body: string, oldTarget: string, newTarget: string): string {
	return body.replace(/\[\[([^\]|\n]+)(\|[^\]\n]*)?\]\]/g, (link, target: string, alias: string | undefined) => {
		const wanted = target.trim();
		if (wanted.startsWith('id:')) return link;
		return sameTitle(wanted, oldTarget) ? `[[${newTarget}${alias ?? ''}]]` : link;
	});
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
	// One index per scan. Resolving every link against every note made this cubic, and
	// it runs on every keystroke while the links tab is open: 409 ms at 500 notes.
	const byTitle = new Map<string, T>();
	const shared = new Set<string>();
	const byLinkId = new Map<string | null, T>();
	for (const note of notes) {
		const title = normalise(note.title);
		if (shared.has(title)) continue;
		if (byTitle.has(title)) {
			// Two notes with one title resolve to neither, exactly as resolveNoteLink says.
			byTitle.delete(title);
			shared.add(title);
			continue;
		}
		byTitle.set(title, note);
		byLinkId.set(note.linkId === undefined ? note.id : note.linkId, note);
	}
	const resolvesTo = (part: string): string | undefined => {
		const inner = part.slice(2, -2);
		const bar = inner.indexOf('|');
		const wanted = (bar < 0 ? inner : inner.slice(0, bar)).trim();
		if (wanted.startsWith('id:')) return byLinkId.get(wanted.slice(3))?.id;
		if (shared.has(normalise(wanted))) return undefined;
		return byTitle.get(normalise(wanted))?.id;
	};
	return notes.filter(note => note.id !== targetId && inlineParts(note.body).some(
		part => part.startsWith('[[') && resolvesTo(part) === targetId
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

/** Every `[[…]]` token in the text, with the bounds of the label it shows. */
export function noteLinkTokens(text: string): LinkCollapse[] {
	const links: LinkCollapse[] = [];
	const pattern = /\[\[[^\]\n]+\]\]/g;
	for (let match = pattern.exec(text); match; match = pattern.exec(text)) {
		const start = match.index;
		const end = start + match[0].length;
		const inner = match[0].slice(2, -2);
		const bar = inner.indexOf('|');
		// Hide the `[[` and, when present, the `id:<uuid>|` target before the label.
		const labelStart = bar >= 0 ? start + 2 + bar + 1 : start + 2;
		links.push({ start, labelStart, labelEnd: end - 2, end });
	}
	return links;
}

/** True when the selection touches the token, so the reader is editing it. */
export function isEditing(link: LinkCollapse, from: number, to: number): boolean {
	return from <= link.end && to >= link.start;
}

/**
 * Which links to collapse to their label, and where the label sits.
 *
 * A link the selection touches keeps its raw source, so the reader can edit the
 * target; every other link shows only its label, like the live preview does for
 * `**bold**`. This is presentation only — the document keeps the full token.
 */
export function collapsibleLinks(text: string, from: number, to: number): LinkCollapse[] {
	return noteLinkTokens(text).filter(link => !isEditing(link, from, to));
}
