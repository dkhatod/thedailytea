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

/** FNV-1a: small, dependency-free, and stable across runs. */
export function contentHash(content: string): string {
	let hash = 0x811c9dc5;
	for (let index = 0; index < content.length; index += 1) {
		hash ^= content.charCodeAt(index);
		hash = Math.imul(hash, 0x01000193) >>> 0;
	}
	return hash.toString(16).padStart(8, '0');
}

/** What we last wrote, so an outside edit is detectable. Kept beside the notes. */
export interface VaultIndex {
	version: 1;
	files: Record<string, { id: string; hash: string }>;
	/** Conflict copies we wrote, so resolving a note can take them away again. */
	conflicts: Record<string, { id: string }>;
}

export function emptyIndex(): VaultIndex {
	return { version: 1, files: {}, conflicts: {} };
}

const FRONTMATTER_ID = /^id:\s*(\S+)\s*$/m;

/** The app's own identity inside a file, if it has one. */
export function idFromContent(content: string): string | undefined {
	const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(content);
	return frontmatter ? FRONTMATTER_ID.exec(frontmatter[1])?.[1] : undefined;
}

export function conflictFilename(note: VaultNote, stamp: string): string {
	return `${slugify(note.title)} (conflict ${stamp}).md`;
}

export interface VaultDecision {
	id: string;
	title: string;
	path: string;
	content: string;
	action: 'create' | 'update' | 'skip' | 'conflict';
	/** Where the incoming version goes when the file on disk changed underneath. */
	conflictPath?: string;
}

/**
 * Decides what each note should do to the vault. The important case: a file that
 * does not match what we last wrote was edited outside the app, so the incoming
 * version goes to a conflict file and the outside edit is left untouched.
 */
export function decideWrites(notes: VaultNote[], existing: Record<string, string>, index: VaultIndex, stamp: string, force = new Set<string>()): VaultDecision[] {
	const claimed = new Map<string, string>();
	return notes.map((note) => {
		const base = vaultFilename(note);
		const owner = claimed.get(base);
		const path = owner && owner !== note.id ? base.replace(/\.md$/, ` (${slugify(note.id)}).md`) : base;
		claimed.set(base, note.id);

		const content = noteToMarkdown(note);
		const previous = existing[path];
		if (previous === undefined) return { id: note.id, title: note.title, path, content, action: 'create' };
		if (previous === content) return { id: note.id, title: note.title, path, content, action: 'skip' };

		const recorded = index.files[path];
		const ours = recorded ? recorded.id === note.id && recorded.hash === contentHash(previous) : idFromContent(previous) === note.id;
		// You chose to keep your version, so this intentional overwrite is allowed.
		if (ours || force.has(note.id)) return { id: note.id, title: note.title, path, content, action: 'update' };
		return { id: note.id, title: note.title, path, content, action: 'conflict', conflictPath: conflictFilename(note, stamp) };
	});
}
