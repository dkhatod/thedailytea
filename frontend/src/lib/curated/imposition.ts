export type Rotation = 0 | 180;

export interface Size {
  width_px: number;
  height_px: number;
}

export interface Box {
  x_px: number;
  y_px: number;
  w_px: number;
  h_px: number;
}

export interface Cut {
  x_start_px: number;
  x_end_px: number;
  y_px: number;
}

export interface Placement<PageT> {
  booklet_page: number;
  source_index: number | null;
  page: PageT | null;
  blank: boolean;
  row: number;
  column: number;
  rotation_deg: Rotation;
  cell: Box;
  safe_box: Box;
  page_box: Box;
}

export interface Sheet<PageT> {
  sheet_size: Size;
  page_size: Size;
  safe_margin_px: number;
  page_scale: number;
  placements: readonly Placement<PageT>[];
  fold_x_px: readonly [number, number, number];
  fold_y_px: number;
  cut: Cut;
  reverse_printed: boolean;
}

export const A4_PAGE_SIZE: Size = { width_px: 794, height_px: 1123 };
export const A4_SHEET_SIZE: Size = { width_px: 1123, height_px: 794 };
export const HOME_SAFE_MARGIN_PX = 24;
export const PAGES_PER_SHEET = 8;

const COLUMNS = 4;
const ROWS = 2;
const GRID: readonly (readonly (readonly [number, Rotation])[])[] = [
  [
    [5, 180],
    [4, 180],
    [3, 180],
    [2, 180],
  ],
  [
    [6, 0],
    [7, 0],
    [8, 0],
    [1, 0],
  ],
];

function cell(row: number, column: number): Box {
  const width = A4_SHEET_SIZE.width_px / COLUMNS;
  const height = A4_SHEET_SIZE.height_px / ROWS;
  return { x_px: column * width, y_px: row * height, w_px: width, h_px: height };
}

function inset(box: Box, margin: number): Box {
  return {
    x_px: box.x_px + margin,
    y_px: box.y_px + margin,
    w_px: box.w_px - 2 * margin,
    h_px: box.h_px - 2 * margin,
  };
}

function pageScale(safe: Box): number {
  return Math.min(
    safe.w_px / A4_PAGE_SIZE.width_px,
    safe.h_px / A4_PAGE_SIZE.height_px,
  );
}

function pageBox(safe: Box, scale: number): Box {
  const width = A4_PAGE_SIZE.width_px * scale;
  const height = A4_PAGE_SIZE.height_px * scale;
  return {
    x_px: safe.x_px + (safe.w_px - width) / 2,
    y_px: safe.y_px + (safe.h_px - height) / 2,
    w_px: width,
    h_px: height,
  };
}

export function impose<PageT>(pages: readonly PageT[]): Sheet<PageT> {
  const ordered = [...pages];
  if (ordered.length === 0) throw new Error("an imposition needs at least one page");
  if (ordered.length > PAGES_PER_SHEET) {
    throw new Error(
      `an eight-page single sheet holds at most ${PAGES_PER_SHEET} pages; got ${ordered.length}`,
    );
  }
  const scale = pageScale(inset(cell(0, 0), HOME_SAFE_MARGIN_PX));
  const placements: Placement<PageT>[] = [];
  for (const [row, entries] of GRID.entries()) {
    for (const [column, [bookletPage, rotation]] of entries.entries()) {
      const real = bookletPage <= ordered.length;
      const sourceIndex = real ? bookletPage - 1 : null;
      const page = real ? ordered[bookletPage - 1] : null;
      const box = cell(row, column);
      const safe = inset(box, HOME_SAFE_MARGIN_PX);
      placements.push({
        booklet_page: bookletPage,
        source_index: sourceIndex,
        page,
        blank: !real,
        row,
        column,
        rotation_deg: rotation,
        cell: box,
        safe_box: safe,
        page_box: pageBox(safe, scale),
      });
    }
  }
  const sheetWidth = A4_SHEET_SIZE.width_px;
  const sheetHeight = A4_SHEET_SIZE.height_px;
  const foldX: readonly [number, number, number] = [
    sheetWidth / 4,
    sheetWidth / 2,
    (sheetWidth * 3) / 4,
  ];
  const foldY = sheetHeight / 2;
  return {
    sheet_size: A4_SHEET_SIZE,
    page_size: A4_PAGE_SIZE,
    safe_margin_px: HOME_SAFE_MARGIN_PX,
    page_scale: scale,
    placements,
    fold_x_px: foldX,
    fold_y_px: foldY,
    cut: { x_start_px: foldX[0], x_end_px: foldX[2], y_px: foldY },
    reverse_printed: false,
  };
}
