import { describe, expect, it, vi } from "vitest";
import { onArticleClick, onKey } from "./input";
import type { ReaderState } from "./state.svelte";

describe("curated native article buttons", () => {
  for (const key of ["Enter", " "]) {
    it(`leaves ${JSON.stringify(key)} to native button activation`, () => {
      const headline = { closest: () => null };
      const button = {
        tagName: "BUTTON",
        closest: (selector: string) =>
          selector === "[data-article-control]"
            ? button
            : selector === "h1, h2, h3"
              ? headline
              : null,
      };
      const preventDefault = vi.fn();
      const event = {
        key,
        target: button,
        preventDefault,
        defaultPrevented: false,
      } as unknown as KeyboardEvent;
      const reader = {
        settleHero: vi.fn(),
        settleScene: vi.fn(),
        cancel: vi.fn(),
        openItem: null,
        edition: { items: [] },
      } as unknown as ReaderState;
      onKey(reader, event);
      expect(preventDefault).not.toHaveBeenCalled();
    });
  }
});

import { ReaderState as State } from "./state.svelte";
import { PLACED } from "../server/fixtures";
import type { EditionPageData } from "../layout/types";

it("returns focus to the remounted article control", async () => {
  const oldControl = {
    getAttribute: () => "story",
    closest: (selector: string) =>
      selector === "[data-article-control]"
        ? oldControl
        : { getAttribute: () => "P1" },
    isConnected: false,
    focus: vi.fn(),
  };
  const newControl = {
    getAttribute: () => "story",
    closest: () => ({ getAttribute: () => "P1" }),
    focus: vi.fn(),
  };
  vi.stubGlobal("document", { activeElement: oldControl });
  try {
    const r = new State(
      { slug: "x", edition: PLACED } as EditionPageData,
      null,
    );
    await r.openArticle({ ...PLACED.items[0], itemId: "story", itemVersionId: undefined });
    r.host = {
      querySelectorAll: () => [newControl],
    } as unknown as HTMLDivElement;
    await r.closeArticle();
    expect(newControl.focus).toHaveBeenCalled();
  } finally {
    vi.unstubAllGlobals();
  }
});

it("activates the matching article on a control click, but not in the gallery", () => {
  const item = { ...PLACED.items[0], itemId: "story" };
  const focus = vi.fn();
  const control = { getAttribute: () => "story", focus };
  const target = { closest: () => control };
  const openArticle = vi.fn();
  const model = {
    edition: { items: [item] },
    openItem: null,
    gallery: false,
    openArticle,
  };
  const reader = model as unknown as ReaderState;
  const event = { target } as unknown as MouseEvent;
  onArticleClick(reader, event);
  expect(openArticle).toHaveBeenCalledWith(item, control);
  expect(focus).toHaveBeenCalled();
  model.gallery = true;
  onArticleClick(reader, event);
  expect(openArticle).toHaveBeenCalledTimes(1);
});

it.each(['ArrowLeft', 'PageUp', 'Escape'])('handles %s from an article control', (key) => {
  const control = { tagName: 'BUTTON', closest: (selector: string) => selector === '[data-article-control]' ? control : null };
  const preventDefault = vi.fn();
  const model = {
    settleHero: vi.fn(), settleScene: vi.fn(), cancel: vi.fn(), openItem: null,
    mode: 'single', stop: 'group', gi: 0, pages: [], zoomed: false,
    settingsOpen: true, endZoomSession: vi.fn(), flash: vi.fn(),
  };
  onKey(model as unknown as ReaderState, { key, target: control, preventDefault, defaultPrevented: false } as unknown as KeyboardEvent);
  expect(preventDefault).toHaveBeenCalled();
  if (key === 'Escape') expect(model.settingsOpen).toBe(false);
  else expect(model.flash).toHaveBeenCalledWith('Beginning of this edition');
});

