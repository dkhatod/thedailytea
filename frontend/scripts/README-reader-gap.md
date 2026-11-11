# Reader gap check

This first check gives an agent page-level evidence about the real development reader. It is **not** a full composition quality gate and it cannot decide whether a page is artistically good.

For a self-contained reader run, pass a frozen plan. The command copies the frontend and installed dependencies into a private temporary directory, starts its own development server, hashes that copy before and after the run, and removes it afterward:

```sh
cd frontend
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate private --snapshot
```

The report records the snapshot hash and browser and Node versions. The source tree is hashed before and after the copy; a source change or a different copy aborts the run. The private copy is checked again after the browser runs. It binds the private frontend files and copied dependencies, **not** the supplied plan to a current composer build, the browser executable, system fonts, remote resources, or the snapshot to a Git commit. A changed snapshot aborts without page findings. The caller must supply the intended input. `snapshot-fail` describes that input and snapshot; it is not a current-build verdict. The copied dependencies make this mode slower and require temporary disk space.

To compare a frozen plan with a reference plan selected by the caller:

```sh
cd frontend
npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate http://127.0.0.1:5199 --reference /path/to/reference/plan-a4.json
```

Different plan bytes return `stale`, even when material and page counts match. A match returns `incomplete` with no page findings: the selected reference is not independently established as current and the renderer is not bound. This mode does not launch a browser.

To investigate a historical plan without claiming a current-build result, start the development reader and run:

```sh
npm run dev -- --host 127.0.0.1 --port 5199
# In another terminal:
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate http://127.0.0.1:5199 --historical
```

Omit `CHROME_BIN` to use Playwright's installed Chromium. Use `measured` instead of `estimate` only when that is known. The pass is caller-supplied, not verified. Historical mode copies the input into a uniquely named reader fixture, checks that copy's digest, and removes it on exit. It does not read the shared slice output itself. The development route must be available; preview/production routes return 404.

The JSON report contains the plan and material hashes, shape, caller-supplied pass, Git revisions, a result per page, and the checks it did not perform. It does not print article content. Git revisions do not bind a dirty worktree; the snapshot hash binds the copied files rather than a commit. Page-level `evidence` states observed line counts and overflow; `planned.used_px` is a plan estimate, not a browser measurement. Line counts cover body text rectangles intersecting the sheet; other ancestor clipping is not checked.

- **Mechanical failure:** the browser grid's column count differs from the plan, or a measured body text line lies more than one pixel outside the sheet. Missing pages and unmeasurable pages are **incomplete**, not passes.
- **Editorial advisory:** when a two-column page has at least eight observed left-column lines, at most three right-column lines, and a later page with the same item, the report asks a reviewer to inspect the potential gap. Continuation alone does not prove suitable material could fit; this is not a failure. A short final page without a continuation is not flagged.
- **Overall:** snapshot or historical mode returns `<mode>-fail` if a mechanical finding was observed; otherwise `<mode>-incomplete`. Historical findings use an unbound reader, not the current build or a bound historical renderer. Reference mode returns `stale` or `incomplete`, with no page findings. No mode can return `pass`: continuity, accounting, image clipping, accessibility, full runtime binding and editorial quality are not yet checked. Exit code 1 means a mechanical finding; 2 means stale, incomplete, or a setup error.

Unit checks: `npm run test:unit -- --run src/lib/layout/readerGapAudit.test.ts src/lib/layout/readerSnapshot.test.ts src/routes/workbench/plan/pinnedInventory.test.ts`. The separate `planContinuity.test.ts` protects the previously fixed split-paragraph defect.
