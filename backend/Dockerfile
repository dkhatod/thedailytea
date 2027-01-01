# =============================================================================
# backend image — used for both `api` and `worker` (§5)
# =============================================================================
# §5: "api and worker run the same backend image with different commands."
# One image means one dependency set, one layer cache, and no drift between the
# two.
#
# Built from the repo root, not from backend/, because the image needs
# pyproject.toml, uv.lock, scripts/ and backend/ together.
#
# Pinned to the same Python minor as .python-version and CI, so a local run and
# a container run cannot disagree about the interpreter.
# =============================================================================

# --- Build stage -------------------------------------------------------------
# A separate stage keeps `uv`, the build toolchain and dev dependencies out of
# the shipped image. §7 "Lean": the released image carries only what runs.
FROM python:3.13-slim-bookworm AS deps

# Copy the uv binary from its official image rather than piping a curl into sh:
# a pinned image digest is reproducible and needs no network fetch at build time.
#
# Keep this in step with the uv version developers run (`uv --version`). uv
# writes uv.lock in a format tied to its own version, so an older uv in the
# image can fail on a lockfile a newer one produced.
COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# Stealth browser stack installed by default; opt out to a lean image with
# --build-arg INSTALL_STEALTH=0 (docs/plugins.md).
ARG INSTALL_STEALTH=1

# Dependency files first, so a source change does not invalidate the layer that
# installs packages. This is the single biggest build-time saving.
COPY pyproject.toml uv.lock ./

# --frozen refuses to update uv.lock, so the image cannot silently resolve a
# different version than the one committed. --no-dev keeps pytest, ruff, pyrefly
# and import-linter out of the release image.
RUN if [ "$INSTALL_STEALTH" = "1" ]; then \
        uv sync --frozen --no-dev --no-install-project --extra stealth; \
    else \
        uv sync --frozen --no-dev --no-install-project; \
    fi

FROM deps AS build

COPY backend/ ./backend/
COPY README.md ./README.md

# Installs the project itself now that the source is present.
RUN if [ "$INSTALL_STEALTH" = "1" ]; then \
        uv sync --frozen --no-dev --extra stealth; \
    else \
        uv sync --frozen --no-dev; \
    fi \
    && (cd /opt/venv/lib/python3.13/site-packages \
        && tar -cf /tmp/project-meta.tar _editable_impl_thedailytea.pth thedailytea-*.dist-info)


# --- Runtime stage -----------------------------------------------------------
FROM python:3.13-slim-bookworm AS runtime
ARG INSTALL_STEALTH=1

# libpq is not needed: psycopg[binary] ships its own libpq. curl is omitted
# deliberately so nothing in the image can accidentally depend on it.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    PATH="/opt/venv/bin:$PATH"

# A non-root user (§13 operator hardening). The worker writes no files, so it
# needs no writable directory beyond /tmp.
RUN useradd --create-home --uid 10001 dailytea \
    && install -d -m 0700 -o dailytea -g dailytea /var/lib/dailytea/telemetry
WORKDIR /app

# The browser's shared libraries. These are apt packages, so they must be
# installed in THIS stage: a fresh FROM does not inherit the build stage's
# apt state. Run as root (before USER below) and before the venv copy so
# BuildKit can install them while the deps stage syncs. The package list is
# Playwright 1.64.1 nativeDeps debian12-x64 tools + chromium (bookworm);
# keep it in step with the Playwright version pinned in uv.lock.
# why: xvfb is a headed-only display server and the product renders headless=True · fix-ci-docker-stealth-build-2
RUN if [ "$INSTALL_STEALTH" = "1" ]; then \
        apt-get update \
        && apt-get install -y --no-install-recommends \
            fonts-noto-color-emoji fonts-unifont libfontconfig1 libfreetype6 \
            xfonts-scalable fonts-liberation fonts-ipafont-gothic fonts-wqy-zenhei \
            fonts-tlwg-loma-otf fonts-freefont-ttf libasound2 libatk-bridge2.0-0 \
            libatk1.0-0 libatspi2.0-0 libcairo2 libcups2 libdbus-1-3 libdrm2 \
            libgbm1 libglib2.0-0 libnspr4 libnss3 libpango-1.0-0 libx11-6 libxcb1 \
            libxcomposite1 libxdamage1 libxext6 libxfixes3 libxkbcommon0 libxrandr2 \
        && apt-get clean \
        && rm -rf /var/lib/apt/lists/*; \
    fi

COPY --from=deps /opt/venv /opt/venv

# Download the browser into a fixed path (not the build user's home) so the
# non-root runtime user can read it. The API process ships it but never
# launches it (§5's single image).
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN mkdir -p /opt/ms-playwright \
    && if [ "$INSTALL_STEALTH" = "1" ]; then /opt/venv/bin/python -m playwright install chromium --no-shell; fi \
    && chown -R 10001:10001 /opt/ms-playwright

COPY scripts/fetch_core_models.py ./scripts/
# Fetch pinned picture models and verify their SHA-256 before packaging.
RUN python scripts/fetch_core_models.py

COPY backend/ ./backend/
# First-party plugins. The worker loads them from /app/plugins at boot.
COPY plugins/ ./plugins/
COPY scripts/ ./scripts/
COPY alembic.ini ./
# pyproject.toml declares `readme = "README.md"`, so hatchling fails to build the
# project without it. Keep this line and the `!README.md` exception in
# .dockerignore in step: removing either breaks the image.
COPY README.md ./
COPY pyproject.toml uv.lock ./

COPY --from=build /tmp/project-meta.tar /tmp/project-meta.tar

# Every directory the process writes to is created here and owned by 10001: `/app` belongs to
# root, so a relative default cannot be created at run time. The picture cache is one of them:
# its default `.cache/pictures` resolves against `/app`, and without this line every picture
# route answered `PermissionError` on a fresh self-host, so the first paper printed dashed
# `NO PICTURE` boxes where its pictures belonged (a reader's instance, 8 Dec 2026).
RUN tar -C /opt/venv/lib/python3.13/site-packages -xf /tmp/project-meta.tar \
    && rm /tmp/project-meta.tar \
    && mkdir -p /var/lib/dailytea/derived-pictures /var/lib/dailytea/avatars /var/lib/dailytea/pictures /app/harness-local/performance \
    && chown 10001:10001 /var/lib/dailytea/derived-pictures /var/lib/dailytea/avatars /var/lib/dailytea/pictures \
    && chmod 0700 /app/harness-local/performance && chown 10001:10001 /app/harness-local/performance
ENV DERIVED_PICTURE_DIR=/var/lib/dailytea/derived-pictures
ENV PICTURE_CACHE_DIR=/var/lib/dailytea/pictures

USER dailytea

# The container starts as the api by default. `worker` overrides this with
# `python -m app.worker` (see compose.yaml).
EXPOSE 8000

# Liveness only. /readyz also checks the database and migration state (§13) and
# is what the CI boot check asserts.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"

# No shell form: exec form means the process is PID 1 and receives SIGTERM,
# so `docker stop` and compose `down` shut down cleanly.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
