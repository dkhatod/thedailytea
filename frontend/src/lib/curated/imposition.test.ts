import { describe, expect, it } from "vitest";
import {
  A4_PAGE_SIZE,
  A4_SHEET_SIZE,
  HOME_SAFE_MARGIN_PX,
  impose,
  type Sheet,
} from "./imposition";

function grid<PageT>(sheet: Sheet<PageT>) {
  return sheet.placements.map((one) => [
    one.row,
    one.column,
    one.booklet_page,
    one.rotation_deg,
  ]);
}

describe("eight-page single-sheet imposition", () => {
  it("places the fold template with the top row rotated 180 degrees", () => {
    const sheet = impose([1, 2, 3, 4, 5, 6, 7, 8]);
    expect(grid(sheet)).toEqual([
      [0, 0, 5, 180],
      [0, 1, 4, 180],
      [0, 2, 3, 180],
      [0, 3, 2, 180],
      [1, 0, 6, 0],
      [1, 1, 7, 0],
      [1, 2, 8, 0],
      [1, 3, 1, 0],
    ]);
  });

  it("reads pages 1 through 8 in finished booklet order from the input", () => {
    const pages = ["one", "two", "three", "four", "five", "six", "seven", "eight"];
    const sheet = impose(pages);
    const ordered = [...sheet.placements].sort((a, b) => a.booklet_page - b.booklet_page);
    expect(ordered.map((one) => one.source_index)).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(ordered.map((one) => one.page)).toEqual(pages);
    expect(ordered.map((one) => one.blank)).toEqual([false, false, false, false, false, false, false, false]);
  });

  it("pads a short edition with blank backing panels after the last supplied page", () => {
    for (const count of [1, 2, 3, 4, 5]) {
      const sheet = impose(Array.from({ length: count }, (_, index) => index + 1));
      expect(sheet.placements).toHaveLength(8);
      for (const one of sheet.placements) {
        const real = one.booklet_page <= count;
        expect(one.blank).toBe(!real);
        expect(one.page).toBe(real ? one.booklet_page : null);
        expect(one.source_index).toBe(real ? one.booklet_page - 1 : null);
      }
    }
  });

  it("keeps every supplied page once by identity and never mutates the input", () => {
    for (const count of [2, 4, 8]) {
      const pages = Array.from({ length: count }, (_, index) => ({ id: index + 1 }));
      const before = JSON.stringify(pages);
      const sheet = impose(pages);
      expect(JSON.stringify(pages)).toBe(before);
      expect(pages).toHaveLength(count);
      const carried = sheet.placements.filter((one) => !one.blank).map((one) => one.page);
      expect(carried).toHaveLength(count);
      expect(new Set(carried).size).toBe(count);
      for (const page of pages) expect(carried).toContain(page);
    }
  });

  it("refuses an empty edition and more than eight pages", () => {
    expect(() => impose([])).toThrow();
    expect(() => impose([1, 2, 3, 4, 5, 6, 7, 8, 9])).toThrow();
  });

  it("states A4 landscape geometry, safe margins, folds and the centre cut", () => {
    const sheet = impose([1]);
    expect(sheet.sheet_size).toEqual(A4_SHEET_SIZE);
    expect(A4_SHEET_SIZE).toEqual({ width_px: 1123, height_px: 794 });
    expect(sheet.page_size).toEqual(A4_PAGE_SIZE);
    expect(A4_PAGE_SIZE).toEqual({ width_px: 794, height_px: 1123 });
    expect(sheet.safe_margin_px).toBe(HOME_SAFE_MARGIN_PX);
    expect(HOME_SAFE_MARGIN_PX).toBe(24);
    expect(sheet.reverse_printed).toBe(false);
    expect(sheet.fold_x_px).toEqual([1123 / 4, 1123 / 2, (1123 * 3) / 4]);
    expect(sheet.fold_y_px).toBe(794 / 2);
    expect(sheet.cut).toEqual({ x_start_px: 1123 / 4, x_end_px: (1123 * 3) / 4, y_px: 794 / 2 });
    const expectedScale = Math.min((1123 / 4 - 48) / 794, (794 / 2 - 48) / 1123);
    expect(sheet.page_scale).toBeCloseTo(expectedScale, 12);
    for (const one of sheet.placements) {
      expect(one.cell).toEqual({
        x_px: one.column * (1123 / 4),
        y_px: one.row * (794 / 2),
        w_px: 1123 / 4,
        h_px: 794 / 2,
      });
      expect(one.safe_box.x_px).toBe(one.cell.x_px + 24);
      expect(one.safe_box.y_px).toBe(one.cell.y_px + 24);
      expect(one.safe_box.w_px).toBe(one.cell.w_px - 48);
      expect(one.safe_box.h_px).toBe(one.cell.h_px - 48);
      expect(one.page_box.x_px).toBeGreaterThanOrEqual(one.safe_box.x_px);
      expect(one.page_box.y_px).toBeGreaterThanOrEqual(one.safe_box.y_px);
      expect(one.page_box.x_px + one.page_box.w_px).toBeLessThanOrEqual(
        one.safe_box.x_px + one.safe_box.w_px + 1e-9,
      );
      expect(one.page_box.y_px + one.page_box.h_px).toBeLessThanOrEqual(
        one.safe_box.y_px + one.safe_box.h_px + 1e-9,
      );
      expect(one.page_box.w_px / one.page_box.h_px).toBeCloseTo(794 / 1123, 12);
      expect(one.page_box.x_px + one.page_box.w_px / 2).toBeCloseTo(
        one.cell.x_px + one.cell.w_px / 2,
        9,
      );
      expect(one.page_box.y_px + one.page_box.h_px / 2).toBeCloseTo(
        one.cell.y_px + one.cell.h_px / 2,
        9,
      );
    }
  });

  it("is deterministic for the same input", () => {
    const pages = [1, 2, 3, 4, 5, 6, 7, 8];
    expect(impose(pages)).toEqual(impose(pages));
  });
});
