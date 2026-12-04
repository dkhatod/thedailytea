# =============================================================================
# web image — SvelteKit (adapter-node) (§5, §13)
# =============================================================================
# §5: "web (SvelteKit): all UI, server-rendered pages, the print stylesheet, and
# a proxy that forwards the session cookie." This is the only publicly exposed
# service; FastAPI stays on the internal network.
#
# Built from frontend/, unlike the backend image.
# =============================================================================

# --- Build stage -------------------------------------------------------------
FROM node:24-bookworm-slim AS build

# Corepack pins the package manager version, so a lockfile written by npm 11
# is not re-resolved by npm 12. Reproducibility over convenience.
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0
RUN corepack enable

WORKDIR /app

# Dependency manifests first: npm ci is the slow layer, and it only re-runs
# when a manifest changes, not on every component edit.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

# adapter-node in vite.config.ts (§13): the output is a Node server, which is
# what "server-rendered pages and a print view" needs. A static adapter could
# not proxy /api or forward a session cookie.
RUN npm run build


# --- Runtime stage -----------------------------------------------------------
FROM node:24-bookworm-slim AS runtime

ENV NODE_ENV=production \
    PORT=3000 \
    BODY_SIZE_LIMIT=1M

# Non-root (§13). The SvelteKit node server writes nothing to disk.
RUN useradd --create-home --uid 10001 dailytea
WORKDIR /app

# Only the build output. adapter-node bundles its runtime dependencies into
# build/, which was verified by running the server with node_modules removed
# entirely: it still serves requests. Copying node_modules would ship ~113MB of
# TypeScript, Vite, Playwright and svelte-check that never execute in
# production.
COPY --from=build --chown=dailytea:dailytea /app/build ./build

# package.json is still needed: it declares "type": "module", without which
# Node treats the ESM build output as CommonJS and the server fails to start.
COPY --from=build --chown=dailytea:dailytea /app/package.json ./package.json
COPY --from=build --chown=dailytea:dailytea /app/docker-server.mjs ./docker-server.mjs

USER dailytea

# The only published port (§13). A reverse proxy terminates TLS in front of it.
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"

# exec form, so the server is PID 1 and handles SIGTERM: in-flight SSR requests
# finish instead of being cut off, and `docker stop` is fast.
CMD ["node", "docker-server.mjs"]
