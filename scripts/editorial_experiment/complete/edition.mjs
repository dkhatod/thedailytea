import { pages as pagePlan, imageVariants } from './plan.mjs';
import { checkCoverage } from './model.mjs';

const $ = selector => document.querySelector(selector);
const node = (tag, value, cls = '') => {
  const e = document.createElement(tag);
  if (value != null) e.textContent = value;
  if (cls) e.className = cls;
  return e;
};
const sourceIds = [...new Set(pagePlan.flatMap(page => page.map(slot => slot.item)))];
function blockNode(block, key) {
  let e;
  if (block.kind === 'heading') e = node('h3', block.text);
  else if (block.kind === 'paragraph') e = node('p', block.text);
  else if (block.kind === 'quote') e = node('blockquote', block.text);
  else if (block.kind === 'list') {
    e = node('ul');
    for (const entry of block.items || []) e.append(node('li', typeof entry === 'string' ? entry : entry.text));
  } else throw new Error(`Unsupported source block ${key}: ${block.kind}`);
  e.dataset.block = key;
  return e;
}
function nextPart(itemId, index) {
  for (let i = index + 1; i < pagePlan.length; i++) if (pagePlan[i].some(s => s.item === itemId && s.role !== 'image')) return i;
  return null;
}
function story(slot, item, pageIndex) {
  const section = node('section', null, `slot ${slot.role}`);
  section.id = `part-${item.id}-${pageIndex + 1}`;
  section.tabIndex = -1;
  const header = node('header');
  header.append(node('p', `${item.source} / ${slot.role.endsWith('continuation') ? 'CONTINUED' : 'THE EDITION'}`, 'source'));
  if (slot.role !== 'lead') header.append(node('h2', item.title));
  if (slot.start === 0 && item.deck) header.append(node('p', item.deck, 'deck'));
  if (slot.start === 0 && item.byline) header.append(node('p', `By ${item.byline}`, 'byline'));
  section.append(header);
  const copy = node('div', null, 'copy');
  for (let i = slot.start; i <= slot.end; i++) copy.append(blockNode(item.body[i], `${item.id}:${i}`));
  section.append(copy);
  const next = nextPart(item.id, pageIndex);
  if (next !== null) {
    const a = node('a', `Continue this story · page ${next + 1} ↗`, 'jump');
    a.href = `#part-${item.id}-${next + 1}`;
    a.dataset.jump = String(next);
    section.append(a);
  }
  return section;
}
function makePage(index, items) {
  const page = node('article', null, `sheet page-${index + 1}`);
  page.tabIndex = -1; page.id = `page-${index + 1}`;
  page.setAttribute('aria-label', `Edition page ${index + 1}`);
  const head = node('div', null, 'paper-head');
  head.append(node('span', 'AN EXPERIMENT / 01', 'issue'), node('span', 'The Daily Tea', 'name'), node('span', 'FICTIONAL EDITION', 'issue'));
  const body = node('div', null, 'paper-body');
  const labels = ['THE FRONT / THE STREETS WE SHARE', 'INSIDE / CIVIC LIFE AND THE ARTS', 'THE BACK PAGE / PEOPLE, PLACES AND WATER'];
  body.append(node('div', labels[index], 'ribbon'));
  if (index === 0) {
    const lead = items.get('front-lead');
    const hero = node('div', null, 'feature');
    const figure = node('figure');
    const button = node('button', null, 'art-button'); button.type = 'button'; button.id = 'image-trigger'; button.setAttribute('aria-haspopup', 'dialog'); button.setAttribute('aria-controls', 'image-dialog');
    const img = node('img'); img.id = 'hero-image'; img.dataset.block = 'front-lead:0';
    button.append(img, node('span', 'VIEW THE COMPLETE IMAGE ↗'));
    const caption = node('figcaption', '', 'image-credit'); caption.id = 'image-caption';
    figure.append(button, caption);
    const title = node('div', null, 'feature-title');
    title.append(node('p', `${lead.source} / LEAD STORY`, 'tag'), node('h1', lead.title), node('p', lead.deck), node('p', `By ${lead.byline}`, 'hero-byline')); 
    hero.append(figure, title); body.append(hero);
  }
  const grid = node('div', null, 'page-grid');
  const rail = node('aside', null, 'brief-rail');
  rail.setAttribute('aria-label', 'News in brief');
  const side = node('div', null, 'side-stack');
  const main = node('div', null, 'main-stack');
  for (const slot of pagePlan[index]) {
    if (slot.role === 'image') continue;
    const part = story(slot, items.get(slot.item), index);
    if (slot.role === 'brief') rail.append(part);
    else if (index > 0 && (slot.role === 'primary' || slot.role === 'main-continuation')) main.append(part);
    else if (index > 0) side.append(part);
    else grid.append(part);
  }
  if (main.childElementCount) grid.append(main);
  if (rail.childElementCount) (index > 0 ? side : grid).append(rail);
  if (side.childElementCount) grid.append(side);
  body.append(grid);
  const foot = node('footer', null, 'paper-foot');
  foot.append(node('span', 'THE DAILY TEA / AN EDITION FOR YOU'), node('span', `A LITTLE ROOM TO NOTICE / ${String(index + 1).padStart(2, '0')}`));
  page.append(head, body, foot);
  return page;
}
function overflowing(e) { return e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1; }
async function imageLoaded(img) {
  if (img.complete) { if (!img.naturalWidth) throw new Error('The comparison image did not load.'); return; }
  await new Promise((resolve, reject) => {
    img.addEventListener('load', resolve, { once: true });
    img.addEventListener('error', () => reject(new Error('The comparison image did not load.')), { once: true });
  });
}
async function start() {
  const response = await fetch('./scenario.json');
  if (!response.ok) throw new Error('Could not load the fictional material.');
  const raw = await response.json();
  const items = new Map(raw.items.filter(i => sourceIds.includes(i.id)).map(i => [i.id, i]));
  if (items.size !== sourceIds.length) throw new Error('The selected fictional material is incomplete.');
  await document.fonts.ready;
  const root = $('#pages');
  const pages = pagePlan.map((_, i) => makePage(i, items));
  root.append(...pages);
  const observed = pages.flatMap(p => [...p.querySelectorAll('[data-block]')].map(e => e.dataset.block));
  const coverage = checkCoverage([...items.values()], observed);
  if (coverage.length) throw new Error(`Source coverage failed: ${coverage.join('; ')}`);
  const photo = $('#hero-image');
  const dialog = $('#image-dialog');
  let current = 0;
  const show = index => {
    current = Math.max(0, Math.min(index, pages.length - 1));
    pages.forEach((page, i) => { page.hidden = i !== current; });
    $('#counter').textContent = `${String(current + 1).padStart(2, '0')} / ${String(pages.length).padStart(2, '0')}`;
    $('#prev').disabled = $('#prev-bottom').disabled = current === 0;
    $('#next').disabled = $('#next-bottom').disabled = current === pages.length - 1;
  };
  for (const id of ['prev', 'prev-bottom']) $(`#${id}`).addEventListener('click', () => { show(current - 1); if (id.endsWith('bottom')) window.scrollTo({ top: 0, behavior: 'auto' }); });
  for (const id of ['next', 'next-bottom']) $(`#${id}`).addEventListener('click', () => { show(current + 1); if (id.endsWith('bottom')) window.scrollTo({ top: 0, behavior: 'auto' }); });
  root.addEventListener('click', event => {
    const a = event.target.closest('[data-jump]');
    if (!a) return;
    event.preventDefault(); show(Number(a.dataset.jump));
    const target = document.getElementById(a.hash.slice(1));
    (target || pages[current]).focus({ preventScroll: true });
  });
  $('#image-trigger').addEventListener('click', () => dialog.showModal());
  dialog.addEventListener('close', () => $('#image-trigger').focus({ preventScroll: true }));
  const imageButtons = [...document.querySelectorAll('[data-variant]')];
  const checkFit = () => {
    const previous = current;
    const over = [];
    for (let index = 0; index < pages.length; index++) {
      pages.forEach((p, i) => { p.hidden = i !== index; });
      const p = pages[index];
      for (const e of p.querySelectorAll('.paper-body,.feature-title,.page-grid,.slot,.copy,.main-stack,.side-stack,.brief-rail')) if (overflowing(e)) over.push(`page ${index + 1}: ${e.className}`);
      for (const heading of p.querySelectorAll('.copy h3[data-block]')) {
        const next = heading.nextElementSibling;
        const [id, position] = heading.dataset.block.split(':');
        if (!next || next.dataset.block !== `${id}:${Number(position) + 1}` || Math.abs(heading.getBoundingClientRect().left - next.getBoundingClientRect().left) > 1) over.push(`page ${index + 1}: stranded heading ${heading.dataset.block}`);
      }
      if (overflowing(p)) over.push(`page ${index + 1}: sheet`);
    }
    show(previous);
    return over;
  };
  const useImage = async variant => {
    imageButtons.forEach(button => { button.disabled = true; });
    photo.src = variant.src; photo.alt = variant.alt; photo.classList.toggle('contain', variant.fit === 'contain');
    $('#dialog-image').src = variant.src; $('#dialog-image').alt = variant.alt;
    $('#dialog-credit').textContent = variant.credit;
    $('#image-caption').textContent = variant.id === 'photo' ? 'ILLUSTRATIVE PHOTOGRAPH / SEE FULL IMAGE FOR CREDIT' : 'ILLUSTRATIVE GRAPHIC / FICTIONAL SURVEY';
    try {
      await imageLoaded(photo);
      const overflow = checkFit();
      window.editionDiagnostics = { variant: variant.id, pages: pages.length, blocks: observed.length, coverage, overflow };
      if (overflow.length) throw new Error(`Measured region overflow: ${overflow.join('; ')}`);
      imageButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.variant === variant.id)));
      $('#diagnostics').textContent = `${pages.length} pages · ${items.size} fictional source items · ${observed.length} source blocks accounted for. Selected image: ${variant.label.toLowerCase()}.`;
      $('#error').hidden = true;
    } catch (error) {
      $('#error').hidden = false;
      $('#error').textContent = `The selected image treatment failed: ${error.message}`;
      throw error;
    } finally { imageButtons.forEach(button => { button.disabled = false; }); }
  };
  imageButtons.forEach(button => button.addEventListener('click', () => useImage(imageVariants.find(v => v.id === button.dataset.variant)).catch(console.error)));
  document.addEventListener('keydown', event => {
    if (dialog.open || event.target.matches('button, a, input, textarea')) return;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') { event.preventDefault(); show(current + (event.key === 'ArrowRight' ? 1 : -1)); }
  });
  const scale = () => document.documentElement.style.setProperty('--scale', Math.min(1, (document.documentElement.clientWidth - 24) / 920));
  window.addEventListener('resize', scale); scale();
  show(0);
  await useImage(imageVariants[0]);
}
start().catch(error => {
  $('#error').hidden = false; $('#error').textContent = `The edition could not be composed: ${error.message}`;
  $('#counter').textContent = 'COMPOSITION FAILED';
  console.error(error);
});