it('restores the clicked non-active story instead of a different focused story', async () => {
  const { onPointerUp } = await import('./input');
  const item = { ...PLACED.items[0], itemId: 'clicked', itemVersionId: undefined };
  const focused = {
    closest: (selector: string) => selector === '[data-article-control]' ? focused : { getAttribute: () => 'P1' },
    getAttribute: () => 'other', isConnected: true, focus: vi.fn(),
  };
  const sheet = { getAttribute: () => 'P2' };
  const cell = { getAttribute: () => 'clicked', closest: (selector: string) => selector === '[data-sheet]' ? sheet : null };
  const hit = { closest: (selector: string) => selector === '[data-sheet], [data-page]' ? sheet : selector === '[data-item]' ? cell : selector === 'h1, h2, h3' ? hit : null };
  const clickedControl = { getAttribute: () => 'clicked', closest: () => sheet, focus: vi.fn() };
  vi.stubGlobal('document', { activeElement: focused, elementFromPoint: () => hit });
  try {
    const r = new State({ slug: 'x', edition: { ...PLACED, items: [item] } } as EditionPageData, null);
    r.interactive = () => false;
    r.drag = { x: 0, y: 0, id: 1, moved: false, cam: { ...r.cam }, grid: null };
    r.host = { querySelectorAll: () => [clickedControl], focus: vi.fn() } as unknown as HTMLDivElement;
    onPointerUp(r, { clientX: 0, clientY: 0, pointerType: 'mouse' } as PointerEvent);
    expect(r.openItem?.itemId).toBe('clicked');
    await r.closeArticle();
    expect(clickedControl.focus).toHaveBeenCalled();
    expect(focused.focus).not.toHaveBeenCalled();
  } finally { vi.unstubAllGlobals(); }
});

it.each([true, false])('restores a placed headline only when it is in the clicked cell (same cell: %s)', async (sameCell) => {
  const { onPointerUp } = await import('./input');
  const item = { ...PLACED.items[0], itemVersionId: undefined };
  const key = `${item.sectionKey}:${item.position}`;
  const sheet = { getAttribute: (name: string) => name === 'data-page' ? 'P1' : null };
  const cell = { getAttribute: (name: string) => name === 'data-item' ? key : null, closest: () => null };
  const headline = {
    closest: (selector: string) => selector === '[data-item]' ? cell : selector === 'h1, h2, h3' ? headline : selector === '[data-sheet], [data-page]' ? sheet : null,
    isConnected: true, focus: vi.fn(),
  };
  const otherCell = { getAttribute: () => key };
  const otherHeadline = { closest: (selector: string) => selector === '[data-item]' ? otherCell : null, isConnected: true, focus: vi.fn() };
  vi.stubGlobal('document', { activeElement: sameCell ? headline : otherHeadline, elementFromPoint: () => headline });
  try {
    const r = new State({ slug: 'x', edition: { ...PLACED, items: [item] } } as EditionPageData, null);
    r.interactive = () => false;
    r.drag = { x: 0, y: 0, id: 1, moved: false, cam: { ...r.cam }, grid: null };
    const stage = { focus: vi.fn(), querySelectorAll: () => [] };
    r.host = stage as unknown as HTMLDivElement;
    onPointerUp(r, { clientX: 0, clientY: 0, pointerType: 'mouse' } as PointerEvent);
    expect(r.openItem?.itemId).toBe(item.itemId);
    await r.closeArticle();
    if (sameCell) {
      expect(headline.focus).toHaveBeenCalled();
      expect(stage.focus).not.toHaveBeenCalled();
    } else {
      expect(otherHeadline.focus).not.toHaveBeenCalled();
      expect(stage.focus).toHaveBeenCalled();
    }
  } finally { vi.unstubAllGlobals(); }
});

it('falls back to the stage for a non-active curated sheet without a control', async () => {
  const { onPointerUp } = await import('./input');
  const item = { ...PLACED.items[0], itemId: 'clicked', itemVersionId: undefined };
  const sheet = { getAttribute: (name: string) => name === 'data-sheet' ? 'P2' : null };
  const page = { getAttribute: (name: string) => name === 'data-page' ? '2' : null };
  const cell = { getAttribute: (name: string) => name === 'data-item' ? 'clicked' : null, closest: (selector: string) => selector === '[data-sheet]' ? sheet : null };
  const hit = { closest: (selector: string) => selector === '[data-sheet], [data-page]' ? page : selector === '[data-item]' ? cell : selector === 'h1, h2, h3' ? hit : null };
  const otherCell = {};
  const focused = { closest: (selector: string) => selector === '[data-item]' ? otherCell : null, isConnected: true, focus: vi.fn() };
  vi.stubGlobal('document', { activeElement: focused, elementFromPoint: () => hit });
  try {
    const r = new State({ slug: 'x', edition: { ...PLACED, items: [item] } } as EditionPageData, null);
    r.interactive = () => false;
    r.drag = { x: 0, y: 0, id: 1, moved: false, cam: { ...r.cam }, grid: null };
    const stage = { focus: vi.fn(), querySelectorAll: () => [] };
    r.host = stage as unknown as HTMLDivElement;
    expect(r.activeKeys).not.toContain('P2');
    onPointerUp(r, { clientX: 0, clientY: 0, pointerType: 'mouse' } as PointerEvent);
    expect(r.openItem?.itemId).toBe('clicked');
    await r.closeArticle();
    expect(stage.focus).toHaveBeenCalled();
    expect(focused.focus).not.toHaveBeenCalled();
  } finally { vi.unstubAllGlobals(); }
});
