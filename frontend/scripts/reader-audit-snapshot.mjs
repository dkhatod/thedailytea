import { createHash, randomBytes } from 'node:crypto';
import { cp, lstat, mkdir, mkdtemp, readFile, readdir, readlink, realpath, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';

const excluded = (rel) => {
  const parts = rel.split(path.sep);
  return ['.svelte-kit', 'build', 'test-results', '.git'].includes(parts[0]) ||
    (parts[0] === 'node_modules' && ['.vite', '.cache'].includes(parts[1])) ||
    (parts.length === 1 && parts[0].endsWith('.tmp.mjs'));
};

/** Hash the private source and installed dependencies. Never follow a link outside the copy. */
export async function fingerprintTree(root) {
  const base = await realpath(root);
  const hash = createHash('sha256');
  async function visit(rel) {
    const name = path.join(base, rel);
    const stat = await lstat(name);
    if (stat.isSymbolicLink()) {
      const target = await readlink(name);
      const actual = await realpath(name);
      if (actual !== base && !actual.startsWith(base + path.sep)) throw new Error(`snapshot symlink escapes: ${rel}`);
      hash.update(`link\0${rel}\0${target}\0`);
    } else if (stat.isDirectory()) {
      hash.update(`dir\0${rel}\0`);
      for (const child of (await readdir(name)).sort()) {
        const next = path.join(rel, child);
        if (!excluded(next)) await visit(next);
      }
    } else if (stat.isFile()) {
      const contents = await readFile(name);
      hash.update(`file\0${rel}\0${contents.length}\0`);
      hash.update(contents);
    } else throw new Error(`unsupported snapshot entry: ${rel}`);
  }
  await visit('');
  return hash.digest('hex');
}

export function assertSnapshotStable(before, after, copy) {
  if (before !== after || before !== copy) throw new Error('frontend source changed while the private renderer was copied');
}

async function availablePort() {
  const server = createServer();
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  return port;
}

/** Start a private Vite reader from copied source and copied dependencies. */
export async function startReaderSnapshot(frontend, planBytes, shape) {
  const temp = await mkdtemp(path.join(tmpdir(), 'reader-audit-'));
  let child;
  try {
    const copy = path.join(temp, 'frontend');
    const before = await fingerprintTree(frontend);
    await cp(frontend, copy, { recursive: true, verbatimSymlinks: true,
      filter: (file) => !excluded(path.relative(frontend, file)) });
    const fingerprint = await fingerprintTree(copy);
    assertSnapshotStable(before, await fingerprintTree(frontend), fingerprint);
    const fixtures = path.join(temp, 'harness-local', 'plan-reader');
    const name = `audit-${randomBytes(12).toString('hex')}`;
    await mkdir(fixtures, { recursive: true });
    await writeFile(path.join(fixtures, `${name}-${shape}.json`), planBytes, { flag: 'wx', mode: 0o400 });
    const port = await availablePort();
    child = spawn(process.execPath, [path.join(copy, 'node_modules', 'vite', 'bin', 'vite.js'), '--host', '127.0.0.1', '--port', String(port), '--strictPort'],
      { cwd: copy, stdio: 'ignore', env: { ...process.env, NODE_ENV: 'development' } });
    let spawnError;
    child.once('error', (error) => { spawnError = error; });
    const origin = `http://127.0.0.1:${port}`;
    const deadline = Date.now() + 30000;
    let ready = false;
    while (Date.now() < deadline) {
      if (spawnError) throw spawnError;
      if (child.exitCode !== null) throw new Error('private reader exited before it was ready');
      try { await fetch(origin, { signal: AbortSignal.timeout(1000) }); ready = true; break; } catch { /* wait for server */ }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (!ready) throw new Error('private reader did not start');
    return { origin, copy, fingerprint, temp, child, name,
      async verify() { return (await fingerprintTree(copy)) === fingerprint; },
      async close() {
        if (child.exitCode === null && child.signalCode === null) {
          child.kill('SIGTERM');
          await new Promise((resolve) => { child.once('exit', resolve); setTimeout(resolve, 3000).unref(); });
        }
        await rm(temp, { recursive: true, force: true });
      }
    };
  } catch (error) {
    child?.kill('SIGTERM');
    await rm(temp, { recursive: true, force: true });
    throw error;
  }
}
