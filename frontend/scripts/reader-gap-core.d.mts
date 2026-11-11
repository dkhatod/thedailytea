export interface PageEvidence {
  page: number;
  plannedColumns: number | null;
  drawnColumns: number | null;
  columnLines: number[] | null;
  continuedOnNextPage: boolean | null;
  overflowPx: number | null;
}
export interface Finding { code: string; page: number; [key: string]: unknown }
export function assessPage(input: PageEvidence): {
  page: number;
  mechanical: 'pass' | 'fail' | 'incomplete';
  failures: Finding[];
  editorial: Finding[];
  evidence: { planned_columns: number | null; drawn_columns: number | null; column_lines: number[] | null;
    continued_on_next_page: boolean | null; overflow_px: number | null };
};
