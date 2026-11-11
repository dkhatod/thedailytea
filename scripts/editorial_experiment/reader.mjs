import { sequencePages, checkCoverage } from './model.mjs';

const $ = selector => document.querySelector(selector);
const stage = $('#measurement');
const output = $('#pages');
const problem = $('#error');
const byId = id => document.getElementById(id);
const text = (tag, value, className = '') => {
  const node = document.createElement(tag);
  node.textContent = value || '';
  if (className) node.className = className;
  return node;
};

function makePage(item, part, kind) {
  const page = document.createElement('article');
  page.className = `sheet ${kind}`;
  page.tabIndex = -1;
  page.dataset.item = item.id;
  page.dataset.part = String(part);
  const head = document.createElement('div');
  head.className = 'paper-head';
  head.append(text('span', 'A PERSONAL PAPER / AN EDITORIAL STUDY'), text('span', 'The Daily Tea', 'masthead'), text('span', 'ISSUE 01 / THE HARBOUR'));
  const body = document.createElement('div');
  body.className = 'page-body';
  const heading = document.createElement('header');
  heading.className = 'page-heading';
  heading.append(text('p', part === 0 ? `${item.source} / ${kind === 'interrupt' ? 'ANOTHER STORY' : 'THE READING'}` : `${item.source} / CONTINUED`, 'kicker'));
  heading.append(text(part === 0 ? 'h1' : 'h2', item.title));
  if (part === 0 && item.deck) heading.append(text('p', item.deck, 'deck'));
  if (part === 0) heading.append(text('p', item.byline ? `By ${item.byline}` : item.source, 'byline'));
  const cue = document.createElement('div');
  cue.className = 'cue';
  heading.append(cue);
  const copy = document.createElement('div');
  copy.className = 'copy';
  const foot = document.createElement('div');
  foot.className = 'folio';
  foot.append(text('span', 'An edition in conversation'), text('span', '', 'page-marker'));
  body.append(heading, copy);
  page.append(head, body, foot);
  stage.append(page);
  return { page, copy, cue };
}

function blockNode(block, key) {
  let node;
  if (block.kind === 'image') {
    node = document.createElement('figure');
    // An intentional placeholder: do not fetch an untrusted or private image URL.
    node.innerHTML = '<svg viewBox="0 0 720 400" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Abstract placeholder illustration"><rect width="720" height="400" fill="#1d3c37"/><circle cx="470" cy="170" r="125" fill="#e2ad9b"/><path d="M0 235 Q155 132 305 240 T720 218 V400 H0Z" fill="#8ca28b"/><path d="M0 300 Q205 214 430 314 T720 275 V400 H0Z" fill="#c47a62"/><path d="M0 347 Q170 300 330 360 T720 332 V400 H0Z" fill="#f0dfc4"/></svg>';
    node.append(text('figcaption', `Abstract placeholder · ${block.alt || 'Source image'}`));
  } else if (block.kind === 'heading') {
    node = text('h3', block.text);
  } else if (block.kind === 'quote') {
    node = text('blockquote', block.text);
  } else if (block.kind === 'list') {
    node = document.createElement('ul');
    for (const entry of block.items || []) node.append(text('li', typeof entry === 'string' ? entry : entry.text));
  } else if (block.kind === 'paragraph') {
    node = text('p', block.text);
  } else {
    throw new Error(`Unsupported source block ${key}: ${block.kind}`);
  }
  node.dataset.block = key;
  return node;
}

function overflowing(copy) {
  return copy.scrollWidth > copy.clientWidth + 1 || copy.scrollHeight > copy.clientHeight + 1;
}

function composeItem(item, kind) {
  const pages = [];
  let current = makePage(item, 0, kind);
  pages.push(current);
  for (let index = 0; index < item.body.length; index++) {
    const block = blockNode(item.body[index], `${item.id}:${index}`);
    current.copy.append(block);
    if (!overflowing(current.copy)) continue;
    block.remove();
    if (!current.copy.children.length) throw new Error(`${item.id}:${index} does not fit on a page; nothing was clipped.`);
    current = makePage(item, pages.length, kind === 'cover' ? '' : kind);
    pages.push(current);
    current.copy.append(block);
    if (overflowing(current.copy)) throw new Error(`${item.id}:${index} is taller than a continuation page; nothing was clipped.`);
  }
  return pages;
}

function composeBriefs(items) {
  const label = { id: `briefs-${items[0].id}`, source: 'The edition', title: 'The small things, in brief.', byline: '' };
  const pages = [];
  let current = makePage(label, 0, 'brief-page');
  pages.push(current);
  for (const item of items) {
    const card = document.createElement('section');
    card.className = 'brief-item';
    card.append(text('p', item.source, 'brief-source'), text('h3', item.title));
    card.append(blockNode(item.body[0], `${item.id}:0`));
    current.copy.append(card);
    if (!overflowing(current.copy)) continue;
    card.remove();
    if (!current.copy.children.length) throw new Error(`${item.id}:0 does not fit on a brief page.`);
    current = makePage(label, pages.length, 'brief-page');
    pages.push(current);
    current.copy.append(card);
    if (overflowing(current.copy)) throw new Error(`${item.id}:0 does not fit on a brief continuation.`);
  }
  return pages;
}

