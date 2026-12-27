   
                                                                          
                                                                          
                                                                             
  
                                                                        
                                                                           
                                                                           
                                                                          
                                                               
   
import {
	autoMatch,
	suggestMatches,
	type RuleMatch,
	type ShelfRule
} from './rules';
import type { SectionRow, SourceRow } from './types';

                                       

export interface ExtShorthand {
	key: string;
	label: string;
	hint: string;
	url: (handle: string) => string;
	example: string;
	aliases: readonly string[];
}

export const EXT_SHORTHANDS: readonly ExtShorthand[] = [
	{
		key: 'substack',
		label: 'Substack',
		hint: 'a newsletter',
		url: (h) => `${h}.substack.com`,
		example: 'velvetnoise',
		aliases: []
	},
	{
		key: 'youtube',
		label: 'YouTube',
		hint: 'a channel',
		url: (h) => `youtube.com/@${h}`,
		example: 'cornercinema',
		aliases: ['yt']
	},
	{
		key: 'medium',
		label: 'Medium',
		hint: 'a writer or publication',
		url: (h) => `medium.com/@${h}`,
		example: 'halftone',
		aliases: []
	},
	{
		key: 'reddit',
		label: 'Reddit',
		hint: 'a community',
		url: (h) => `reddit.com/r/${h}`,
		example: 'typography',
		aliases: []
	},
	{
		key: 'bluesky',
		label: 'Bluesky',
		hint: 'an account',
		url: (h) => `bsky.app/profile/${h}`,
		example: 'halftone.bsky.social',
		aliases: ['bsky']
	}
];

                                                                          
export const extForWord = (word: string): ExtShorthand | null => {
	const w = word.trim().toLowerCase();
	return (
		EXT_SHORTHANDS.find((e) => e.key === w || e.aliases.includes(w)) ?? null
	);
};

                                                                          
export const extListForPrefix = (prefix: string): ExtShorthand[] => {
	const q = prefix.toLowerCase();
	return EXT_SHORTHANDS.filter(
		(e) => e.key.startsWith(q) || e.aliases.some((a) => a.startsWith(q))
	);
};

   
                                                                         
                                                                      
                                            
   
export const extWaitFor = (typed: string): ExtShorthand | null => {
	const m = typed.trimStart().match(/^@(\w+)\s+$/);
	return m ? extForWord(m[1] ?? '') : null;
};

export interface ParsedShorthand {
	url: string;
	                                                                  
	via: string;
	ext: ExtShorthand;
	handle: string;
}

                                                                                 
export function parseShorthand(typed: string): ParsedShorthand | null {
	const m = typed.trim().match(/^@(\w+)[\s/:]+(\S+)$/);
	if (!m) return null;
	const ext = extForWord(m[1] ?? '');
	if (!ext) return null;
	const handle = (m[2] ?? '').replace(/^@/, '');
	const url = ext.url(handle);
	return { url, via: `${ext.label} · ${handle} → ${url}`, ext, handle };
}

                                                          

                                                                              
export const looksLikeUrl = (typed: string): boolean =>
	/^(https?:\/\/)?[\w-]+(\.[\w-]+)+(\/\S*)?$/i.test(typed.trim()) ||
	/^@[\w-]+$/.test(typed.trim());

   
                                                                          
                                                                        
                                                                       
   
export function searchLibrary(
	typed: string,
	sources: readonly SourceRow[]
): SourceRow[] {
	const tokens = typed.toLowerCase().split(/\s+/).filter(Boolean);
	if (!tokens.length) return [];
	return sources.filter((s) => {
		const haystack = [s.name, s.alias ?? '', ...s.kinds, ...s.tags]
			.join(' ')
			.toLowerCase();
		return tokens.every((t) => haystack.includes(t));
	});
}

                                        

const KIND_LABELS: Record<string, string> = {
	video: 'Video',
	newsletter: 'Newsletter',
	article: 'Writing',
	podcast: 'Podcast'
};

export const kindLabel = (kind: string): string =>
	KIND_LABELS[kind] ??
	(kind ? kind.charAt(0).toUpperCase() + kind.slice(1) : kind);

                                              
export const initialOf = (name: string): string =>
	(name.trim().charAt(0) || '?').toUpperCase();

                                                          

                                                                            
export function sectionPath(
	sectionId: string | null,
	sections: readonly SectionRow[]
): string {
	if (!sectionId) return 'Unsorted';
	const section = sections.find((s) => s.id === sectionId);
	if (!section) return 'Unsorted';
	const parent = section.parent
		? sections.find((s) => s.id === section.parent)
		: undefined;
	return parent ? `${parent.name} › ${section.name}` : section.name;
}

export interface DestinationSection {
	section: SectionRow;
	path: string;
	                                                                             
	depth: 0 | 1;
}

const byPosition = (a: SectionRow, b: SectionRow): number =>
	(a.position ?? Number.POSITIVE_INFINITY) -
	(b.position ?? Number.POSITIVE_INFINITY);

   
                                                                           
                                                                           
                                                                            
   
export function treeOrderedSections(
	sections: readonly SectionRow[]
): DestinationSection[] {
	const ids = new Set(sections.map((s) => s.id));
	const isTop = (s: SectionRow): boolean =>
		s.parent === null || !ids.has(s.parent);
	const tops = sections.filter(isTop).sort(byPosition);
	const kidsOf = (topId: string): SectionRow[] =>
		sections.filter((s) => s.parent === topId).sort(byPosition);
	const out: DestinationSection[] = [];
	for (const top of tops) {
		out.push({
			section: top,
			path: sectionPath(top.id, sections),
			depth: 0
		});
		for (const kid of kidsOf(top.id)) {
			out.push({
				section: kid,
				path: sectionPath(kid.id, sections),
				depth: 1
			});
		}
	}
	return out;
}

                                                 

export interface DestinationSuggestion {
	section: SectionRow;
	match: RuleMatch;
}

export interface DestinationModel {
	                                                               
	auto: RuleMatch | null;
	                                                                
	suggestions: DestinationSuggestion[];
	                                                                            
	allSections: DestinationSection[];
	   
                                                                          
                                                                
    
	preselectSectionId: string | null;
}

export function destinationModel(input: {
	candidate: SourceRow | null;
	sections: readonly SectionRow[];
	rules: readonly ShelfRule[];
	currentSectionId: string | null;
}): DestinationModel {
	const { candidate, sections, rules, currentSectionId } = input;
	const byId = new Map(sections.map((s) => [s.id, s]));

	const suggestions: DestinationSuggestion[] = [];
	if (candidate) {
		for (const match of suggestMatches(rules, candidate)) {
			const section = byId.get(match.params.sectionId);
			if (!section) continue;                                                 
			if (suggestions.some((s) => s.section.id === section.id)) continue;
			suggestions.push({ section, match });
		}
	}

	const current =
		currentSectionId && byId.has(currentSectionId) ? currentSectionId : null;

	return {
		auto: candidate ? autoMatch(rules, candidate) : null,
		suggestions,
		allSections: treeOrderedSections(sections),
		preselectSectionId: suggestions[0]?.section.id ?? current
	};
}
