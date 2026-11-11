"""What the drawn page says that the plan cannot: slack, clipping, real rows.

Every height in a plan is a claim by the measurer. The browser is the only thing
that can disagree with it, so this module loads each drawn page and asks it three
questions per region:

  * how tall is the box, in rows?
  * how tall is the content inside it?
  * did the content overflow (clipped) or fall short of the box (slack)?

Slack is the answer to "why is there a big gap between two blocks": the plan
reserved rows a region does not fill, so the air sits *inside* a reserved box and
the next block starts at its own row. Clipping is the failure the region's
`overflow:hidden` hides: text that reaches past the foot of the page.

The measurement needs a browser. `measure` drives one over the Chrome DevTools
Protocol with the skill's CLI, and refuses rather than guessing when no browser
answers: a probe that did not run is `not run`, never a pass.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: One row of the page grid, in pixels, as the drawing sets it.
ROWS_JS = """
(() => {
  // The tokens are set on the sheet, not on the document: reading them from the
  // root returned the 15px fallback and reported a 23-row region as 40 rows. The
  // probe has to measure the same element the drawing sets.
  const sheetEl = document.querySelector('.sheet') || document.body;
  const root = getComputedStyle(sheetEl);
  const leading = parseFloat(root.getPropertyValue('--leading')) || 15;
  const regions = [...document.querySelectorAll('.region')].map(el => {
    const box = el.getBoundingClientRect();
    // How far the drawn content reaches below the box's top. The region clips its
    // overflow, so anything past the box height is text the reader cannot see.
    const inner = el.querySelector('.body') || el;
    const last = inner.lastElementChild;
    // Two different facts: where the text ends (what a reader can lose) and the
    // closing gap after it (air the plan charges). Adding the margin to the text
    // height made the gap look like clipped words.
    const textBottom = last
      ? last.getBoundingClientRect().bottom
      : box.top + inner.getBoundingClientRect().height;
    // The last child's bottom is only the lowest content in a single flow. In a
    // multi-column flow the last block can end in an early column, and in a region
    // with an absolutely positioned note the last child is not the bottom either.
    // The body container's own height is the column height, and the lowest
    // descendant's bottom is a floor on the printed content; take the larger.
    const bodyBox = el.querySelector('.body');
    const bodyBottom = bodyBox
      ? bodyBox.getBoundingClientRect().bottom
      : box.top;
    let lowest = textBottom;
    for (const node of el.querySelectorAll('*')) {
      if (node.classList.contains('margin-note')) continue;
      const style = getComputedStyle(node);
      if (style.position === 'absolute' || style.position === 'fixed') continue;
      const rect = node.getBoundingClientRect();
      if (rect.height > 0 && rect.bottom > lowest) lowest = rect.bottom;
    }
    const drawnBottom = Math.max(lowest, bodyBottom);
    const gap_px = last ? parseFloat(getComputedStyle(last).marginBottom || '0') : 0;
    const content_px = Math.round(drawnBottom - box.top);
    const closing_px = Math.round(gap_px);
    return {
      item: el.dataset.item || '',
      slot: el.dataset.slot || '',
      region: el.dataset.region || '',
      planned_rows: parseFloat(el.dataset.rows || '0') || 0,
      height_px: Math.round(box.height),
      content_px,
      closing_px,
      clipped_px: Math.max(0, content_px - Math.round(box.height)),
      leading_px: leading,
    };
  });
  return JSON.stringify({
    regions,
    leading_px: leading,
    page_height_px: Math.round(sheetEl.getBoundingClientRect().height),
  });
})()
"""


@dataclass(frozen=True, slots=True)
class RegionMeasure:
    """What the browser saw inside one drawn region."""

    item: str
    slot: str
    rows: float
    """Rows the plan reserved for this region."""
    box_rows: float
    """Rows the box actually occupies on the page."""
    content_rows: float
    """Rows the drawn text reaches."""
    closing_rows: float
    """Rows of closing gap the plan charges and the page prints after the text."""
    clipped_rows: float
    region: str = ""
    """The plan's own name for the region: slot, item, and the block range."""

    @property
    def slack_rows(self) -> float:
        """Rows the box occupies and the content does not fill: air inside a box."""
        return max(0.0, self.box_rows - self.content_rows - self.closing_rows)

    @property
    def overrun_rows(self) -> float:
        """Rows the box draws past the rows the plan reserved for it."""
        return max(0.0, self.box_rows - self.rows)


