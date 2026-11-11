// Fixed art-directed ranges for this fictional comparison, not automatic composition.
const slot = (item, start, end, role) => ({ item, start, end, role });
export const pages = [
  [slot('front-lead', 0, 0, 'image'), slot('front-lead', 1, 6, 'lead'), slot('ferry', 0, 0, 'brief'), slot('market', 0, 0, 'brief'), slot('weather', 0, 0, 'brief'), slot('notice', 0, 0, 'brief')],
  [slot('city-hall', 0, 6, 'primary'), slot('front-lead', 7, 7, 'main-continuation'), slot('theatre', 0, 2, 'story'), slot('gallery', 0, 1, 'story')],
  [slot('tide-study', 0, 6, 'primary'), slot('gallery', 2, 5, 'continuation'), slot('poet', 0, 0, 'brief'), slot('winner', 0, 0, 'brief'), slot('result', 0, 0, 'brief')],
];
export const imageVariants = [
  { id: 'photo', label: 'Illustrative photograph', src: './street.jpg', fit: 'cover', alt: 'Pedestrians crossing a street in Amsterdam in 2023. The photograph is illustrative and does not depict the fictional story.', credit: 'Fons Heijnsbroek, Amsterdam, 2023 · CC0 / Wikimedia Commons. Illustrative; not the fictional location.' },
  { id: 'graphic', label: 'Information-bearing graphic', src: './survey.svg', fit: 'contain', alt: 'Fictional council survey: journeys through the street took forty seconds longer, and the number of people stopping to talk roughly doubled.', credit: 'Experimental graphic from the fictional lead story’s council survey. Not a graphic supplied by a source.' },
];
export const sourceKeys = plan => plan.flatMap(page => page.flatMap(({item, start, end}) => Array.from({length: end - start + 1}, (_, i) => `${item}:${start + i}`)));
