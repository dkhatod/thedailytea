import { plans } from './plan.mjs';
import { checkCoverage } from './model.mjs';

const element = (tag, value, cls = '') => {
  const e = document.createElement(tag);
  if (value != null) e.textContent = value;
  if (cls) e.className = cls;
  return e;
};
const keys = ['front-lead', 'city-hall', 'tide-study', 'ferry', 'market'];

function makeBlock(block, key) {
  let e;
  if (block.kind === 'heading') e = element('h3', block.text);
  else if (block.kind === 'paragraph') e = element('p', block.text);
  else if (block.kind === 'quote') e = element('blockquote', block.text);
  else if (block.kind === 'list') {
    e = element('ul');
    for (const x of block.items || []) e.append(element('li', typeof x === 'string' ? x : x.text));
  } else throw new Error(`Unsupported source block ${key}: ${block.kind}`);
  e.dataset.block = key;
  return e;
}

function destination(plan, item, pageIndex) {
  for (let i = pageIndex + 1; i < plan.pages.length; i++) {
    if (plan.pages[i].some(s => s.item === item && s.role !== 'image')) return i;
  }
  return null;
}

function makeSlot(slot, item, plan, pageIndex) {
  const part = element('section', null, `slot ${slot.role}`);
  const header = element('header');
  header.append(element('p', `${item.source} / ${slot.start > 0 && slot.item !== 'front-lead' ? 'CONTINUED' : slot.role === 'continuation' ? 'CONTINUED' : 'THE EDITION'}`, 'source'));
  if (slot.role !== 'lead') header.append(element('h2', item.title));
  const copy = element('div', null, 'copy');
  for (let i = slot.start; i <= slot.end; i++) copy.append(makeBlock(item.body[i], `${item.id}:${i}`));
  part.append(header);
  // A manually art-directed extraction from the selected fictional lead's own
  // survey paragraph, not an inferred relationship or an additional source block.
  if (item.id === 'front-lead' && ((plan.id === 'composed' && pageIndex === 2) || (plan.id === 'layered' && pageIndex === 3))) {
    if (!item.body[5]?.text?.includes('forty seconds longer')) throw new Error('The annotated survey fact is not present in the selected source.');
    const fact = element('aside', null, 'fact');
    fact.append(element('strong', '40 sec'), element('span', 'longer journeys through the street, according to the fictional council survey'), element('small', 'A FACT FROM THE LEAD STORY'));
    part.append(fact);
  }
  part.append(copy);
  const next = destination(plan, item.id, pageIndex);
  if (next !== null) {
    const a = element('a', `Continue this story · page ${next + 1} ↗`, 'jump');
    a.href = `#${plan.id}-page-${next + 1}`;
    a.dataset.jump = String(next);
    part.append(a);
  }
  return part;
}

function makePage(plan, pageIndex, items) {
  const slots = plan.pages[pageIndex];
  const cover = pageIndex === 0;
  const page = element('article', null, `sheet page-${pageIndex + 1}${cover ? ' cover' : ''}`);
  page.id = `${plan.id}-page-${pageIndex + 1}`;
  page.tabIndex = -1;
  page.setAttribute('aria-label', `${plan.title}, page ${pageIndex + 1}`);
  const head = element('div', null, 'sheet-head');
  head.append(element('span', 'THE EDITION / 01', 'issue'), element('span', 'The Daily Tea', 'name'), element('span', 'FICTIONAL STUDY', 'issue'));
  const body = element('div', null, 'sheet-body');
  body.append(element('div', pageIndex === 0 ? 'A paper for noticing / the streets we share' : pageIndex === 1 ? 'The reading continues / more from the edition' : pageIndex === 2 ? 'Inside the paper / stories in conversation' : 'One last look / more to discover', 'ribbon'));
  if (cover) {
    const lead = items.get('front-lead');
    const hero = element('div', null, 'hero');
    const img = element('img');
    img.src = './street.jpg';
    img.alt = 'Illustrative photograph of pedestrians crossing a street in Amsterdam, 2023; not the fictional story location.';
    img.dataset.block = 'front-lead:0';
    const title = element('div', null, 'hero-title');
    title.append(element('p', `${lead.source} / LEAD STORY`, 'tag'), element('h1', lead.title), element('p', lead.deck));
    hero.append(img, title, element('span', 'ILLUSTRATIVE PHOTO · FONS HEIJNSBROEK / CC0', 'photo-credit'));
    body.append(hero);
  }
  const storySlots = slots.filter(s => s.role !== 'image');
  const grid = element('div', null, `page-content${storySlots.length === 1 ? ' one' : ''}${storySlots.length === 3 ? ' three' : ''}`);
  for (const slot of storySlots) grid.append(makeSlot(slot, items.get(slot.item), plan, pageIndex));
  body.append(grid);
  const foot = element('footer', null, 'sheet-foot');
  foot.append(element('span', 'The Daily Tea / composition lab'), element('span', `${plan.title} / ${String(pageIndex + 1).padStart(2, '0')}`));
  page.append(head, body, foot);
  return page;
}

