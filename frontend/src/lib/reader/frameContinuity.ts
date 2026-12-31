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
  let best: { index: number; matched: number; distance: number } | null = null;
  for (let i = 0; i < next.pages.length; i += 1) {
    const candidate = next.pages[i];
    const candidateIds = stories(candidate);
    let matched = 0;
    for (const id of ids) if (candidateIds.has(id)) matched += 1;
    if (matched === 0) continue;
    const distance = Math.abs(i - expected);
    if (
      !best ||
      matched > best.matched ||
      (matched === best.matched && (distance < best.distance || (distance === best.distance && i < best.index)))
    ) {
      best = { index: i, matched, distance };
    }
  }
  return best ? best.index : fallback;
}
