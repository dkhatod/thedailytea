   
                                                                       
  
                                                                       
                                                                         
                                                                      
                                                                 
                                                                           
                       
  
                                                                         
                                                                          
                                                         
   
import type { SourceRow } from './types';

export type RuleMode = 'suggest' | 'auto';
export type ConditionField = 'kind' | 'label' | 'name' | 'title' | 'domain';
export type ConditionOp = 'is' | 'contains';

export interface RuleCondition {
	field: ConditionField;
	op: ConditionOp;
	value: string;
}

export interface ShelfRule {
	id: string;
	sectionId: string;
	mode: RuleMode;
	conditions: RuleCondition[];
	enabled: boolean;
}

                                                                             
export interface RuleMatch {
	kind: 'rule_match';
	code: 'shelf_rule';
	params: {
		ruleId: string;
		sectionId: string;
		mode: RuleMode;
		conditions: RuleCondition[];
	};
	rule: ShelfRule;
}

export const FIELD_LABELS: Record<ConditionField, string> = {
	kind: 'Kind',
	label: 'Label contains',
	name: 'Name contains',
	title: 'Piece title contains',
	domain: 'Web address contains'
};

const lower = (s: string) => s.toLowerCase();
const anyMatch = (haystacks: string[], op: ConditionOp, value: string): boolean => {
	const v = lower(value.trim());
	if (!v) return false;
	return haystacks.some((h) => (op === 'is' ? lower(h) === v : lower(h).includes(v)));
};

export function conditionMatches(cond: RuleCondition, s: SourceRow): boolean {
	switch (cond.field) {
		case 'kind':
			return anyMatch(s.kinds, cond.op, cond.value);
		case 'label':
			return anyMatch(s.tags, cond.op, cond.value);
		case 'name':
			return anyMatch([s.name, s.alias ?? ''], cond.op, cond.value);
		case 'title': {
			                                                                 
			                                                      
			const titles = s.recentTitles.length ? s.recentTitles : [s.name, s.alias ?? ''];
			return anyMatch(titles, cond.op, cond.value);
		}
		case 'domain': {
			if (!s.url) return false;
			let host = s.url;
			try { host = new URL(s.url).hostname || s.url; } catch {                }
			return anyMatch([host, s.url], cond.op, cond.value);
		}
	}
}

export function ruleMatches(rule: ShelfRule, s: SourceRow): boolean {
	if (!rule.enabled || !rule.conditions.length) return false;
	return rule.conditions.every((c) => conditionMatches(c, s));
}

const toMatch = (rule: ShelfRule): RuleMatch => ({
	kind: 'rule_match',
	code: 'shelf_rule',
	params: {
		ruleId: rule.id,
		sectionId: rule.sectionId,
		mode: rule.mode,
		conditions: rule.conditions
	},
	rule
});

                                                                    
export function matchesFor(rules: readonly ShelfRule[], s: SourceRow): RuleMatch[] {
	return rules.filter((r) => ruleMatches(r, s)).map(toMatch);
}

                                                                            
export function autoMatch(rules: readonly ShelfRule[], s: SourceRow): RuleMatch | null {
	return matchesFor(rules, s).find((m) => m.params.mode === 'auto') ?? null;
}

   
                                                                         
                                                                      
                                             
   
export function suggestMatches(rules: readonly ShelfRule[], s: SourceRow): RuleMatch[] {
	const seen = new Set<string>();
	const out: RuleMatch[] = [];
	for (const m of matchesFor(rules, s)) {
		if (m.params.mode !== 'suggest') continue;
		if (seen.has(m.params.sectionId)) continue;
		seen.add(m.params.sectionId);
		out.push(m);
	}
	return out;
}

export interface SweepMove {
	sourceId: string;
	sectionId: string;
	reason: RuleMatch;
}

   
                                                                         
                                                                
   
export function sweepUnsorted(rules: readonly ShelfRule[], sources: readonly SourceRow[]): SweepMove[] {
	const moves: SweepMove[] = [];
	for (const s of sources) {
		if (!s.inPaper || s.desk !== null) continue;
		const m = autoMatch(rules, s);
		if (m) moves.push({ sourceId: s.id, sectionId: m.params.sectionId, reason: m });
	}
	return moves;
}

                                                             
export function matchCounts(
	rules: readonly ShelfRule[],
	sources: readonly SourceRow[]
): { unfiled: number; placed: number }[] {
	return rules.map((rule) => {
		let unfiled = 0;
		let placed = 0;
		for (const s of sources) {
			if (!s.inPaper || !ruleMatches(rule, s)) continue;
			if (s.desk === null) unfiled++;
			else if (s.desk !== rule.sectionId) placed++;
		}
		return { unfiled, placed };
	});
}

export function newRuleId(): string {
	return 'r' + Date.now().toString(36) + Math.floor(Math.random() * 1e4).toString(36);
}

                                                                              
export function conditionLine(cond: RuleCondition): string {
	const v = cond.value.trim();
	if (!v) return FIELD_LABELS[cond.field];
	if (cond.field === 'kind') return cond.op === 'is' ? `Kind is ${v}` : `Kind contains “${v}”`;
	if (cond.field === 'label') return cond.op === 'is' ? `Label is “${v}”` : `Label contains “${v}”`;
	if (cond.field === 'name') return cond.op === 'is' ? `Name is “${v}”` : `Name contains “${v}”`;
	if (cond.field === 'title') return `Piece title contains “${v}”`;
	return `Web address contains “${v}”`;
}
