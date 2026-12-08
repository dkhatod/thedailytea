/**
 * Breaking a real page on purpose, from outside it.
 *
 * The audit's own unit tests prove the helper judges the observations it is handed. They say nothing
 * about whether the browser hands it the observations a real paper would produce — so this module
 * injects one defect at a time into a pinned plan rendering in the real reader, and the audit is
 * then asked to fail for that defect and no other. Nothing here is imported by the reader, touches a
 * component, or runs unless `--fault=<name>` asks for it: a clean run takes the same code path and
 * reads the same pixels as before this file existed.
 *
 * Each fault states what it breaks (`why`), the finding that must appear (`required`), the findings
 * that may honestly appear beside it (`may`), and whether the page is expected to be unobservable
 * (`unobservable`). `setup` arms network-level faults before the first request; `apply` runs once on
 * the loaded plan; `touch` runs on each sheet after its tab is opened, because the reader re-renders
 * a sheet on activation and an inline style written before that is written into a dead node. A fault whose `required` finding is missing is a hole in the audit, not in the
 * seam.
 */

/** The five defects, one at a time. Each acts on the loaded plan, before any rect is read. */
export const FAULTS = {
  'overlap-headline': {
    why: 'Every headline is pulled down over the line of body text that follows it, so two elements print in one place.',
    required: ['reader.text-overlap'],
    may: ['reader.region-overflow'],
    unobservable: false,
    // A style sheet, not an inline style: the reader re-renders a sheet when its tab opens, and a
    // style written into a node before that is written into a node that is about to be replaced.
    apply: async (page) => {
      await page.addStyleTag({ content:
        'article[data-page] [data-item] .story-headline { margin-bottom: -34px !important; }' });
      return 'every headline pulled 34px over the body text below it';
    }
  },
  'region-overflow': {
    why: 'One placement prints more ink than the rows it was allocated, inside its own sheet.',
    required: ['reader.region-overflow'],
    may: ['reader.overflow', 'reader.text-overlap'],
    unobservable: false,
    // Per sheet, after its tab is open, for the same reason as the overlap fault: activation
    // re-renders the sheet and an inline style written earlier is gone by the time it is measured.
    touch: async (page, label) => page.evaluate((key) => {
      const sheet = document.querySelector(`article[data-page="${key}"]`);
      const grid = sheet?.querySelector(':scope > .grid');
      if (!grid) return null;
      const rows = parseFloat(getComputedStyle(grid).gridTemplateRows.split(/\s+/)[0]);
      const bottom = sheet.getBoundingClientRect().bottom;
      // The placement with the most room to grow *inside its allocation and inside its sheet*: its
      // ink then passes its rows and nothing else on the page has to move to make that true.
      let best = null;
      for (const node of grid.querySelectorAll(':scope > [data-item]')) {
        const span = Number(/span (\d+)/.exec(getComputedStyle(node).gridRow)?.[1] ?? 0);
        const own = node.getBoundingClientRect();
        const slack = span * rows - own.height;
        const room = bottom - own.bottom;
        const grow = Math.max(60, slack + 45);
        if (slack <= 0 || room < grow + 40) continue;
        if (!best || grow < best.grow) best = { node, grow };
      }
      const last = best?.node && (best.node.querySelector('.story-body > *:last-child') ?? best.node.lastElementChild);
      if (!last) return null;
      last.style.marginTop = `${Math.round(best.grow * 10) / 10}px`;
      return `${best.node.dataset.item} +${Math.round(best.grow)}px ink`;
    }, label)
  },
  'clip-ancestor': {
    why: 'A placement body is cut down to a sliver by an inner `overflow: hidden`, so its glyphs are printed outside the box that is allowed to paint.',
    required: ['reader.text-clipped'],
    may: ['reader.region-overflow', 'reader.text-overlap'],
    unobservable: false,
    apply: async (page) => {
      await page.addStyleTag({ content:
        'article[data-page] [data-item] .story-body { max-height: 6px !important; overflow: hidden !important; }' });
      return 'every placement body cut to 6px with overflow: hidden';
    }
  },
  'missing-page': {
    why: 'The last sheet the plan states is not drawn at all.',
    required: [],
    may: [],
    unobservable: true,
    apply: async (page) => page.evaluate(() => {
      const sheets = [...document.querySelectorAll('article[data-page]')];
      const last = sheets.at(-1);
      if (!last) return null;
      const label = last.getAttribute('data-page');
      last.style.display = 'none';
      return label;
    })
  },
  'missing-font': {
    why: 'The typefaces never arrive: every font request is aborted before the first paint.',
    required: ['reader.font-not-loaded'],
    may: [],
    unobservable: true,
    setup: async (page) => page.route('**/*.{woff2,woff,ttf,otf}', (route) => route.abort())
  }
};

/**
 * The flags a caller used, as fault names.
 *
 * Unknown names are refused here rather than in the browser: a run that silently ignored a fault
 * would report a clean page and be believed.
 */
export function parseFaultArgs(argv) {
  const faults = [];
  for (const arg of argv) {
    const match = /^--fault=(.+)$/.exec(arg);
    if (!match) continue;
    if (!FAULTS[match[1]]) {
      throw new Error(`unknown fault '${match[1]}'; known: ${Object.keys(FAULTS).join(', ')}`);
    }
    if (!faults.includes(match[1])) faults.push(match[1]);
  }
  return faults;
}

/** What a faulted run must show, for a reader of the report or a falsifier. */
export function describeFaults(faults) {
  return (faults ?? []).map((name) => ({ name, why: FAULTS[name].why,
    required: FAULTS[name].required, may: FAULTS[name].may, unobservable: FAULTS[name].unobservable }));
}
