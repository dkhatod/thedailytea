import { sourceFrontmatter } from './sourceSchema';

/** A note as it exists in memory, before it becomes a file. */
export interface VaultNote {
	id: string;
	title: string;
	body: string;
	properties?: Record<string, string | undefined>;
	aliases?: string[];
}

export interface VaultWrite {
	id: string;
	path: string;
	content: string;
	action: 'create' | 'update' | 'skip';
}

export function slugify(title: string): string {
	const slug = title
		.trim()
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-+|-+$/g, '');
	return slug || 'untitled';
}

/** The vault shows titles, so files are named after them. */
export function vaultFilename(note: VaultNote): string {
	return `${slugify(note.title)}.md`;
}

function yamlValue(value: string | string[]): string {
	if (Array.isArray(value)) return `[${value.map((entry) => JSON.stringify(entry)).join(', ')}]`;
	return /^[A-Za-z0-9][A-Za-z0-9 ./-]*$/.test(value) && !value.endsWith(':') ? value : JSON.stringify(value);
}

export function noteToMarkdown(note: VaultNote): string {
	const front: Record<string, string | string[]> = { ...sourceFrontmatter(note.properties ?? {}) };
	front.aliases = note.aliases?.length ? note.aliases : undefined as unknown as string[];
	if (!front.aliases) delete front.aliases;
	front.id = note.id;
	const lines = Object.entries(front).map(([key, value]) => `${key}: ${yamlValue(value)}`);
	return ['---', ...lines, '---', '', note.body.trim(), ''].join('\n');
}

/**
 * Renaming a note must not silently break every link to it. `[[Old]]` and
 * `[[Old|shown text]]` both follow the new title.
 */
export function rewriteLinks(markdown: string, renames: Map<string, string>): string {
	return markdown.replace(/\[\[([^\]|#]+)(\|[^\]]*)?\]\]/g, (whole, target: string, alias: string | undefined) => {
		const renamed = renames.get(target.trim());
		return renamed ? `[[${renamed}${alias ?? ''}]]` : whole;
	});
}

/**
 * What writing the vault would change, computed without touching the disk so it
 * can be tested and previewed. Two notes with the same title stay separate files.
 */
export function vaultPlan(notes: VaultNote[], existing: Record<string, string>): VaultWrite[] {
	const claimed = new Map<string, string>();
	return notes.map((note) => {
		const base = vaultFilename(note);
		const content = noteToMarkdown(note);
		const owner = claimed.get(base);
		const path = owner && owner !== note.id ? base.replace(/\.md$/, ` (${slugify(note.id)}).md`) : base;
		claimed.set(base, note.id);
		const previous = existing[path];
		const action: VaultWrite['action'] = previous === undefined ? 'create' : previous === content ? 'skip' : 'update';
		return { id: note.id, path, content, action };
	});
}
