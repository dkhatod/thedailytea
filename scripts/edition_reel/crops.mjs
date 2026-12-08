// Shoot chosen pages of a composed day at 100 %: one PNG per (day-frame, page).
//
// Offline by construction, like `shoot.mjs`: every non-loopback request is served from the
// warmed picture cache or aborted. Usage:
//   node crops.mjs --fixtures <dir> --out <dir> --tree <repo> --port 5199 \
//     --pages live-2026-11-16-desks-a4:5,live-2026-11-16-desks-a4:9
import { mkdirSync, writeFileSync } from 'node:fs';
import { execFileSync, spawn } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const args = new Map();
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) args.set(argv[i].replace(/^--/, ''), argv[i + 1]);
const fixtures = resolve(args.get('fixtures'));
const out = resolve(args.get('out'));
const tree = resolve(args.get('tree'));
const port = Number(args.get('port'));
const wanted = (args.get('pages') ?? '').split(',').filter(Boolean);
mkdirSync(out, { recursive: true });

const playwright = await import(
  pathToFileURL(resolve(tree, 'frontend/node_modules/playwright/index.mjs')).href
);
const base = `http://127.0.0.1:${port}`;
const child = spawn('npm', ['run', 'dev', '--', '--host', '127.0.0.1', '--port', String(port), '--strictPort'], {
  cwd: resolve(tree, 'frontend'),
  env: { ...process.env, CURATED_FIXTURE_DIR: fixtures, WEB_PORT: String(port) },
  stdio: 'ignore',
  detached: true,
});
writeFileSync(resolve(out, 'server.pid'), `${child.pid}\n`);
const killTree = (pid) => {
  try {
    for (const line of execFileSync('pgrep', ['-P', String(pid)], { encoding: 'utf8' }).split('\n'))
      if (line.trim()) killTree(Number(line.trim()));
  } catch {}
  try { process.kill(pid, 'SIGKILL'); } catch {}
};

const browser = await playwright.chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 1400 }, deviceScaleFactor: 1 });
  await page.route('**/*', (route) => {
    const url = route.request().url();
    if (url.startsWith(base) || url.startsWith('data:')) return route.continue();
    return route.abort();
  });
  const byFixture = new Map();
  for (const one of wanted) {
    const [fixture, n] = one.split(':');
    byFixture.set(fixture, [...(byFixture.get(fixture) ?? []), Number(n)]);
  }
  let drawn = 0;
  for (const [fixture, pages] of byFixture) {
    let response = null;
    for (let attempt = 0; attempt < 60; attempt += 1) {
      try {
        response = await page.goto(`${base}/dev/curated?fixture=${fixture}`, { waitUntil: 'networkidle' });
      } catch {
        response = null;
      }
      if (response?.ok()) break;
      await new Promise((done) => setTimeout(done, 1000));
    }
    if (!response?.ok()) throw new Error(`no page plan ${fixture} (${response?.status()})`);
    await page.evaluate(() => document.fonts.ready);
    // 100 %: the view fits the sheet to the window otherwise. An !important sheet is the
    // one authority the view's own resize handler cannot overwrite (as shoot.mjs).
    const box = await page.evaluate(() => {
      const one = document.querySelector('.curated-page');
      return one ? { w: one.getBoundingClientRect().width } : null;
    });
    const width = Math.round((box?.w ?? 794) * 1);
    await page.addStyleTag({ content: `
      .curated-viewport { position: static !important; inset: auto !important;
        width: auto !important; height: auto !important; overflow: visible !important;
        padding: 16px !important; background: #f2f2f0 !important; transform: none !important; }
      .curated-pages { display: grid !important; grid-template-columns: ${width}px !important;
        gap: 16px !important; transform: none !important; width: auto !important;
        height: auto !important; }
    ` });
    await page.waitForSelector('.curated-page');
    await page.evaluate(() =>
      Promise.all([...document.images].map((image) => (image.decode ? image.decode().catch(() => {}) : null)))
    );
    const count = await page.locator('.curated-page').count();
    for (const n of pages) {
      if (n > count) throw new Error(`${fixture}: asked page ${n} of ${count}`);
      const target = resolve(out, `${fixture}-p${n}.png`);
      await page.locator('.curated-page').nth(n - 1).screenshot({ path: target });
      drawn += 1;
    }
  }
  console.log(`crops: ${drawn} png`);
} finally {
  await browser.close();
  killTree(child.pid);
}