const isOverflow = e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1;
async function start() {
  const response = await fetch('./scenario.json');
  if (!response.ok) throw new Error('Could not load the fictional source material.');
  const raw = await response.json();
  const items = new Map(raw.items.filter(i => keys.includes(i.id)).map(i => [i.id, i]));
  if (items.size !== keys.length) throw new Error('The selected fictional material is incomplete.');
  await document.fonts.ready;
  const container = document.querySelector('#studies');
  const diagnostics = [];
  for (const [ordinal, plan] of plans.entries()) {
    const section = element('section', null, `study ${plan.id}`);
    section.id = plan.id;
    const headline = element('div', null, 'study-head');
    const identity = element('div');
    identity.append(element('p', `DIRECTION ${String(ordinal + 1).padStart(2, '0')} / ${plan.subtitle}`, 'eyebrow'), element('h2', plan.title), element('p', plan.flow));
    const controls = element('div', null, 'page-controls');
    const prev = element('button', '←'); prev.type = 'button'; prev.setAttribute('aria-label', `Previous page of ${plan.title}`);
    const count = element('span', '01 / 04'); count.setAttribute('aria-live', 'polite');
    const next = element('button', '→'); next.type = 'button'; next.setAttribute('aria-label', `Next page of ${plan.title}`);
    controls.append(prev, count, next);
    headline.append(identity, controls);
    const error = element('div', null, 'study-error'); error.hidden = true; error.setAttribute('role', 'alert');
    const frame = element('div', null, 'frame');
    const root = element('div', null, 'pages');
    const pages = plan.pages.map((_, index) => makePage(plan, index, items));
    root.append(...pages); frame.append(root); section.append(headline, error, frame); container.append(section);
    await Promise.all([...section.querySelectorAll('img')].map(image => new Promise((resolve, reject) => {
      if (image.complete) return image.naturalWidth ? resolve() : reject(new Error('Illustrative photograph failed to load.'));
      image.addEventListener('load', resolve, { once: true });
      image.addEventListener('error', () => reject(new Error('Illustrative photograph failed to load.')), { once: true });
    })));
    const coverage = checkCoverage([...items.values()], pages.flatMap(p => [...p.querySelectorAll('[data-block]')].map(e => e.dataset.block)));
    const overflow = [];
    pages.forEach((p, index) => {
      for (const e of p.querySelectorAll('.sheet-body,.hero-title,.page-content,.slot,.copy')) if (isOverflow(e)) overflow.push(`page ${index + 1}: ${e.className}`);
      if (isOverflow(p)) overflow.push(`page ${index + 1}: sheet`);
    });
    diagnostics.push({ id: plan.id, pages: pages.length, coverage, overflow, blocks: pages.flatMap(p => [...p.querySelectorAll('[data-block]')]).length });
    if (coverage.length || overflow.length) {
      error.hidden = false;
      error.textContent = `This study failed its content or fit check: ${[...coverage, ...overflow].join('; ')}. It is not a valid measured layout.`;
    }
    let current = 0;
    const show = i => {
      current = Math.max(0, Math.min(i, pages.length - 1));
      pages.forEach((p, j) => { p.hidden = j !== current; });
      count.textContent = `${String(current + 1).padStart(2, '0')} / ${String(pages.length).padStart(2, '0')}`;
      prev.disabled = current === 0; next.disabled = current === pages.length - 1;
    };
    prev.addEventListener('click', () => show(current - 1));
    next.addEventListener('click', () => show(current + 1));
    root.addEventListener('click', event => {
      const a = event.target.closest('[data-jump]');
      if (!a) return;
      event.preventDefault(); show(Number(a.dataset.jump)); pages[current].focus({ preventScroll: true });
    });
    show(0);
  }
  const scale = () => document.documentElement.style.setProperty('--scale', Math.min(1, (document.documentElement.clientWidth - 24) / 920));
  window.addEventListener('resize', scale); scale();
  window.studyDiagnostics = diagnostics;
}
start().catch(error => {
  const e = element('p', `Could not render the studies: ${error.message}`, 'study-error');
  e.setAttribute('role', 'alert'); document.querySelector('#studies').append(e);
  console.error(error);
});
