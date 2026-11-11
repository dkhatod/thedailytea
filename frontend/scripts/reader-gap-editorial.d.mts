export interface EditorialPage {
  scope: string;
  page: number;
  label: string;
  role: string | null;
  item: string | null;
  movement: 'showcase' | 'deeper' | 'quiet' | 'close';
  movement_why: string;
  fill: { used_px: number; capacity_px: number; free_px: number; share: number | null } | null;
  opens: { title: string | null; segment: string | null } | null;
  continuation: { from_page: unknown; of: string | null } | null;
  hole: { free_px: number; column_lines: number[] | null; following_pages: number; note: string } | null;
  passage: { title: string | null; drawn: boolean | null; note: string } | null;
  short: { stated: boolean; code: string | null; note: string | null } | null;
  measured: boolean;
  note: string | null;
}
export interface EditorialAsk {
  answer: string;
  sentence: string;
  [key: string]: unknown;
}
export interface EditorialReport {
  note: string;
  movement_rule: string;
  short_rule: string;
  pages: EditorialPage[];
  asks: {
    opening_invites: EditorialAsk;
    continuation_reads_as_immersion: EditorialAsk;
    same_chunk: EditorialAsk;
    edition_ends: EditorialAsk;
  };
  held: { item: string; title: string; code: string | null }[];
  briefs: { item: string; title: string; page: number }[];
  cannot_see: string[];
}
export const SHORT_SHARE: number;
export function editorialReport(plan: any, options?: {
  name?: string | null;
  shape?: string | null;
  observations?: { page: number; column_lines?: number[] | null }[];
}): EditorialReport;
