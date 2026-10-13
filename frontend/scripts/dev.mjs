// dev wrapper: `npm run dev -- --backend-port 1235`
//
// The web server always runs on :5173. `--backend-port <n>` tells it where the
// API backend is, by setting INTERNAL_API_URL=http://localhost:<n>. Without it
// the backend is assumed to be on :8000 (see src/lib/server/api.ts).
//
//   npm run dev                     # API on :8000
//   npm run dev -- --backend-port 1235  # API on :1235
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const vite = path.resolve(here, '../node_modules/vite/bin/vite.js');

const args = ['dev', ...process.argv.slice(2)];
const i = args.indexOf('--backend-port');
if (i !== -1) {
	const port = args[i + 1];
	if (!port || !/^\d+$/.test(port)) {
		console.error('dev: --backend-port expects a number, e.g. `npm run dev -- --backend-port 1235`');
		process.exit(1);
	}
	process.env.INTERNAL_API_URL = `http://localhost:${port}`;
	args.splice(i, 2);
}

const child = spawn(process.execPath, [vite, ...args], { stdio: 'inherit', env: process.env });
child.on('exit', (code, signal) => {
	if (signal) process.kill(process.pid, signal);
	else process.exit(code ?? 0);
});
