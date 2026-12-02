// The explicit network tier: fill a local picture cache from the reel's bundles.
//
//   node warm.mjs --bundles <dir> --cache <dir>
//
// Per item: 15 s timeout. Per run: 600 items / 180 s ceiling. Only hashes are logged.
// `reel run` never imports this file; it cannot reach the network.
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
const MAX_ITEMS = 600;
const TOTAL_BUDGET_MS = 180_000;
const started = Date.now();

const plans = readdirSync(bundles).filter((name) => /^.+-(a4|phone)\.json$/.test(name));
const urls = new Set();
for (const name of plans) {
  const plan = JSON.parse(readFileSync(resolve(bundles, name), 'utf8'));
  for (const page of plan.pages ?? []) {
    for (const primitive of page.primitives ?? []) {
      if (/^https?:\/\//.test(primitive.src ?? '')) urls.add(primitive.src);
    }
  }
}
const hash = (value) => createHash('sha256').update(value).digest('hex');
const extension = (url) => (new URL(url).pathname.match(/\.([a-z0-9]{2,5})$/i) ?? [, 'bin'])[1].toLowerCase();
const cached = (id) => readdirSync(cache).some((name) => name.startsWith(`${id}.`));
let fetched = 0;
let reused = 0;
const failures = [];
for (const url of [...urls].sort()) {
  if (fetched + reused >= MAX_ITEMS || Date.now() - started > TOTAL_BUDGET_MS) {
    failures.push('budget: item or time ceiling reached');
    break;
  }
  const id = hash(url);
  if (cached(id)) { reused += 1; continue; }
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(ITEM_TIMEOUT_MS) });
    if (!response.ok) { failures.push(`${id.slice(0, 16)}: HTTP ${response.status}`); continue; }
    const bytes = Buffer.from(await response.arrayBuffer());
    if (!bytes.length) { failures.push(`${id.slice(0, 16)}: empty body`); continue; }
    writeFileSync(resolve(cache, `${id}.${extension(url)}`), bytes);
    fetched += 1;
  } catch (error) {
    failures.push(`${id.slice(0, 16)}: ${error?.name === 'TimeoutError' ? 'timeout' : 'fetch failed'}`);
  }
}
const manifest = {
  schema: 'tdt.edition-reel.picture-cache.v1',
  urls: urls.size,
  fetched,
  reused,
  failures,
  seconds: Math.round((Date.now() - started) / 1000),
  days,
  bundles,
  ceilings: { item_ms: ITEM_TIMEOUT_MS, items: MAX_ITEMS, total_ms: TOTAL_BUDGET_MS },
};
writeFileSync(resolve(cache, 'warm-manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
const bytes = readdirSync(cache).filter((name) => name !== 'warm-manifest.json')
  .reduce((total, name) => total + statSync(resolve(cache, name)).size, 0);
console.log(`picture cache: ${urls.size} urls, ${fetched} fetched, ${reused} already cached, ` +
  `${failures.length} failure(s), ${Math.round(bytes / 1024)} KB, ${manifest.seconds}s`);
if (failures.length) console.error(failures.join('\n'));