function cueLink(cue, label, destination) {
  const link = text('a', label, 'return-link');
  link.href = `#page-${destination}`;
  link.dataset.go = String(destination);
  cue.append(link);
}

async function start() {
  const response = await fetch('./scenario.json');
  if (!response.ok) throw new Error('Could not load the local edition material.');
  const scenario = await response.json();
  const items = scenario.items;
  if (items.length < 2) throw new Error('The interruption experiment needs at least two stories.');
  await document.fonts.ready;
  const stories = [composeItem(items[0], 'cover'), composeItem(items[1], 'interrupt')];
  for (let index = 2; index < items.length;) {
    if (items[index].body.length !== 1) {
      stories.push(composeItem(items[index], ''));
      index++;
      continue;
    }
    const group = [];
    while (index < items.length && items[index].body.length === 1) group.push(items[index++]);
    stories.push(composeBriefs(group));
  }
  const pages = sequencePages(stories);
  if (stories[0].length > 1) {
    const returnIndex = pages.indexOf(stories[0][1]);
    cueLink(stories[0][0].cue, `Story continues on page ${returnIndex + 1} ↗`, returnIndex);
    cueLink(stories[1].at(-1).cue, `Return to ${items[0].title} · page ${returnIndex + 1} ↗`, returnIndex);
  }
  pages.forEach((entry, index) => {
    entry.page.id = `page-${index}`;
    entry.page.querySelector('.page-marker').textContent = `THE DAILY TEA / ${String(index + 1).padStart(2, '0')}`;
  });
  // Cues are part of the measured layout: never make them fit by hiding content.
  for (const entry of pages) if (overflowing(entry.copy)) throw new Error(`A continuation cue made ${entry.page.dataset.item} overflow.`);
  const observed = pages.flatMap(entry => [...entry.page.querySelectorAll('[data-block]')].map(node => node.dataset.block));
  const errors = checkCoverage(items, observed);
  if (errors.length) throw new Error(`Source coverage failed: ${errors.join('; ')}`);
  for (const entry of pages) output.append(entry.page);
  let current = 0;
  const show = index => {
    current = Math.max(0, Math.min(index, pages.length - 1));
    pages.forEach((entry, i) => { entry.page.hidden = i !== current; });
    $('#page-count').textContent = `${String(current + 1).padStart(2, '0')} / ${String(pages.length).padStart(2, '0')}`;
    $('#previous').disabled = $('#previous-bottom').disabled = current === 0;
    $('#next').disabled = $('#next-bottom').disabled = current === pages.length - 1;
  };
  for (const id of ['previous', 'previous-bottom']) byId(id).addEventListener('click', () => {
    show(current - 1);
    if (id.endsWith('bottom')) window.scrollTo({ top: 0, behavior: 'auto' });
  });
  for (const id of ['next', 'next-bottom']) byId(id).addEventListener('click', () => {
    show(current + 1);
    if (id.endsWith('bottom')) window.scrollTo({ top: 0, behavior: 'auto' });
  });
  output.addEventListener('click', event => {
    const link = event.target.closest('[data-go]');
    if (!link) return;
    event.preventDefault();
    show(Number(link.dataset.go));
    pages[current].page.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: 'auto' });
  });
  document.addEventListener('keydown', event => {
    if (event.target.matches('button, a, input, textarea')) return;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault();
      show(current + (event.key === 'ArrowRight' ? 1 : -1));
    }
  });
  const measuredWidth = document.documentElement.clientWidth;
  document.documentElement.style.setProperty('--scale', Math.min(1, (measuredWidth - 24) / 820));
  // A different measure needs a fresh pagination; scaling measured text would
  // keep it mathematically fitted but make it unreadable on a narrow screen.
  let resizeTimer;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (document.documentElement.clientWidth !== measuredWidth) window.location.reload();
    }, 250);
  });
  show(0);
  $('#diagnostics').textContent = `${items.length} fictional stories · ${observed.length} source blocks accounted for · ${pages.length} measured pages. One interruption is authored, not inferred.`;
  window.editionDiagnostics = { pages: pages.length, items: items.length, observed, coverageErrors: errors, interruption: stories[0].length > 1 };
}

start().catch(error => {
  problem.hidden = false;
  problem.textContent = `The edition could not be composed: ${error.message}`;
  $('#page-count').textContent = 'Composition failed';
  $('#diagnostics').textContent = 'No edition was presented as complete.';
  console.error(error);
});
