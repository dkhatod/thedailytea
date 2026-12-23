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
