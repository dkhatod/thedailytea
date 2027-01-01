// The offline picture router both shooters share: the reel's contact sheets and `page.mjs`.
//
// Offline by construction: every non-loopback request is served from the warmed picture cache
// or aborted. No image fetch, no URL in a log; failures carry a hash only. Moved verbatim out
// of `shoot.mjs` when the one-page shooter needed it (gate PG1): `shoot.mjs` parses `argv` at
// module top, so a second command could not import it.
import { createHash } from 'node:crypto';
import { readdirSync } from 'node:fs';
import { resolve } from 'node:path';

const hash = (url) => createHash('sha256').update(url).digest('hex');
const cacheFile = (cache, id) => {
  try {
    const name = readdirSync(cache).find((entry) => entry.startsWith(`${id}.`));
    return name ? resolve(cache, name) : null;
  } catch {
    return null;
  }
};
const contentType = (path) => ({
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  gif: 'image/gif', avif: 'image/avif', svg: 'image/svg+xml',
}[path.split('.').pop()?.toLowerCase()] ?? 'application/octet-stream');

// Serve every non-loopback image request from the warm cache; abort and name an uncached one.
// `external` collects the ids this run could not serve and `served` the ones it did, so the
// caller can never report a page as complete while a picture was dropped.
//
// A **cut-out** is the one loopback address a plan carries: a picture's matte offer is
// `/cutouts/<digest>.webp` in the derived store (`services/cutout_store.py`), and the reader has
// no route for it yet (a gap this lane names, not fixes: the proxy that serves `/api/pictures`
// has no cut-out brother). `cutouts` is that directory, so a shot draws the plate the plan
// states instead of printing a broken mask; a run that does not pass it leaves the address 404.
export const routePictures = async (page, cache, external = new Set(), served = new Set(), cutouts = null) => {
  const plateOf = (name) => {
    if (!cutouts || !/^[0-9a-f]+\.(webp|png|jpg)$/i.test(name)) return null;
    try {
      return readdirSync(cutouts).includes(name) ? resolve(cutouts, name) : null;
    } catch {
      return null;  // a tree with no derived store serves no plate
    }
  };
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url());
    if (!['http:', 'https:'].includes(url.protocol)) return route.continue();
    const id = hash(url.href);
    if (url.hostname === '127.0.0.1' || url.hostname === 'localhost') {
      if (!url.pathname.startsWith('/cutouts/')) {
        const local = cacheFile(cache, id);
        if (!local) return route.continue();
        served.add(id.slice(0, 16));
        return route.fulfill({ path: local, contentType: contentType(local) });
      }
      const plate = plateOf(url.pathname.slice('/cutouts/'.length));
      if (!plate) { external.add(url.pathname); return route.fulfill({ status: 404, body: '' }); }
      served.add(url.pathname);
      return route.fulfill({ path: plate, contentType: contentType(plate) });
    }
    const file = cacheFile(cache, id);
    if (!file) { external.add(id.slice(0, 16)); return route.abort(); }
    served.add(id.slice(0, 16));
    return route.fulfill({ path: file, contentType: contentType(file) });
  });
  return external;
};

// Every picture address in one plan page, at any depth of the block tree.
//
// A `picture` primitive is one the reader draws as an image (`Primitive.svelte`: the `<img>` and
// its `object-fit`). A text primitive may also state a `src` — a numeral filled with a show's own
// cover — and the reader asks for it only when the form's glyph fill is on; an Anime page's
// numerals print as type, so their cover was never requested and the shoot reported two "missing
// pictures" on a complete page (YT1). The tally counts what the page draws.
const walkPage = (plan, pageNumber, visit) => {
  const page = (plan.pages ?? []).find((one) => one.n === pageNumber);
  if (!page) return;
  const seen = new Set();
  const walk = (value) => {
    if (Array.isArray(value)) { for (const one of value) walk(one); return; }
    if (!value || typeof value !== 'object' || seen.has(value)) return;
    seen.add(value);
    visit(value);
    for (const one of Object.values(value)) walk(one);
  };
  walk(page.primitives ?? []);
};

const schemeOf = (src) => {
  const match = /^\s*([A-Za-z][A-Za-z0-9+.-]*):/.exec(src);
  return match ? match[1].toLowerCase() : '';
};

export const pagePictures = (plan, pageNumber) => {
  const found = [];
  walkPage(plan, pageNumber, (value) => {
    if (value.type === 'picture' && typeof value.src === 'string' && ['http', 'https'].includes(schemeOf(value.src))) {
      found.push({
        src: value.src,
        name: (value.alt || value.picture_item_id || value.item_id || '').trim(),
      });
    }
  });
  return found;
};

// why: served bytes that fail to decode are broken, not drawn · page-png-picture-fetch-1-pass2
const urlHref = (url) => {
  try {
    return new URL(url).href;
  } catch {
    return url;
  }
};

const GENERATED_ART_PREFIX = 'data:image/svg+xml;charset=utf-8,';

