// The explicit network tier: fill a local picture cache from the reel's bundles.
//
//   node warm.mjs --bundles <dir> --cache <dir>
//
// Every printed picture is fetched before the shoot reads it: the URL set is every `src` in the
// plan's whole primitive tree (a picture may sit inside a block's children, where a top-level scan
// never saw it), each URL is tried twice, and every URL still absent leaves a named cause in
// `warm-manifest.json` — never one bare "some failed". Per item: 15 s timeout. Per run: 600 items
// / 600 s ceiling; a URL the ceiling cuts off is named `budget`, so a short warm can never look
// like a clean one. Only hashes are logged.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const args = new Map();
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) args.set(argv[i].replace(/^--/, ''), argv[i + 1]);
const bundles = resolve(args.get('bundles'));
// The day set a manifest covers, so a reader can tell which nights were warmed (NX1: the
// manifest said 25 urls and nothing said which days those were).
const days = (args.get('days') ?? '').split(',').filter(Boolean);
const cache = resolve(args.get('cache'));
if (!args.has('bundles') || !args.has('cache')) throw new Error('--bundles and --cache are required');
mkdirSync(cache, { recursive: true });
const ITEM_TIMEOUT_MS = 15_000;
const ATTEMPTS = 2;
const MAX_ITEMS = 600;
const TOTAL_BUDGET_MS = 600_000;
const started = Date.now();

// Every picture address in one plan, at any depth: `page.primitives` holds a block's own tree
// (`children`, `regions`, `layer`), and a picture inside it prints like any other.
const pictureUrls = (plan) => {
  const urls = new Set();
  const walk = (value) => {
    if (Array.isArray(value)) { for (const one of value) walk(one); return; }
    if (!value || typeof value !== 'object') return;
    if (typeof value.src === 'string' && /^https?:\/\//.test(value.src)) urls.add(value.src);
    for (const one of Object.values(value)) walk(one);
  };
  walk(plan.pages ?? []);
  return urls;
};

const plans = readdirSync(bundles).filter((name) => /^.+-(a4|phone)\.json$/.test(name));
const urls = new Set();
for (const name of plans) {
  for (const url of pictureUrls(JSON.parse(readFileSync(resolve(bundles, name), 'utf8')))) {
    urls.add(url);
  }
}
const hash = (value) => createHash('sha256').update(value).digest('hex');
const extension = (url) => (new URL(url).pathname.match(/\.([a-z0-9]{2,5})$/i) ?? [, 'bin'])[1].toLowerCase();
const cached = (id) => readdirSync(cache).some((name) => name.startsWith(`${id}.`));
// One named cause per URL, in the vocabulary a reader can act on.
const cause = (error) => {
  if (error?.name === 'TimeoutError' || error?.name === 'AbortError') return 'timeout';
  const code = error?.cause?.code ?? error?.code ?? '';
  if (code === 'ECONNREFUSED') return 'refused';
  if (code === 'ENOTFOUND' || code === 'EAI_AGAIN') return 'dns';
  if (code === 'ECONNRESET') return 'reset';
  return 'fetch-failed';
};
let fetched = 0;
let reused = 0;
const failures = [];
const fetchOnce = async (url) => {
  const response = await fetch(url, { signal: AbortSignal.timeout(ITEM_TIMEOUT_MS) });
  if (!response.ok) throw Object.assign(new Error(`HTTP ${response.status}`), { status: response.status });
  const bytes = Buffer.from(await response.arrayBuffer());
  if (!bytes.length) throw new Error('empty body');
  return { bytes, type: extension(url) };
};
const order = [...urls].sort();
for (const [index, url] of order.entries()) {
  const id = hash(url);
  if (cached(id)) { reused += 1; continue; }
  if (fetched + reused >= MAX_ITEMS || Date.now() - started > TOTAL_BUDGET_MS) {
    // The ceiling is a fact, not a silence: every URL it cut off is named, one by one.
    for (const left of order.slice(index)) {
      if (!cached(hash(left))) failures.push({ id: hash(left).slice(0, 16), cause: 'budget' });
    }
    break;
  }
  let stated = 'fetch-failed';
  for (let attempt = 1; attempt <= ATTEMPTS; attempt += 1) {
    try {
      const { bytes, type } = await fetchOnce(url);
      writeFileSync(resolve(cache, `${id}.${type}`), bytes);
      fetched += 1;
      stated = null;
      break;
    } catch (error) {
      stated = error?.status ? `http-${error.status}` : cause(error);
    }
  }
  if (stated) failures.push({ id: id.slice(0, 16), cause: stated });
}
const manifest = {
  schema: 'tdt.edition-reel.picture-cache.v2',
  urls: urls.size,
  fetched,
  reused,
  failures,
  seconds: Math.round((Date.now() - started) / 1000),
  days,
  bundles,
  ceilings: { item_ms: ITEM_TIMEOUT_MS, attempts: ATTEMPTS, items: MAX_ITEMS, total_ms: TOTAL_BUDGET_MS },
};
writeFileSync(resolve(cache, 'warm-manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
const bytes = readdirSync(cache).filter((name) => name !== 'warm-manifest.json')
  .reduce((total, name) => total + statSync(resolve(cache, name)).size, 0);
console.log(`picture cache: ${urls.size} urls, ${fetched} fetched, ${reused} already cached, ` +
  `${failures.length} failure(s), ${Math.round(bytes / 1024)} KB, ${manifest.seconds}s`);
if (failures.length) {
  console.error(failures.map((one) => `${one.id}: ${one.cause}`).join('\n'));
}
