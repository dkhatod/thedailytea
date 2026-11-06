import type { SourceChoice } from './data';

/** The draft owns aliases; a missing lookup result never removes one. */
export function selectedSources(aliases: string[], sources: SourceChoice[]) {
	const byAlias = new Map(sources.map((source) => [source.alias, source]));
	return aliases.map((alias) => {
		const source = byAlias.get(alias);
		return { alias, name: source?.name ?? alias, missing: !source };
	});
}