const pageMasks = (plan, pageNumber) => {
  const found = [];
  walkPage(plan, pageNumber, (value) => {
    const clip = value.clip;
    if (!clip || typeof clip !== 'object') return;
    const owner = value.picture_item_id ?? value.item_id ?? null;
    if (typeof clip.mask === 'string' && clip.mask.length) {
      found.push({ kind: 'mask', inline: true, value: clip.mask, owner, missing: false });
    } else if (typeof clip.cutout_src === 'string' && clip.cutout_src.length) {
      found.push({ kind: 'cutout', inline: false, value: clip.cutout_src, owner, missing: false });
    } else if (clip.by === 'mask' || clip.by === 'cutout' || clip.mask === '' || clip.cutout_src === '') {
      found.push({
        kind: clip.by === 'cutout' ? 'cutout' : 'mask',
        inline: false,
        value: null,
        owner,
        missing: true,
      });
    }
  });
  return found;
};

const pageGenerated = (plan, pageNumber) => {
  const found = [];
  walkPage(plan, pageNumber, (value) => {
    if (value.type !== 'picture' || typeof value.src !== 'string' || schemeOf(value.src) !== 'data') return;
    const trusted = value.src.startsWith(GENERATED_ART_PREFIX)
      && value.role === 'ground'
      && !value.item_id && !value.picture_item_id && !value.open_item_id
      && typeof value.alt === 'string' && value.alt.trim().length > 0
      && !value.clip && !value.filter;
    found.push({ src: value.src, trusted, name: (value.alt || '').trim() });
  });
  return found;
};

export const pictureTally = (plan, pageNumber, served, external, failed = new Set()) => {
  const pictures = pagePictures(plan, pageNumber);
  const masks = pageMasks(plan, pageNumber);
  const generated = pageGenerated(plan, pageNumber);
  const failedUrls = new Set([...failed].flatMap((url) => [url, urlHref(url)]));
  const missing = [];
  let printed = 0;
  for (const one of pictures) {
    const id = hash(one.src).slice(0, 16);
    const undecoded = failedUrls.has(one.src) || failedUrls.has(urlHref(one.src));
    if (served.has(id) && !external.has(id) && !undecoded) printed += 1;
    else missing.push({
      kind: 'picture',
      name: one.name || null,
      hash: id,
      why: undecoded ? 'failed' : external.has(id) ? 'missing' : 'not_served',
    });
  }
  const sources = { required: pictures.length, printed, broken: missing.length };
  const maskMissing = [];
  let masksPrinted = 0;
  for (const one of masks) {
    const id = hash(one.value ?? String(one.kind)).slice(0, 16);
    if (one.inline) {
      if (one.missing) maskMissing.push({ kind: 'mask', name: null, hash: id, why: 'unsupported' });
      else masksPrinted += 1;
      continue;
    }
    if (one.missing || !one.value) {
      maskMissing.push({ kind: 'cutout', name: null, hash: id, why: 'unsupported' });
    } else if (!one.owner) {
      maskMissing.push({ kind: 'cutout', name: null, hash: id, why: 'no_owner' });
    } else if (!one.value.startsWith('/cutouts/')) {
      maskMissing.push({ kind: 'cutout', name: null, hash: id, why: 'unsupported' });
    } else if (failedUrls.has(one.value) || external.has(one.value)) {
      maskMissing.push({ kind: 'cutout', name: null, hash: id, why: 'missing' });
    } else if (served.has(one.value)) {
      masksPrinted += 1;
    } else {
      maskMissing.push({ kind: 'cutout', name: null, hash: id, why: 'not_served' });
    }
  }
  const inline = masks.filter((one) => one.kind === 'mask').length;
  const maskTotals = {
    required: masks.length,
    printed: masksPrinted,
    broken: maskMissing.length,
    inline,
    cutout: masks.length - inline,
  };
  const generatedMissing = generated.filter((one) => !one.trusted);
  const generatedTotals = {
    required: generated.length,
    printed: generated.length - generatedMissing.length,
    broken: generatedMissing.length,
  };
  return {
    pictures: sources.required + maskTotals.required,
    printed: sources.printed + maskTotals.printed,
    broken: sources.broken + maskTotals.broken,
    missing: [...missing, ...maskMissing],
    sources,
    masks: maskTotals,
    generated: generatedTotals,
  };
};

// A whole plan's tally, for a sheet that prints every page at once.
export const planTally = (plan, served, external, failed = new Set()) => {
  const totals = {
    pictures: 0,
    printed: 0,
    broken: 0,
    sources: { required: 0, printed: 0, broken: 0 },
    masks: { required: 0, printed: 0, broken: 0, inline: 0, cutout: 0 },
    generated: { required: 0, printed: 0, broken: 0 },
  };
  for (const page of plan.pages ?? []) {
    const one = pictureTally(plan, page.n, served, external, failed);
    totals.pictures += one.pictures;
    totals.printed += one.printed;
    totals.broken += one.broken;
    for (const key of ['required', 'printed', 'broken']) {
      totals.sources[key] += one.sources[key];
      totals.generated[key] += one.generated[key];
    }
    for (const key of ['required', 'printed', 'broken', 'inline', 'cutout']) {
      totals.masks[key] += one.masks[key];
    }
  }
  return totals;
};