@dataclass(frozen=True, slots=True)
class PageMeasure:
    """What the browser saw on one drawn page."""

    page: str
    regions: tuple[RegionMeasure, ...]

    @property
    def clipped(self) -> tuple[RegionMeasure, ...]:
        return tuple(region for region in self.regions if region.clipped_rows >= 0.5)

    @property
    def slack(self) -> float:
        return round(sum(region.slack_rows for region in self.regions), 1)

    def as_json(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "regions": len(self.regions),
            "rows": round(sum(region.rows for region in self.regions), 1),
            "box_rows": round(sum(region.box_rows for region in self.regions), 1),
            "content_rows": round(sum(region.content_rows for region in self.regions), 1),
            "slack_rows": self.slack,
            "overrun_rows": round(sum(r.overrun_rows for r in self.regions), 1),
            "clipped": [
                {"item": region.item, "slot": region.slot, "rows": region.clipped_rows}
                for region in self.clipped
            ],
            # The per-region numbers, so a calibration can adopt them instead of
            # only counting them. `rows` is what the plan reserved; `content_rows`
            # is what the browser drew.
            "measured": [
                {
                    "region": region.region,
                    "item": region.item,
                    "slot": region.slot,
                    "rows": region.rows,
                    "box_rows": region.box_rows,
                    "content_rows": region.content_rows,
                    "closing_rows": region.closing_rows,
                    "clipped_rows": region.clipped_rows,
                }
                for region in self.regions
            ],
        }


def classify(page: str, raw: dict[str, Any]) -> PageMeasure:
    """Turn one page's raw browser measurements into rows and verdicts."""
    regions = []
    page_leading = float(raw.get("leading_px") or 15) or 15
    for region in raw.get("regions") or ():
        leading = float(region.get("leading_px") or page_leading) or page_leading
        planned = float(region.get("planned_rows") or 0)
        regions.append(
            RegionMeasure(
                item=str(region.get("item") or ""),
                slot=str(region.get("slot") or ""),
                region=str(region.get("region") or ""),
                rows=round(planned or float(region.get("height_px") or 0) / leading, 1),
                box_rows=round(float(region.get("height_px") or 0) / leading, 1),
                content_rows=round(float(region.get("content_px") or 0) / leading, 1),
                closing_rows=round(float(region.get("closing_px") or 0) / leading, 1),
                clipped_rows=round(float(region.get("clipped_px") or 0) / leading, 1),
            )
        )
    return PageMeasure(page=page, regions=tuple(regions))


def probe_command(endpoint: str | None) -> list[str] | None:
    """The browser driver, if the skill's CLI is present."""
    cli = (
        Path(__file__).resolve().parents[3]
        / ".agents/skills/faster-chrome-devtools-skill/scripts/cdp.mjs"
    )
    node = shutil.which("node")
    if not cli.exists() or node is None:
        return None
    command = [node, str(cli)]
    if endpoint:
        command += ["--http-endpoint", endpoint]
    return command


def _run(command: list[str], timeout: int = 60) -> str:
    done = subprocess.run(  # noqa: S603 - a fixed argument list, no shell
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return done.stdout


def measure(
    pages: dict[str, str],
    *,
    endpoint: str | None,
    base_url: str,
) -> dict[str, Any]:
    """Measure drawn pages in a browser. Refuses when there is no browser."""
    command = probe_command(endpoint)
    if command is None:
        return {
            "state": "not run",
            "note": "no browser driver: the pages were not measured",
        }
    targets = _run([*command, "list"]).strip().splitlines()
    if not targets:
        return {
            "state": "not run",
            "note": "no browser target: the pages were not measured",
        }
    target = targets[0].split()[0]
    measured: list[dict[str, Any]] = []
    for name, url in pages.items():
        _run([*command, "navigate", target, f"{base_url}/{url}"])
        raw = _run([*command, "evaluate", target, ROWS_JS]).strip()
        try:
            payload = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        except (ValueError, IndexError):
            return {
                "state": "not run",
                "note": f"the browser returned no measurement for {name}",
            }
        page = classify(name, payload)
        if not page.regions:
            # A page with no regions measured is a page that did not load, not a
            # page with nothing on it. Silence here would read as a clean result.
            return {
                "state": "not run",
                "note": (
                    f"{name} measured no regions: the page did not load at "
                    f"{base_url}/{url}, so nothing here is verified"
                ),
            }
        measured.append(page.as_json())
    clipped = sum(len(page["clipped"]) for page in measured)
    return {
        "state": "measured",
        "note": (
            f"{len(measured)} page(s) measured in the browser; "
            f"{clipped} region(s) clip their content"
        ),
        "pages": measured,
    }


__all__ = [
    "PageMeasure",
    "RegionMeasure",
    "classify",
    "measure",
    "probe_command",
]
