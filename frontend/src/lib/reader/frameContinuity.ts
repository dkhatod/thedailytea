import type { ReaderPage, ReaderPagePlan } from "../curated/page-plan";

/** Only a page naming exactly one story is a safe anchor. */
function stories(page: ReaderPage): Set<string> {
  return new Set([
    ...(page.blocks ?? []).map((block) => block.item_id),
    ...page.primitives
      .map((primitive) => primitive.item_id)
      .filter((id): id is string => Boolean(id)),
  ]);
}

/** Return the sole destination page for the current story, or refuse the switch. */
export function mapFramePage(
  current: ReaderPagePlan,
  index: number,
  next: ReaderPagePlan,
): number | null {
  const page = current.pages[index];
  if (!page) return null;
  const ids = stories(page);
  if (ids.size !== 1) return null;
  const id = [...ids][0];
  const matches = next.pages.flatMap((candidate, i) =>
    stories(candidate).has(id) ? [i] : [],
  );
  return matches.length === 1 ? matches[0] : null;
}

function storyIndices(pages: ReaderPage[], id: string): number[] {
  return pages.flatMap((candidate, i) => stories(candidate).has(id) ? [i] : []);
}

function storyPartTargets(
  currentPages: ReaderPage[],
  nextPages: ReaderPage[],
  index: number,
  ids: Set<string>,
): Map<string, number> {
  const targets = new Map<string, number>();
  for (const id of ids) {
    const source = storyIndices(currentPages, id);
    if (source.length < 2) continue;
    const rank = source.indexOf(index);
    if (rank < 0) continue;
    const destination = storyIndices(nextPages, id);
    if (destination.length < 2) continue;
    const expectedRank = Math.round((rank * (destination.length - 1)) / (source.length - 1));
    targets.set(
      id,
      destination[Math.min(destination.length - 1, Math.max(0, expectedRank))],
    );
  }
  return targets;
}

export function mapFramePosition(
  current: ReaderPagePlan,
  index: number,
  next: ReaderPagePlan,
): number {
  const exact = mapFramePage(current, index, next);
  if (exact !== null) return exact;
  const total = next.pages.length;
  if (total === 0) return 0;
  const currentTotal = current.pages.length;
  const expected = currentTotal > 1
    ? Math.round((index * (total - 1)) / (currentTotal - 1))
    : 0;
  const fallback = Math.min(total - 1, Math.max(0, expected));
  const page = current.pages[index];
  if (!page) return fallback;
  const ids = stories(page);
  if (ids.size === 0) return fallback;
  const parts = storyPartTargets(current.pages, next.pages, index, ids);
  let best: { index: number; matched: number; part: number; distance: number } | null = null;
  for (let i = 0; i < next.pages.length; i += 1) {
    const candidate = next.pages[i];
    const candidateIds = stories(candidate);
    let matched = 0;
    for (const id of ids) if (candidateIds.has(id)) matched += 1;
    if (matched === 0) continue;
    let part = 0;
    for (const [id, target] of parts) if (target === i) part += 1;
    const distance = Math.abs(i - expected);
    if (
      !best ||
      matched > best.matched ||
      (matched === best.matched &&
        (part > best.part ||
          (part === best.part && (distance < best.distance || (distance === best.distance && i < best.index)))))
    ) {
      best = { index: i, matched, part, distance };
    }
  }
  return best ? best.index : fallback;
}
