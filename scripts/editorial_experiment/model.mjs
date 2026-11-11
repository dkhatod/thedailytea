// Logical source-block checks are independent of the page renderer.
export function sequencePages(stories) {
  if (stories.length < 2 || stories[0].length < 2) return stories.flat();
  return [stories[0][0], ...stories[1], ...stories[0].slice(1), ...stories.slice(2).flat()];
}

export function checkCoverage(items, observed) {
  const problems = [];
  const expected = items.flatMap(item => item.body.map((_, index) => `${item.id}:${index}`));
  const counts = new Map();
  for (const key of observed) counts.set(key, (counts.get(key) || 0) + 1);
  for (const key of expected) if (counts.get(key) !== 1) problems.push(`${key}: expected once, got ${counts.get(key) || 0}`);
  for (const key of counts.keys()) if (!expected.includes(key)) problems.push(`${key}: unexpected block`);
  for (const item of items) {
    const actual = observed.filter(key => key.startsWith(`${item.id}:`));
    const order = item.body.map((_, index) => `${item.id}:${index}`).filter(key => counts.has(key));
    if (actual.join('|') !== order.join('|')) problems.push(`${item.id}: story blocks out of order`);
  }
  return problems;
}
