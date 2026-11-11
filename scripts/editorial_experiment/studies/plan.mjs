// Art-directed study plans. Ranges are inclusive and are not automated editorial decisions.
const slot = (item, start, end, role = 'story') => ({ item, start, end, role });
const opening = [slot('front-lead', 0, 0, 'image'), slot('front-lead', 1, 2, 'lead'), slot('ferry', 0, 0, 'brief')];
export const plans = [
  { id: 'composed', title: 'The composed front', subtitle: 'Many things, one confident page', flow: 'The lead continues across pages 1–3, sharing the paper with other stories.', pages: [
    opening,
    [slot('front-lead', 3, 5, 'continuation'), slot('city-hall', 0, 2, 'story')],
    [slot('front-lead', 6, 7, 'continuation'), slot('city-hall', 3, 6, 'continuation')],
    [slot('tide-study', 0, 6, 'feature'), slot('market', 0, 0, 'brief')],
  ] },
  { id: 'conversation', title: 'The visual conversation', subtitle: 'An image, a voice, an encounter', flow: 'Another story takes page 2; the lead returns on page 3.', pages: [
    opening,
    [slot('city-hall', 0, 4, 'feature'), slot('market', 0, 0, 'brief')],
    [slot('front-lead', 3, 7, 'continuation'), slot('tide-study', 0, 2, 'story')],
    [slot('city-hall', 5, 6, 'continuation'), slot('tide-study', 3, 6, 'continuation')],
  ] },
  { id: 'layered', title: 'The layered paper', subtitle: 'An edition with a pulse', flow: 'The lead pauses after page 2 and returns on page 4.', pages: [
    opening,
    [slot('front-lead', 3, 5, 'continuation'), slot('city-hall', 0, 2, 'story')],
    [slot('city-hall', 3, 6, 'continuation'), slot('tide-study', 0, 2, 'story'), slot('market', 0, 0, 'brief')],
    [slot('front-lead', 6, 7, 'continuation'), slot('tide-study', 3, 6, 'continuation')],
  ] },
];
export function keysForPlan(plan) {
  return plan.pages.flatMap(page => page.flatMap(({ item, start, end }) => Array.from({length: Math.max(0, end-start+1)}, (_,i) => `${item}:${start+i}`)));
}
