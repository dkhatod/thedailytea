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
  const name = readdirSync(cache).find((entry) => entry.startsWith(`${id}.`));
  return name ? resolve(cache, name) : null;
};
const contentType = (path) => ({
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  gif: 'image/gif', avif: 'image/avif', svg: 'image/svg+xml',
}[path.split('.').pop()?.toLowerCase()] ?? 'application/octet-stream');

// Serve every non-loopback image request from the warm cache; abort and name an uncached one.
// `external` collects the ids this run could not serve, so the caller can never report a page
// as complete while a picture was dropped.
export const routePictures = async (page, cache, external = new Set()) => {
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url());
    if (!['http:', 'https:'].includes(url.protocol) ||
        url.hostname === '127.0.0.1' || url.hostname === 'localhost') return route.continue();
    const id = hash(url.href);
    const file = cacheFile(cache, id);
    if (!file) { external.add(id.slice(0, 16)); return route.abort(); }
    return route.fulfill({ path: file, contentType: contentType(file) });
  });
  return external;
};
