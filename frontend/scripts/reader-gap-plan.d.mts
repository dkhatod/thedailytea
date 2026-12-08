export interface PlanFinding {
  code: string;
  scope: string;
  detail: string;
  item?: string | null;
  page?: number;
  label?: string;
  block?: number;
  [key: string]: unknown;
}
export interface PlanNote {
  code: string;
  scope: string;
  detail: string;
  [key: string]: unknown;
}
export interface FreeSpace {
  scope: string;
  unit: string;
  pages: number;
  unmeasured: { page: number; label: string; role: string | null }[];
  capacity_px: number;
  used_px: number;
  free_px: number;
}
export interface DrawnPages {
  labels: string[];
  count: number;
}
export interface PlanReport {
  scope: string;
  findings: PlanFinding[];
  notes: PlanNote[];
  recorded: PlanFinding[];
  close_page: { page: number; label: string } | null;
  free_space: FreeSpace | null;
  reference_free_space: FreeSpace | null;
}
export function pageLabel(index: number): string;
export function labelOf(plan: any, index: number): string;
export function itemOf(page: any, lead: string | null): string | null;
export function leadItem(plan: any): string | null;
export function bodyRows(page: any): any[];
export function planName(plan: any, options?: { name?: string | null; shape?: string | null }): string;
export function checkAccounting(plan: any, scope: string): { findings: PlanFinding[]; notes: PlanNote[]; checked: number };
export function checkReadingOrder(plan: any, scope: string): { findings: PlanFinding[]; recorded: PlanFinding[] };
export function checkHeads(plan: any, scope: string, drawn?: ({ heads?: string[] } | null)[] | null): { findings: PlanFinding[] };
export function checkPageCount(plan: any, scope: string, drawn?: DrawnPages | null):
  { findings: PlanFinding[]; notes: PlanNote[]; close_page: { page: number; label: string } | null };
export function freeSpace(plan: any, scope: string): FreeSpace;
export function compareFreeSpace(plan: any, scope: string, reference: any, referenceScope: string | null):
  { findings: PlanFinding[]; notes: PlanNote[]; free: FreeSpace; reference_free: FreeSpace | null };
export function checkPlan(plan: any, options?: {
  name?: string | null;
  shape?: string | null;
  reference?: any;
  referenceName?: string | null;
  drawn?: DrawnPages | null;
  drawnPages?: ({ heads?: string[] } | null)[] | null;
}): PlanReport;
