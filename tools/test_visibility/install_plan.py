"""Backend CI install plan: frontend/node_modules and Playwright browsers only when selected.

`verify.yml` computes this plan from verify-changed's own Selection routes before installing
anything. A backend-only selection pays neither install; a frontend selection or fallback
(`make tests-fe`), a python fallback (`make verify-fast`), and a selected python test that
drives the frontend tree or a browser (edition_reel shots, the observed-vitest e2e) all need
the tree and browsers. The witness `verify.yml` runs after the conditional installs fails
closed when the plan selected them and any piece is missing, and refuses a missing or
non-boolean plan output instead of treating it as false.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# why: selected python tests whose cases launch the frontend tree or a browser · ci-install-plan
FRONTEND_TEST_PREFIXES = ("scripts/edition_reel/tests/",)
FRONTEND_TEST_FILES = frozenset({"tools/test_visibility/tests/test_visibility_vitest_e2e.py"})

# why: WebKit's ~187 apt packages install only for the archive e2e file · fix-ci-playwright-cache-1
WEBKIT_TEST_FILES = frozenset({"frontend/src/routes/archive/archive.e2e.ts"})
BROWSERS = ("chromium", "webkit")


@dataclass(frozen=True)
class InstallPlan:
    needs_frontend: bool
    reason: str
    needs_webkit: bool = False


def _test_needs_frontend(test: str) -> bool:
    return test in FRONTEND_TEST_FILES or test.startswith(FRONTEND_TEST_PREFIXES)


def _webkit_tests(found_frontend: Any, fe_kind: str) -> tuple[str, ...]:
    if fe_kind != "selected":
        return ()
    return tuple(test for test in found_frontend.tests if test in WEBKIT_TEST_FILES)


def plan_for(found_python: Any, found_frontend: Any, route: Callable[[Any], str]) -> InstallPlan:
    """Whether the backend job needs the frontend tree and browsers for these two selections."""
    py_kind = route(found_python)
    fe_kind = route(found_frontend)
    if fe_kind != "doc-only":
        webkit = _webkit_tests(found_frontend, fe_kind)
        reason = f"frontend selection: {fe_kind}"
        if webkit:
            reason += f" (WebKit selected: {', '.join(webkit[:3])})"
        return InstallPlan(True, reason, needs_webkit=bool(webkit))
    if py_kind == "suite":
        return InstallPlan(
            True, "python fallback: make verify-fast needs frontend/node_modules and Chromium"
        )
    hits = [test for test in found_python.tests if _test_needs_frontend(test)]
    if hits:
        return InstallPlan(
            True, f"selected python tests use frontend/browser: {', '.join(hits[:3])}"
        )
    return InstallPlan(False, "no frontend selection, fallback, or browser-dependent selected test")


def print_ci_plan(found_python: Any, found_frontend: Any, route: Callable[[Any], str]) -> str:
    """The one GitHub Actions output line; the reason goes to stderr for the job log."""
    plan = plan_for(found_python, found_frontend, route)
    print(f"selection install plan: {plan.reason}", file=sys.stderr)
    return f"needs_frontend={'true' if plan.needs_frontend else 'false'}"


def default_browsers_path() -> Path:
    raw = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if raw:
        return Path(raw)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path.home() / ".cache" / "ms-playwright"


def missing_install(root: Path, browsers: Path, names: Sequence[str] = BROWSERS) -> list[str]:
    """The required frontend tree/browser pieces that are absent under `root`/`browsers`."""
    missing: list[str] = []
    vitest = root / "frontend" / "node_modules" / ".bin" / "vitest"
    if not vitest.is_file() or not os.access(vitest, os.X_OK):
        missing.append(str(vitest))
    playwright = root / "frontend" / "node_modules" / "playwright"
    if not playwright.is_dir():
        missing.append(str(playwright))
    for name in names:
        if not any(browsers.glob(f"{name}-*")):
            missing.append(f"{browsers}/{name}-*")
    return missing


def witness(
    needs_raw: str,
    *,
    root: Path = Path("."),
    browsers: Path | None = None,
    names: Sequence[str] = BROWSERS,
) -> int:
    """Fail closed when a selected frontend/fallback install is missing; record the opt-out."""
    if needs_raw not in ("true", "false"):
        print(
            "selection install witness: needs_frontend="
            f"{needs_raw!r} is not true|false; cannot skip installs without a plan",
            file=sys.stderr,
        )
        return 1
    if not names or any(name not in BROWSERS for name in names):
        print(
            f"selection install witness: unknown browser set {tuple(names)!r};"
            " expected Chromium and/or WebKit",
            file=sys.stderr,
        )
        return 1
    if needs_raw == "false":
        print("selection install witness: no frontend/fallback/tests-fe selected; installs skipped")
        return 0
    missing = missing_install(root, browsers or default_browsers_path(), names)
    if missing:
        print(
            "selection install witness: selected frontend/fallback/tests-fe but missing: "
            + ", ".join(missing),
            file=sys.stderr,
        )
        return 1
    wanted = " and ".join(name.capitalize() for name in names)
    print(
        f"selection install witness: frontend tree and {wanted} present for the selected"
        " frontend/fallback tests"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Witness the backend CI selection install")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("witness")
    one.add_argument("--needs", required=True)
    one.add_argument("--root", default=".")
    one.add_argument("--browsers", default="")
    one.add_argument(
        "--names",
        default=",".join(BROWSERS),
        help="comma-separated Playwright browsers required (default: chromium,webkit)",
    )
    args = parser.parse_args(argv)
    names = tuple(part.strip() for part in args.names.split(",") if part.strip())
    return witness(
        args.needs,
        root=Path(args.root),
        browsers=Path(args.browsers) if args.browsers else None,
        names=names,
    )


if __name__ == "__main__":
    raise SystemExit(main())
