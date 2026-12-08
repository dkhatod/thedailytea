// dev wrapper: `npm run dev`
//
// Ports come from .env (repo root): API_PORT (where the API backend runs) and
// WEB_PORT (where this web server runs). Set them there once if 8000/5173
// collide with other tools. CLI flags override the .env values:
//
//   npm run dev                          # ports from .env (8000 / 5173)
//   npm run dev -- --backend-port 1235   # API on :1235 (web stays on WEB_PORT)
//
// The web server reaches the API via INTERNAL_API_URL=http://127.0.0.1:<API_PORT>.
// The loopback IP, not `localhost`: uvicorn binds 127.0.0.1, while Node may resolve
// `localhost` to ::1 first and every proxied call then fails with 503.
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const vite = path.resolve(here, '../node_modules/vite/bin/vite.js');
const envFile = path.resolve(here, '../../.env');

// .env -> map. Precedence: shell env > .env > built-in default.
const envFrom = {};
try {
	for (const line of readFileSync(envFile, 'utf8').split('\n')) {
		const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
		if (m) envFrom[m[1]] = m[2].replace(/^["']|["']$/g, '');
	}
} catch {
	// No .env: fall back to defaults.
}

const pick = (name, fallback) => process.env[name] ?? envFrom[name] ?? fallback;

const args = ['dev', ...process.argv.slice(2)];
const strip = (flag) => {
	const i = args.indexOf(flag);
	if (i === -1) return undefined;
	const value = args[i + 1];
	args.splice(i, 2);
	return value;
};

const backendPort = strip('--backend-port') ?? pick('API_PORT', '8000');
if (!process.env.INTERNAL_API_URL) process.env.INTERNAL_API_URL = `http://127.0.0.1:${backendPort}`;
// `strip` removes the flag, so re-add the resolved port: dropping the value made
// `npm run dev -- --port 5188` silent and vite fell back to its own default.
args.push('--port', strip('--port') ?? pick('WEB_PORT', '5173'));
// Explicit CLI hosts still win, including `--host` without a value.
if (!args.some((arg) => arg === '--host' || arg.startsWith('--host='))) {
	args.push('--host', pick('WEB_HOST', '127.0.0.1'));
}

const child = spawn(process.execPath, [vite, ...args], { stdio: 'inherit', env: process.env });
child.on('exit', (code, signal) => {
	if (signal) process.kill(process.pid, signal);
	else process.exit(code ?? 0);
});
